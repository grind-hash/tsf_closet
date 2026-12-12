/**
 * NovelAI と NanoGPT の API キー利用の同意を、1 つのダイアログでまとめて取る。
 * 設定ファイルで決まる構成(絵は NovelAI・文章は NanoGPT など)で、初めて開いたときに
 * 両方の同意が要るときに出す。キーごとの用途は見出しの下に要約を出し、詳しい用途は
 * 見出しを押して開く(既定は両方畳む)。「同意して続行」で両方の同意を覚える。
 */
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ApiKeyConsentNotice,
  ApiKeyConsentSafety,
  ApiKeyConsentUsageList,
  ConsentModalFrame,
  useApiKeyConsentUsageSummary,
} from "./ApiKeyConsentModal";
import {
  type ApiKeyConsentProvider,
  type ApiKeyConsentScope,
  saveApiKeyConsent,
} from "./apiKeyConsentStorage";

interface ApiKeyConsentCombinedModalProps {
  /** NovelAI のキーを使う範囲(all / imageOnly) */
  novelaiScope: ApiKeyConsentScope;
  /** NanoGPT のキーを使う範囲(all / textOnly) */
  nanogptScope: ApiKeyConsentScope;
  /** 前に同意した範囲より広く使う構成になり、同意を取り直す */
  reconfirm?: boolean;
  onConsent: () => void;
  onDecline: () => void;
}

/** 1 つのキーの用途。見出しを押すと開閉する */
function ProviderSection({
  provider,
  scope,
}: {
  provider: ApiKeyConsentProvider;
  scope: ApiKeyConsentScope;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const summary = useApiKeyConsentUsageSummary(provider, scope);

  return (
    <section
      className={`consent-modal__provider${open ? " is-open" : ""}`}
      data-testid={`api-key-consent-section-${provider}`}
    >
      <button
        type="button"
        className="consent-modal__provider-toggle"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="consent-modal__provider-chevron" aria-hidden="true" />
        <span className="consent-modal__provider-heading">
          <strong>{t(`apiKeyConsent.combined.${provider}Title`)}</strong>
          <span>{summary}</span>
        </span>
      </button>
      <div id={panelId} className="consent-modal__provider-body" hidden={!open}>
        <ApiKeyConsentUsageList provider={provider} scope={scope} />
      </div>
    </section>
  );
}

export default function ApiKeyConsentCombinedModal({
  novelaiScope,
  nanogptScope,
  reconfirm = false,
  onConsent,
  onDecline,
}: ApiKeyConsentCombinedModalProps) {
  const { t } = useTranslation();

  return (
    <ConsentModalFrame
      testId="api-key-consent-combined"
      save={() => {
        saveApiKeyConsent("novelai", novelaiScope);
        saveApiKeyConsent("nanogpt", nanogptScope);
      }}
      onConsent={onConsent}
      onDecline={onDecline}
    >
      <p className="consent-modal__intro">
        {t("apiKeyConsent.combined.intro")}
      </p>
      {reconfirm && (
        <p
          className="consent-modal__intro"
          data-testid="api-key-consent-reconfirm"
        >
          {t("apiKeyConsent.reconfirm")}
        </p>
      )}

      <div className="consent-modal__providers">
        <ProviderSection provider="novelai" scope={novelaiScope} />
        <ProviderSection provider="nanogpt" scope={nanogptScope} />
      </div>

      <ApiKeyConsentSafety text={t("apiKeyConsent.combined.safety")} />

      <ApiKeyConsentNotice nanogpt />
    </ConsentModalFrame>
  );
}
