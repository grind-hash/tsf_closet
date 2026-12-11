import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNotification } from "../../contexts/NotificationContext";
import { useSettings } from "../../contexts/SettingsContext";
import ApiKeyConsentModal from "../ApiKeyConsentModal";

/**
 * NanoGPT へ生成を送る構成の、API キー利用の同意。
 * 絵だけ NovelAI で描く構成では、文章の生成に使うことだけを伝える。
 * 同意が済むまで出し、断ったときは再読み込みを案内して先へ進ませない。
 * 前に同意した範囲より広く使う構成に変わったときも、もう一度出す。
 *
 * 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成(同意の無いブラウザで開いたとき)は、
 * 送り先が設定で選んだものなので、断ったら「NovelAI のまま」へ戻して先へ進める。
 * どの画面を開いても確かめるので、アプリに 1 つだけ置く。
 */
export default function NanoGptConsentGate() {
  const { t } = useTranslation();
  const { nanogpt, setAuxTextProvider } = useSettings();
  const { showNotification } = useNotification();
  const [declined, setDeclined] = useState(false);

  if (!nanogpt.consentRequired) return null;
  if (declined) {
    return (
      <div className="backdrop" data-testid="nanogpt-consent-declined">
        <div className="backdrop-content">
          <div className="consent-declined-message">
            <span className="consent-declined-icon">🔒</span>
            <h3>{t("consentDeclined.title")}</h3>
            <p>{t("consentDeclined.messageNanogpt")}</p>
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

  // 文章も絵も NanoGPT で生成せず、補助の文章生成の送り先にだけ選んでいる構成
  if (nanogpt.consentScope === "auxOnly") {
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
        setDeclined(true);
      }
    };
    return (
      <ApiKeyConsentModal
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
  return (
    <ApiKeyConsentModal
      provider="nanogpt"
      scope={nanogpt.consentScope ?? "all"}
      reconfirm={nanogpt.consentReconfirm}
      onConsent={nanogpt.acceptConsent}
      onDecline={() => setDeclined(true)}
    />
  );
}
