import { useTranslation } from "react-i18next";
import ConfirmDialog from "./ConfirmDialog";
import "./ImageBatchConfirmDialog.css";
import ImageBatchQuotaLines from "./ImageBatchQuotaLines";

interface ImageBatchConfirmDialogProps {
  open: boolean;
  /** 生成する枚数 */
  count: number;
  /** count が上限(実際はそれより少ないことがある)か */
  upTo: boolean;
  /** 今日の残りの枚数。読めていないときは null */
  remaining: number | null;
  /** 枠を超えた分が残高から支払われるキーか */
  overflowToBalance: boolean;
  /** 選んでいる画像モデルの絵が 1 枚ごとに残高から支払われるか(枠を使わないので、残りと比べない) */
  paidFromBalance?: boolean;
  /** 続行。引数は「ブラウザを閉じるまで表示しない」の値 */
  onConfirm: (suppressUntilBrowserClose: boolean) => void;
  onCancel: () => void;
}

/**
 * 1 回の操作で画像を何枚も生成する前の確認(NanoGPT)。
 * 枚数が今日の残りを超えるとき・残りを読めなかったときは毎回出すので、抑止のチェック欄を出さない。
 * 1 枚ごとに残高から支払う画像モデルでは残りと比べないので、いつもチェック欄を出す。
 */
export default function ImageBatchConfirmDialog({
  open,
  count,
  upTo,
  remaining,
  overflowToBalance,
  paidFromBalance = false,
  onConfirm,
  onCancel,
}: ImageBatchConfirmDialogProps) {
  const { t } = useTranslation();
  const withinRemaining =
    paidFromBalance || (remaining !== null && count <= remaining);
  return (
    <ConfirmDialog
      open={open}
      className="image-batch-confirm"
      testId="image-batch-confirm"
      title={t("gameplay.imageBatchTitle")}
      confirmLabel={t("gameplay.imageBatchProceed")}
      cancelLabel={t("gameplay.imageBatchCancel")}
      doNotShowAgainLabel={
        withinRemaining ? t("gameplay.imageBatchDoNotShowAgain") : undefined
      }
      onConfirm={({ doNotShowAgain }) => onConfirm(doNotShowAgain)}
      onCancel={onCancel}
    >
      <p>
        {t(upTo ? "gameplay.imageBatchBodyUpTo" : "gameplay.imageBatchBody", {
          count,
        })}
      </p>
      <ImageBatchQuotaLines
        count={count}
        remaining={remaining}
        overflowToBalance={overflowToBalance}
        paidFromBalance={paidFromBalance}
        showUnknown
        testId="image-batch-confirm-remaining"
      />
    </ConfirmDialog>
  );
}
