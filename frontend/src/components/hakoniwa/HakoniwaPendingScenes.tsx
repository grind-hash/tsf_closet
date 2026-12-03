import { useTranslation } from "react-i18next";
import { useHakoniwa } from "../../contexts/HakoniwaContext";

/**
 * ステージの下に並べる、まだ見ていない場面(対面・変身や改変への周りの反応)。
 * ほかの操作の中では作らず、ここのボタンを押した分だけ 1 件ずつ作る。
 * 押さなくても先へ進める(反応は 1 日進めると消える)。
 */
export default function HakoniwaPendingScenes() {
  const { t } = useTranslation();
  const { world, busy, playbackQueue, watchConfrontation, watchReaction } =
    useHakoniwa();
  if (!world) return null;

  const reactions = world.pending_reactions ?? [];
  const confrontation = world.dissonance.confrontation_pending === true;
  if (!confrontation && reactions.length === 0) return null;

  const disabled = busy !== null || playbackQueue.length > 0;
  const nameOf = (residentId: string) =>
    world.residents.find((resident) => resident.id === residentId)?.name ?? "";

  return (
    <section
      className="hakoniwa-pending"
      aria-label={t("hakoniwa.pending.label")}
      data-testid="hakoniwa-pending"
    >
      {confrontation && (
        <div className="hakoniwa-pending__row">
          <span className="hakoniwa-pending__text">
            {t("hakoniwa.pending.confrontation")}
          </span>
          <button
            type="button"
            className="hakoniwa-button hakoniwa-button--primary"
            disabled={disabled}
            onClick={() => void watchConfrontation()}
          >
            {busy === "confrontation" ? (
              <>
                <span className="hakoniwa-spinner" aria-hidden />
                {t("hakoniwa.pending.watchingConfrontation")}
              </>
            ) : (
              t("hakoniwa.pending.watchConfrontation")
            )}
          </button>
        </div>
      )}
      {reactions.map((reaction) => (
        <div key={reaction.id} className="hakoniwa-pending__row">
          <span className="hakoniwa-pending__text">
            {t(`hakoniwa.pending.${reaction.kind}`, {
              name: nameOf(reaction.resident_id),
            })}
          </span>
          <button
            type="button"
            className="hakoniwa-button"
            disabled={disabled}
            onClick={() => void watchReaction(reaction.id)}
          >
            {busy === "reaction" ? (
              <>
                <span className="hakoniwa-spinner" aria-hidden />
                {t("hakoniwa.pending.watchingReaction")}
              </>
            ) : (
              t("hakoniwa.pending.watchReaction")
            )}
          </button>
        </div>
      ))}
      {reactions.length > 0 && (
        <p className="hakoniwa-note">{t("hakoniwa.pending.reactionNote")}</p>
      )}
    </section>
  );
}
