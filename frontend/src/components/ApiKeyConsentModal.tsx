/**
 * APIキー利用同意モーダル
 * API キー(NovelAI / NanoGPT)の利用用途を説明し、同意を取得する
 */

import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import "./ApiKeyConsentModal.css";
import {
  type ApiKeyConsentProvider,
  type ApiKeyConsentScope,
  saveApiKeyConsent,
} from "./apiKeyConsentStorage";

export type { ApiKeyConsentScope };

/** API キーごとに文面が違う項目 */
type ProviderTextKey =
  | "intro"
  | "usagePlanTitle"
  | "usagePlanDesc"
  | "usageImageDesc"
  | "usageTextDesc"
  | "safety";

interface ApiKeyConsentModalProps {
  /** どの API キーについての同意か(既定は NovelAI) */
  provider?: ApiKeyConsentProvider;
  /** API キーを使う範囲(既定は all)。NovelAI で選べるのは all / imageOnly */
  scope?: ApiKeyConsentScope;
  /** 前に同意した範囲より広く使う構成になり、同意を取り直す */
  reconfirm?: boolean;
  /** 断るボタンの文言。省くと「キャンセル」 */
  declineLabel?: string;
  /** 断ったときに起きることの説明。ボタンの上に出す */
  declineNote?: string;
  onConsent: () => void;
  onDecline: () => void;
}

export default function ApiKeyConsentModal({
  provider = "novelai",
  scope = "all",
  reconfirm = false,
  declineLabel,
  declineNote,
  onConsent,
  onDecline,
}: ApiKeyConsentModalProps) {
  const { t } = useTranslation();
  const nanogpt = provider === "nanogpt";
  const nanogptScope: ApiKeyConsentScope = nanogpt ? scope : "all";
  const imageOnly = !nanogpt && scope === "imageOnly";
  // キーごとに違う文面(用途の説明など)は、NanoGPT 用の組から読む
  const own = (key: ProviderTextKey) =>
    nanogpt ? t(`apiKeyConsent.nanogpt.${key}`) : t(`apiKeyConsent.${key}`);
  const [isVisible, setIsVisible] = useState(false);
  const titleId = useId();
  const consentButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    // アニメーション用に少し遅延
    const timer = setTimeout(() => setIsVisible(true), 50);
    return () => clearTimeout(timer);
  }, []);

  // 開いたら同意ボタンへフォーカスし、キーボード操作が背後の画面へ行かないようにする
  useEffect(() => {
    consentButtonRef.current?.focus();
  }, []);

  const handleConsent = () => {
    saveApiKeyConsent(provider, scope);
    setIsVisible(false);
    setTimeout(onConsent, 200);
  };

  const handleDecline = () => {
    setIsVisible(false);
    setTimeout(onDecline, 200);
  };

  return (
    <div
      className={`consent-modal-overlay ${isVisible ? "is-visible" : ""}`}
      data-testid={`api-key-consent-${provider}`}
    >
      <div
        className="consent-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="consent-modal__header">
          <span className="consent-modal__icon">🔑</span>
          <h2 id={titleId} className="consent-modal__title">
            {t("apiKeyConsent.title")}
          </h2>
        </div>

        <div className="consent-modal__content">
          <p className="consent-modal__intro">{own("intro")}</p>
          {reconfirm && (
            <p
              className="consent-modal__intro"
              data-testid="api-key-consent-reconfirm"
            >
              {t("apiKeyConsent.reconfirm")}
            </p>
          )}

          <div className="consent-modal__usage-list">
            <div className="consent-modal__usage-item">
              <span className="consent-modal__usage-icon">📊</span>
              <div className="consent-modal__usage-text">
                <strong>{own("usagePlanTitle")}</strong>
                <span>{own("usagePlanDesc")}</span>
              </div>
            </div>

            {nanogptScope === "all" && (
              <div className="consent-modal__usage-item">
                <span className="consent-modal__usage-icon">🎨</span>
                <div className="consent-modal__usage-text">
                  <strong>{t("apiKeyConsent.usageImageTitle")}</strong>
                  <span>
                    {imageOnly
                      ? t("apiKeyConsent.usageImageOnlyDesc")
                      : own("usageImageDesc")}
                  </span>
                </div>
              </div>
            )}

            {!imageOnly && (
              <div className="consent-modal__usage-item">
                <span className="consent-modal__usage-icon">💬</span>
                <div className="consent-modal__usage-text">
                  <strong>{t("apiKeyConsent.usageTextTitle")}</strong>
                  <span>
                    {nanogptScope === "auxOnly"
                      ? t("apiKeyConsent.nanogpt.usageAuxOnlyDesc")
                      : nanogptScope === "textOnly"
                        ? t("apiKeyConsent.nanogpt.usageTextOnlyDesc")
                        : own("usageTextDesc")}
                  </span>
                </div>
              </div>
            )}
          </div>

          <div className="consent-modal__safety">
            <span className="consent-modal__safety-icon">🏠</span>
            <p>{own("safety")}</p>
          </div>

          <div className="consent-modal__notice">
            <span className="consent-modal__notice-icon">⚠️</span>
            <div className="consent-modal__notice-lines">
              {nanogpt && <p>{t("apiKeyConsent.nanogpt.subscriptionOnly")}</p>}
              <p>
                {t("apiKeyConsent.notice")}
                <strong>{t("apiKeyConsent.noticeStrong")}</strong>
                {t("apiKeyConsent.noticeEnd")}
              </p>
            </div>
          </div>
        </div>

        {declineNote && (
          <p className="consent-modal__decline-note">{declineNote}</p>
        )}

        <div className="consent-modal__actions">
          <button
            type="button"
            className="consent-modal__btn consent-modal__btn--decline"
            onClick={handleDecline}
          >
            {declineLabel ?? t("apiKeyConsent.decline")}
          </button>
          <button
            ref={consentButtonRef}
            type="button"
            className="consent-modal__btn consent-modal__btn--consent"
            onClick={handleConsent}
          >
            {t("apiKeyConsent.consent")}
          </button>
        </div>
      </div>
    </div>
  );
}
