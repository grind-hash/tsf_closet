import { useTranslation } from "react-i18next";
import "./ImageBatchQuotaLines.css";

interface ImageBatchQuotaLinesProps {
  /** この操作で生成する枚数 */
  count: number;
  /** 今日の残りの枚数。読めていないときは null */
  remaining: number | null;
  /** 枠を超えた分が残高から支払われるキーか */
  overflowToBalance: boolean;
  /**
   * 選んでいる画像モデルの絵が 1 枚ごとに残高から支払われるか。
   * 枠を使わないので、残りの代わりに残高から支払うことを書く
   */
  paidFromBalance?: boolean;
  /** 残りが読めていないときに、そのことを書く(まとめて生成する前の確認で使う) */
  showUnknown?: boolean;
  testId?: string;
}

/** まとめて生成する前の確認に出す、今日の残りと、残りを超えるときの注意(NanoGPT)。 */
export default function ImageBatchQuotaLines({
  count,
  remaining,
  overflowToBalance,
  paidFromBalance = false,
  showUnknown = false,
  testId,
}: ImageBatchQuotaLinesProps) {
  const { t } = useTranslation();
  if (paidFromBalance) {
    return (
      <p data-testid={testId}>{t("gameplay.imageBatchPaidFromBalance")}</p>
    );
  }
  if (remaining === null) {
    if (!showUnknown) return null;
    return (
      <p className="image-batch-quota__warning" data-testid={testId}>
        {t(
          overflowToBalance
            ? "gameplay.imageBatchRemainingUnknownOverflow"
            : "gameplay.imageBatchRemainingUnknown",
        )}
      </p>
    );
  }
  return (
    <>
      <p data-testid={testId}>
        {t("gameplay.imageBatchRemaining", { remaining })}
      </p>
      {count > remaining && (
        <p className="image-batch-quota__warning">
          {t(
            overflowToBalance
              ? "gameplay.imageBatchExceedsOverflow"
              : "gameplay.imageBatchExceeds",
          )}
        </p>
      )}
    </>
  );
}
