/**
 * APIキー利用同意モーダル
 * API キー(NovelAI / NanoGPT)の利用用途を説明し、同意を取得する。
 * 2 つのキーの同意をまとめて取るダイアログ(ApiKeyConsentCombinedModal)も、
 * ここの枠(ConsentModalFrame)と用途の一覧(ApiKeyConsentUsageList)を使う。
 */

import { type ReactNode, useEffect, useId, useRef, useState } from "react";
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

/** キーごとに違う文面(用途の説明など)を読む。NanoGPT は NanoGPT 用の組から読む */
function useProviderText(provider: ApiKeyConsentProvider) {
  const { t } = useTranslation();
  return (key: ProviderTextKey) =>
    provider === "nanogpt"
      ? t(`apiKeyConsent.nanogpt.${key}`)
      : t(`apiKeyConsent.${key}`);
}

/** Tab で移れる要素(ダイアログの中にフォーカスを閉じ込めるときに、端を決めるのに使う) */
const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

/** 範囲に応じて出す用途。plan は利用状況・プランの取得で、どの範囲でも出す */
function usageKinds(
  provider: ApiKeyConsentProvider,
  scope: ApiKeyConsentScope,
): ("plan" | "image" | "text")[] {
  const nanogpt = provider === "nanogpt";
  const kinds: ("plan" | "image" | "text")[] = ["plan"];
  // NanoGPT は全部のときだけ絵に使う。NovelAI はどの範囲でも絵に使う
  if (!nanogpt || scope === "all") kinds.push("image");
  // NovelAI の絵だけの範囲では文章に使わない
  if (nanogpt || scope !== "imageOnly") kinds.push("text");
  return kinds;
}

/** 用途の見出しを並べた要約(まとめたダイアログの、畳んだ見出しの下に出す) */
export function useApiKeyConsentUsageSummary(
  provider: ApiKeyConsentProvider,
  scope: ApiKeyConsentScope,
): string {
  const { t } = useTranslation();
  const own = useProviderText(provider);
  const titles = usageKinds(provider, scope).map((kind) =>
    kind === "plan"
      ? own("usagePlanTitle")
      : kind === "image"
        ? t("apiKeyConsent.usageImageTitle")
        : t("apiKeyConsent.usageTextTitle"),
  );
  return titles.join(t("apiKeyConsent.combined.summarySeparator"));
}

/** API キーの用途の一覧(範囲に合わせて、使わない用途は出さない) */
export function ApiKeyConsentUsageList({
  provider,
  scope,
}: {
  provider: ApiKeyConsentProvider;
  scope: ApiKeyConsentScope;
}) {
  const { t } = useTranslation();
  const own = useProviderText(provider);
  const nanogpt = provider === "nanogpt";
  const kinds = usageKinds(provider, scope);

  return (
    <div className="consent-modal__usage-list">
      <div className="consent-modal__usage-item">
        <span className="consent-modal__usage-icon">📊</span>
        <div className="consent-modal__usage-text">
          <strong>{own("usagePlanTitle")}</strong>
          <span>{own("usagePlanDesc")}</span>
        </div>
      </div>

      {kinds.includes("image") && (
        <div className="consent-modal__usage-item">
          <span className="consent-modal__usage-icon">🎨</span>
          <div className="consent-modal__usage-text">
            <strong>{t("apiKeyConsent.usageImageTitle")}</strong>
            <span>
              {!nanogpt && scope === "imageOnly"
                ? t("apiKeyConsent.usageImageOnlyDesc")
                : own("usageImageDesc")}
            </span>
          </div>
        </div>
      )}

      {kinds.includes("text") && (
        <div className="consent-modal__usage-item">
          <span className="consent-modal__usage-icon">💬</span>
          <div className="consent-modal__usage-text">
            <strong>{t("apiKeyConsent.usageTextTitle")}</strong>
            <span>
              {nanogpt && scope === "auxOnly"
                ? t("apiKeyConsent.nanogpt.usageAuxOnlyDesc")
                : nanogpt && scope === "textOnly"
                  ? t("apiKeyConsent.nanogpt.usageTextOnlyDesc")
                  : own("usageTextDesc")}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}

/** キーの送り先についての説明(本アプリの外へ出さないこと) */
export function ApiKeyConsentSafety({ text }: { text: string }) {
  return (
    <div className="consent-modal__safety">
      <span className="consent-modal__safety-icon">🏠</span>
      <p>{text}</p>
    </div>
  );
}

/** API キーの扱いについての注意(NanoGPT はキーの種類のおすすめも出す) */
export function ApiKeyConsentNotice({ nanogpt }: { nanogpt: boolean }) {
  const { t } = useTranslation();
  return (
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
  );
}

/**
 * 同意のダイアログの枠(見出し・本文のスクロール・断る/同意するボタン)。
 * save は「同意して続行」を押した時点で呼び、閉じる動きのあとで onConsent を呼ぶ。
 */
export function ConsentModalFrame({
  testId,
  declineLabel,
  declineNote,
  save,
  onConsent,
  onDecline,
  children,
}: {
  testId: string;
  declineLabel?: string;
  declineNote?: string;
  save: () => void;
  onConsent: () => void;
  onDecline: () => void;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const [isVisible, setIsVisible] = useState(false);
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const consentButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    // アニメーション用に少し遅延
    const timer = setTimeout(() => setIsVisible(true), 50);
    return () => clearTimeout(timer);
  }, []);

  // 開いたら同意ボタンへフォーカスし、開いているあいだは Tab の移動をダイアログの中に
  // 閉じ込める(端で反対の端へ戻す)。ほかの方法で背後へ移ったフォーカスも同意ボタンへ戻す
  useEffect(() => {
    consentButtonRef.current?.focus();
    const isInside = (node: EventTarget | null) =>
      node instanceof Node && (dialogRef.current?.contains(node) ?? false);
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Tab" || !dialogRef.current) return;
      const items = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
      ).filter((item) => !item.closest("[hidden]"));
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      const atEdge = event.shiftKey ? active === first : active === last;
      if (atEdge || !isInside(active)) {
        event.preventDefault();
        (event.shiftKey ? last : first).focus();
      }
    };
    const handleFocusIn = (event: FocusEvent) => {
      if (!isInside(event.target)) consentButtonRef.current?.focus();
    };
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("focusin", handleFocusIn);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("focusin", handleFocusIn);
    };
  }, []);

  const handleConsent = () => {
    save();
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
      data-testid={testId}
    >
      <div
        ref={dialogRef}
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

        <div className="consent-modal__content">{children}</div>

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
  const own = useProviderText(provider);

  return (
    <ConsentModalFrame
      testId={`api-key-consent-${provider}`}
      declineLabel={declineLabel}
      declineNote={declineNote}
      save={() => saveApiKeyConsent(provider, scope)}
      onConsent={onConsent}
      onDecline={onDecline}
    >
      <p className="consent-modal__intro">{own("intro")}</p>
      {reconfirm && (
        <p
          className="consent-modal__intro"
          data-testid="api-key-consent-reconfirm"
        >
          {t("apiKeyConsent.reconfirm")}
        </p>
      )}

      <ApiKeyConsentUsageList provider={provider} scope={scope} />

      <ApiKeyConsentSafety text={own("safety")} />

      <ApiKeyConsentNotice nanogpt={provider === "nanogpt"} />
    </ConsentModalFrame>
  );
}
