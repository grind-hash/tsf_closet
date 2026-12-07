import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import NanoGptResetCostConfirm from "./NanoGptResetCostConfirm";
import "./NanoGptUsageBar.css";

interface NanoGptUsageBarProps {
  /** bar は画面の上端の帯、inline はヘッダーなどの行の中に置く形 */
  variant?: "bar" | "inline";
  className?: string;
}

/**
 * NanoGPT の利用状況(今週の入力トークン・今日の画像の残り・料金)。
 * NanoGPT へ生成を送る構成のときだけ出す。今日の画像の残りは、画像を NanoGPT で描く
 * 構成のときだけ出す。
 */
export default function NanoGptUsageBar({
  variant = "bar",
  className,
}: NanoGptUsageBarProps) {
  const { t } = useTranslation();
  const view = useNanogptUsageView();
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);
  if (!view.visible) return null;

  const { tokens, images } = view;
  return (
    <>
      <div
        className={`nanogpt-usage nanogpt-usage--${variant}${
          className ? ` ${className}` : ""
        }`}
        role="status"
        aria-label={t("gameplay.nanogptUsageLabel")}
        data-testid="nanogpt-usage"
      >
        <span className="nanogpt-usage__name" aria-hidden="true">
          NanoGPT
        </span>
        {view.loading && (
          <span className="nanogpt-usage__item">
            {t("gameplay.nanogptLoading")}
          </span>
        )}
        {tokens && (
          <span
            className={`nanogpt-usage__item${tokens.exhausted ? " is-exhausted" : ""}`}
            title={t("gameplay.nanogptTokensTitle", {
              reset: tokens.reset ?? "-",
            })}
            data-testid="nanogpt-usage-tokens"
          >
            {t("gameplay.nanogptTokens", {
              used: tokens.used,
              limit: tokens.limit ?? "-",
            })}
          </span>
        )}
        {view.imagesInUse && images && (
          <span
            className={`nanogpt-usage__item${images.exhausted ? " is-exhausted" : ""}`}
            title={t("gameplay.nanogptImagesTitle", {
              limit: images.limit ?? "-",
              reset: images.reset ?? "-",
            })}
            data-testid="nanogpt-usage-images"
          >
            {t("gameplay.nanogptImages", {
              remaining: images.remaining ?? "-",
            })}
          </span>
        )}
        <span
          className="nanogpt-usage__item"
          title={t("gameplay.nanogptReferenceTitle")}
          data-testid="nanogpt-usage-reference"
        >
          {t("gameplay.nanogptReference", { amount: view.reference })}
        </span>
        <span
          className="nanogpt-usage__item"
          title={t("gameplay.nanogptChargedTitle")}
          data-testid="nanogpt-usage-charged"
        >
          {t("gameplay.nanogptCharged", { amount: view.charged })}
        </span>
        <button
          type="button"
          className="nanogpt-usage__reset"
          onClick={() => setResetConfirmOpen(true)}
          title={t("gameplay.nanogptResetCost")}
          aria-label={t("gameplay.nanogptResetCost")}
        >
          ↺
        </button>
        {view.notices.map((notice) => (
          <span
            key={notice.text}
            className={`nanogpt-usage__notice nanogpt-usage__notice--${notice.kind}`}
          >
            {notice.text}
          </span>
        ))}
      </div>
      <NanoGptResetCostConfirm
        open={resetConfirmOpen}
        onClose={() => setResetConfirmOpen(false)}
      />
    </>
  );
}
