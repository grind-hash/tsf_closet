import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";
import { useNotification } from "../contexts/NotificationContext";
import { useSettings } from "../contexts/SettingsContext";
import { novelaiConsentScope } from "../hooks/useNovelaiConsent";
import ApiKeyConsentCombinedModal from "./ApiKeyConsentCombinedModal";
import ApiKeyConsentModal from "./ApiKeyConsentModal";
import { consentCovers } from "./apiKeyConsentStorage";

type Declined = "novelai" | "nanogpt" | "both";

const DECLINED_MESSAGE_KEYS = {
  novelai: "consentDeclined.message",
  nanogpt: "consentDeclined.messageNanogpt",
  both: "consentDeclined.messageBoth",
} as const;

/**
 * API キー(NovelAI / NanoGPT)利用の同意。どの画面を開いても確かめるので、アプリに 1 つだけ置く。
 *
 * - 構成(文章と絵のプロバイダー、ユーザー設定)を読み込むまでは出さない。両方の同意が要るかを
 *   見てから出すため(読み込みに失敗したときは、分かった範囲で出す)
 * - 設定ファイルで決まる構成で両方の同意が要るとき(絵は NovelAI・文章は NanoGPT など)は、
 *   1 つのダイアログにまとめる。断ったら再読み込みを案内して先へ進ませない
 * - 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成は、送り先が設定画面で選んだものなので
 *   まとめずに先に出し、断ったら「NovelAI のまま」へ戻して先へ進める
 * - 前に同意した範囲より広く使う構成に変わったときも、もう一度出す
 */
export default function ApiKeyConsentGate() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { state, nanogpt, novelaiConsent, configLoaded, setAuxTextProvider } =
    useSettings();
  const { showNotification } = useNotification();
  const [declined, setDeclined] = useState<Declined | null>(null);

  if (declined) {
    return (
      <div className="backdrop" data-testid="api-key-consent-declined">
        <div className="backdrop-content">
          <div className="consent-declined-message">
            <h3>{t("consentDeclined.title")}</h3>
            <p>{t(DECLINED_MESSAGE_KEYS[declined])}</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => window.location.reload()}
            >
              {t("consentDeclined.reload")}
            </button>
          </div>
        </div>
      </div>
    );
  }
  if (!configLoaded) return null;

  const novelaiScope = novelaiConsentScope(state, pathname);
  const novelaiRequired =
    novelaiScope !== null &&
    !consentCovers(novelaiConsent.grantedScope, novelaiScope);
  const nanogptScope = nanogpt.consentScope;

  // 下の分岐はどれも同じ位置にダイアログを返す。1 枚目を閉じた直後に 2 枚目を出す流れ
  // (補助の同意のあとの NovelAI の同意など)で、閉じた状態(透明でクリックを遮る)を
  // 引き継がないよう、キーと範囲ごとに key を分けて作り直す
  if (
    novelaiRequired &&
    nanogpt.consentRequired &&
    nanogptScope !== null &&
    nanogptScope !== "auxOnly"
  ) {
    return (
      <ApiKeyConsentCombinedModal
        novelaiScope={novelaiScope}
        nanogptScope={nanogptScope}
        reconfirm={
          novelaiConsent.grantedScope !== null || nanogpt.consentReconfirm
        }
        onConsent={() => {
          novelaiConsent.accept(novelaiScope);
          nanogpt.acceptConsent();
        }}
        onDecline={() => setDeclined("both")}
      />
    );
  }

  if (nanogpt.consentRequired && nanogptScope === "auxOnly") {
    const revertAuxProvider = async () => {
      const saved = await setAuxTextProvider("default");
      if (saved) {
        showNotification(
          "info",
          t("consentDeclined.auxRevertedTitle"),
          t("consentDeclined.auxReverted"),
        );
      } else {
        // 戻せなかったときは NanoGPT へ送る設定のままなので、先へ進ませない
        setDeclined("nanogpt");
      }
    };
    return (
      <ApiKeyConsentModal
        key="nanogpt:auxOnly"
        provider="nanogpt"
        scope="auxOnly"
        reconfirm={nanogpt.consentReconfirm}
        declineLabel={t("apiKeyConsent.nanogpt.declineAux")}
        declineNote={t("apiKeyConsent.nanogpt.declineAuxNote")}
        onConsent={nanogpt.acceptConsent}
        onDecline={() => void revertAuxProvider()}
      />
    );
  }

  if (nanogpt.consentRequired) {
    return (
      <ApiKeyConsentModal
        key={`nanogpt:${nanogptScope ?? "all"}`}
        provider="nanogpt"
        scope={nanogptScope ?? "all"}
        reconfirm={nanogpt.consentReconfirm}
        onConsent={nanogpt.acceptConsent}
        onDecline={() => setDeclined("nanogpt")}
      />
    );
  }

  if (novelaiRequired) {
    return (
      <ApiKeyConsentModal
        key={`novelai:${novelaiScope}`}
        provider="novelai"
        scope={novelaiScope}
        reconfirm={novelaiConsent.grantedScope !== null}
        onConsent={() => novelaiConsent.accept(novelaiScope)}
        onDecline={() => setDeclined("novelai")}
      />
    );
  }
  return null;
}
