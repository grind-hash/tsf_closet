import { useTranslation } from "react-i18next";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import "./NanoGptUsageItems.css";

interface NanoGptUsageItemsProps {
  /** 料金の表示を 0 に戻すボタンを押したとき(確認は帯の外に出すので、親が開く) */
  onRequestReset: () => void;
}

/**
 * NanoGPT の利用状況の値(今週の入力トークン・今日の画像の残り・料金)。
 * 画面の上端の帯(ProviderStatusBar)の、NanoGPT の欄に並べる。
 * NanoGPT へ生成を送る構成のときだけ出す。今日の画像の残りは、画像を NanoGPT で描く
 * 構成のときだけ出す。従量課金専用のキーでは、文章が毎回残高から支払われるので、
 * 入力トークンの枠と参考額を出さず、請求額を出す。
 */
export default function NanoGptUsageItems({
  onRequestReset,
}: NanoGptUsageItemsProps) {
  const { t } = useTranslation();
  const view = useNanogptUsageView();
  if (!view.visible) return null;

  const { tokens, images } = view;
  return (
    <>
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
      {/* 従量課金専用のキーでは、文章は換算ではなく実際に請求されるので、参考額は出さない */}
      {!view.paygOnly && (
        <span
          className="nanogpt-usage__item"
          title={t("gameplay.nanogptReferenceTitle")}
          data-testid="nanogpt-usage-reference"
        >
          {t("gameplay.nanogptReference", { amount: view.reference })}
        </span>
      )}
      <span
        className="nanogpt-usage__item"
        title={t(
          view.paygOnly
            ? "gameplay.nanogptChargedPaygTitle"
            : "gameplay.nanogptChargedTitle",
        )}
        data-testid="nanogpt-usage-charged"
      >
        {t("gameplay.nanogptCharged", { amount: view.charged })}
      </span>
      <button
        type="button"
        className="nanogpt-usage__reset"
        onClick={onRequestReset}
        title={t("gameplay.nanogptResetCost")}
        aria-label={t("gameplay.nanogptResetCost")}
      >
        ↺
      </button>
    </>
  );
}
