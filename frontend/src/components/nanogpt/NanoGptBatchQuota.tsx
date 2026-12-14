import { useEffect } from "react";
import { useSettings } from "../../contexts/SettingsContext";
import {
  nanogptImagesPaidFromBalance,
  nanogptImagesRemaining,
} from "../../utils/nanogptUsage";
import ImageBatchQuotaLines from "../ui/ImageBatchQuotaLines";

interface NanoGptBatchQuotaProps {
  /** この操作で生成する枚数 */
  count: number;
}

/**
 * 枚数を出している既存の確認ダイアログへ足す、NanoGPT の今日の残りの行。
 * これを出したダイアログから始める生成は、まとめて生成する前の確認
 * (confirmImageBatch)を重ねない。画像が NanoGPT 以外のときは何も描画しない。
 */
export default function NanoGptBatchQuota({ count }: NanoGptBatchQuotaProps) {
  const { state, nanogpt } = useSettings();
  const active = state.imageProvider === "nanogpt";
  const refresh = nanogpt.refresh;

  // 開いた時点の残りを出す(ほかのアプリで使った分も含めた新しい値にする)
  useEffect(() => {
    if (active) void refresh(true);
  }, [active, refresh]);

  if (!active) return null;
  return (
    <ImageBatchQuotaLines
      count={count}
      remaining={nanogptImagesRemaining(nanogpt.usage)}
      overflowToBalance={nanogpt.usage?.subscription_only === false}
      paidFromBalance={nanogptImagesPaidFromBalance(nanogpt.usage)}
      testId="nanogpt-batch-quota"
    />
  );
}
