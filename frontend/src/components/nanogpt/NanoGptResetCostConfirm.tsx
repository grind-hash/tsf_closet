import { useTranslation } from "react-i18next";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import ConfirmDialog from "../ui/ConfirmDialog";

interface NanoGptResetCostConfirmProps {
  open: boolean;
  /** 戻した・やめたのどちらでも呼ぶ */
  onClose: () => void;
}

/**
 * NanoGPT の料金の表示(従量課金に換算した参考額・請求された額)を 0 に戻す前の確認。
 * 戻した数字は元に戻せないので、戻すボタンを置く場所(上端の帯・設定画面)で共用する。
 * 帯の中に置くと帯の書体を引き継ぐため、帯の要素の外に置く。
 */
export default function NanoGptResetCostConfirm({
  open,
  onClose,
}: NanoGptResetCostConfirmProps) {
  const { t } = useTranslation();
  const view = useNanogptUsageView();
  return (
    <ConfirmDialog
      open={open}
      testId="nanogpt-reset-cost-confirm"
      title={t("gameplay.nanogptResetCostConfirmTitle")}
      confirmLabel={t("gameplay.nanogptResetCostConfirmProceed")}
      cancelLabel={t("gameplay.nanogptResetCostConfirmCancel")}
      dismissible
      onConfirm={() => {
        view.resetCost();
        onClose();
      }}
      onCancel={onClose}
    >
      <p>
        {t("gameplay.nanogptResetCostConfirmBody", {
          reference: view.reference,
          charged: view.charged,
        })}
      </p>
      <p>{t("gameplay.nanogptResetCostConfirmNote")}</p>
    </ConfirmDialog>
  );
}
