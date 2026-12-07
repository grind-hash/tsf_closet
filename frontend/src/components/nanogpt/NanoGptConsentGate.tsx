import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import ApiKeyConsentModal from "../ApiKeyConsentModal";

/**
 * NanoGPT 版(画像を NanoGPT で生成する構成)の、API キー利用の同意。
 * 同意が済むまで出し、断ったときは再読み込みを案内して先へ進ませない。
 * どの画面を開いても確かめるので、アプリに 1 つだけ置く。
 */
export default function NanoGptConsentGate() {
  const { t } = useTranslation();
  const { nanogpt } = useSettings();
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
  return (
    <ApiKeyConsentModal
      provider="nanogpt"
      onConsent={nanogpt.acceptConsent}
      onDecline={() => setDeclined(true)}
    />
  );
}
