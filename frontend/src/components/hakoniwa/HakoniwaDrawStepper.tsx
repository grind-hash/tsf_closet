import { useTranslation } from "react-i18next";
import { useHakoniwa } from "../../contexts/HakoniwaContext";
import { useSettings } from "../../contexts/SettingsContext";
import { drawingNeedsClick } from "../../utils/imageGenerationPolicy";
import ConfirmDialog from "../ui/ConfirmDialog";

/**
 * NovelAI のとき、自動やまとめての生成の代わりに積んだ絵を 1 枚ずつ描く画面。
 * 「描く」を 1 回押すごとに先頭の 1 枚だけを描く(NovelAI は生成ごとに人の操作が要る)。
 * 開幕の演出中は出さず、終わってから出す。
 * NanoGPT で、まとめて生成する前の確認をやめたときの残りもここへ回る。
 */
export default function HakoniwaDrawStepper() {
  const { t } = useTranslation();
  const { drawQueue, drawingNext, drawNext, closeDrawQueue, opening } =
    useHakoniwa();
  const { state: settingsState } = useSettings();
  const next = drawQueue?.jobs[0];
  // 1 枚ずつにしている理由(NovelAI の方針か、まとめての生成をやめたか)
  const lead = drawingNeedsClick(settingsState)
    ? t("hakoniwa.draw.lead")
    : t("hakoniwa.draw.leadDeclined");

  return (
    <ConfirmDialog
      open={Boolean(drawQueue && next && !opening)}
      title={t("hakoniwa.draw.title")}
      confirmLabel={
        drawingNext
          ? t("hakoniwa.draw.drawing")
          : t("hakoniwa.draw.drawButton", {
              count: drawQueue?.jobs.length ?? 0,
            })
      }
      cancelLabel={t("hakoniwa.draw.close")}
      onConfirm={drawNext}
      onCancel={closeDrawQueue}
      busy={drawingNext}
      testId="hakoniwa-draw-stepper"
    >
      <p>{lead}</p>
      {drawQueue && next && (
        <p className="hakoniwa-draw-stepper__status" role="status">
          {drawingNext && <span className="hakoniwa-spinner" aria-hidden />}
          {t("hakoniwa.draw.next", { label: next.label })}
          {drawQueue.total > 1 && (
            <>
              {" "}
              {t("hakoniwa.draw.progress", {
                done: drawQueue.done,
                total: drawQueue.total,
              })}
            </>
          )}
        </p>
      )}
    </ConfirmDialog>
  );
}
