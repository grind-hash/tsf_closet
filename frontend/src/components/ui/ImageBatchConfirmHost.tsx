import { useSettings } from "../../contexts/SettingsContext";
import { nanogptImagesPaidFromBalance } from "../../utils/nanogptUsage";
import ImageBatchConfirmDialog from "./ImageBatchConfirmDialog";

/**
 * まとめて生成する前の確認(useSettings().nanogpt.confirmImageBatch)を出す場所。
 * どの画面からの確認もここで出すので、アプリに 1 つだけ置く。
 */
export default function ImageBatchConfirmHost() {
  const { nanogpt } = useSettings();
  const request = nanogpt.pendingImageBatch;
  return (
    <ImageBatchConfirmDialog
      open={request !== null}
      count={request?.count ?? 0}
      upTo={request?.upTo ?? false}
      remaining={request?.remaining ?? null}
      overflowToBalance={nanogpt.usage?.subscription_only === false}
      paidFromBalance={nanogptImagesPaidFromBalance(nanogpt.usage)}
      onConfirm={(suppress) => nanogpt.resolveImageBatch(true, suppress)}
      onCancel={() => nanogpt.resolveImageBatch(false, false)}
    />
  );
}
