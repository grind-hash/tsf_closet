import { useTranslation } from "react-i18next";
import "./ImageBatchQuotaLines.css";

interface ImageBatchQuotaLinesProps {
  /** この操作で生成する枚数 */
  count: number;
  /** 今日の残りの枚数。読めていないときは null */
  remaining: number | null;
  /** 枠を超えた分が残高から支払われるキーか */
  overflowToBalance: boolean;
  testId?: string;
}

/** まとめて生成する前の確認に出す、今日の残りと、残りを超えるときの注意(NanoGPT)。 */
export default function ImageBatchQuotaLines({
  count,
  remaining,
  overflowToBalance,
  testId,
}: ImageBatchQuotaLinesProps) {
  const { t } = useTranslation();
  if (remaining === null) return null;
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
