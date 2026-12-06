import { useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  HAKONIWA_FUSION_INSTRUCTION_MAX,
  HAKONIWA_FUSION_PARTNERS_MAX,
  HAKONIWA_FUSION_SOURCES_MAX,
  type HakoniwaResident,
  hakoniwaMediaUrl,
} from "../../apis/hakoniwa";
import { useHakoniwa } from "../../contexts/HakoniwaContext";
import { useInsertAtCaret } from "../../hooks/useInsertAtCaret";
import { FavoritePromptInsertButton } from "../favoritePrompts/FavoritePromptButtons";
import ConfirmDialog from "../ui/ConfirmDialog";
import {
  FUSION_WEIGHT_DEFAULT,
  FUSION_WEIGHT_MAX,
  FUSION_WEIGHT_MIN,
  FUSION_WEIGHT_STEP,
  fusionOutcome,
  fusionShares,
} from "./fusionCast";
import HakoniwaPortrait from "./HakoniwaPortrait";

interface HakoniwaFusionComposerProps {
  resident: HakoniwaResident;
}

/**
 * 住民パネルの「融合」: 選んだ住民と溶け合って 1 人の住民になる。
 * 元の住民は控えておき、融合した住民のパネルから元に戻せる。控えられる元の姿には上限があり、
 * 超える融合では失われる住民を確認してから進める。
 */
export default function HakoniwaFusionComposer({
  resident,
}: HakoniwaFusionComposerProps) {
  const { t } = useTranslation();
  const { world, busy, playbackQueue, auxTextOnClick, fuse, releaseFusion } =
    useHakoniwa();
  const inputId = useId();
  const partnersLabelId = useId();
  const weightsId = useId();
  const weightsLabelId = useId();
  const sourcesId = useId();
  // 住民を切り替えても、書きかけの指示と選んだ相手を残す
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [picked, setPicked] = useState<Record<string, string[]>>({});
  const [useWeights, setUseWeights] = useState(false);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [confirmLost, setConfirmLost] = useState(false);
  const [confirmRelease, setConfirmRelease] = useState(false);

  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const draft = drafts[resident.id] ?? "";
  const insertFavoritePrompt = useInsertAtCaret(
    inputRef,
    draft,
    (next) => setDrafts((current) => ({ ...current, [resident.id]: next })),
    " ",
  );

  if (!world) return null;
  const join = (names: string[]) => names.join(t("hakoniwa.panel.listJoin"));
  const candidates = world.residents.filter((item) => item.id !== resident.id);
  const partners = candidates.filter(
    (item) =>
      !item.swapped_with && (picked[resident.id] ?? []).includes(item.id),
  );
  const members = [resident, ...partners];
  const shares = fusionShares(
    members.map((item) => item.id),
    useWeights ? weights : null,
  );
  const outcome = fusionOutcome(members, shares, world.day);
  const swappedCandidates = candidates.filter((item) => item.swapped_with);
  const selfSwapped = resident.swapped_with !== null;
  const locked = busy !== null || playbackQueue.length > 0;
  const ready = partners.length > 0 && !selfSwapped;
  const fusion = resident.fusion ?? null;

  const handlePartner = (id: string) => {
    setPicked((current) => {
      const chosen = current[resident.id] ?? [];
      return {
        ...current,
        [resident.id]: chosen.includes(id)
          ? chosen.filter((item) => item !== id)
          : [...chosen, id],
      };
    });
  };

  const start = () => {
    fuse(resident.id, {
      partnerIds: partners.map((item) => item.id),
      instruction: draft.trim(),
      weights: useWeights
        ? Object.fromEntries(
            members.map((item) => [
              item.id,
              weights[item.id] ?? FUSION_WEIGHT_DEFAULT,
            ]),
          )
        : null,
    });
  };

  const handleRun = () => {
    if (!ready) return;
    if (outcome.lost.length > 0) setConfirmLost(true);
    else start();
  };

  return (
    <>
      {fusion && (
        <div className="hakoniwa-fusion">
          <span id={sourcesId} className="hakoniwa-resident__subheading">
            {t("hakoniwa.fusion.sourcesHeading")}
          </span>
          <ul className="hakoniwa-fusion__sources" aria-labelledby={sourcesId}>
            {fusion.sources.map((source) => (
              <li key={source.id} className="hakoniwa-fusion__source">
                <HakoniwaPortrait
                  src={hakoniwaMediaUrl(source.avatar_url)}
                  alt=""
                  className="hakoniwa-directive__face"
                />
                <span className="hakoniwa-fusion__source-name">
                  {source.name}
                </span>
                <span className="hakoniwa-fusion__source-day">
                  {t("hakoniwa.fusion.sourceDay", { day: source.fused_day })}
                </span>
                <span className="hakoniwa-badge">
                  {t("hakoniwa.fusion.sourceWeight", { weight: source.weight })}
                </span>
              </li>
            ))}
          </ul>
          {fusion.story && (
            <p className="hakoniwa-note">
              {t("hakoniwa.fusion.story", { story: fusion.story })}
            </p>
          )}
          {fusion.lost.length > 0 && (
            <p className="hakoniwa-note hakoniwa-note--warning">
              {t("hakoniwa.fusion.lostList", {
                names: join(fusion.lost.map((item) => item.name)),
              })}
            </p>
          )}
          {fusion.memo_missing && (
            <p className="hakoniwa-note hakoniwa-note--warning">
              {t("hakoniwa.fusion.memoMissing")}
            </p>
          )}
          <button
            type="button"
            className="hakoniwa-button"
            onClick={() => setConfirmRelease(true)}
            disabled={locked || selfSwapped}
          >
            {t("hakoniwa.fusion.release")}
          </button>
        </div>
      )}
      <div className="hakoniwa-field-head">
        <label htmlFor={inputId}>
          <strong>{t("hakoniwa.fusion.heading")}</strong>
        </label>
        <FavoritePromptInsertButton
          onInsert={insertFavoritePrompt}
          className="hakoniwa-favorite"
          iconSize={16}
        />
      </div>
      <textarea
        ref={inputRef}
        id={inputId}
        rows={3}
        maxLength={HAKONIWA_FUSION_INSTRUCTION_MAX}
        value={draft}
        placeholder={t("hakoniwa.fusion.placeholder")}
        onChange={(event) =>
          setDrafts((current) => ({
            ...current,
            [resident.id]: event.target.value,
          }))
        }
      />
      <span id={partnersLabelId} className="hakoniwa-resident__subheading">
        {t("hakoniwa.fusion.partnersLabel", {
          max: HAKONIWA_FUSION_PARTNERS_MAX,
        })}
      </span>
      {candidates.length > 0 && (
        <div
          className="hakoniwa-directive__chips"
          role="group"
          aria-labelledby={partnersLabelId}
        >
          {candidates.map((item) => {
            const chosen = partners.some((partner) => partner.id === item.id);
            return (
              <button
                key={item.id}
                type="button"
                className={`hakoniwa-areas__chip${chosen ? " is-active" : ""}`}
                aria-pressed={chosen}
                disabled={
                  item.swapped_with !== null ||
                  (!chosen && partners.length >= HAKONIWA_FUSION_PARTNERS_MAX)
                }
                onClick={() => handlePartner(item.id)}
              >
                <HakoniwaPortrait
                  src={hakoniwaMediaUrl(item.display_avatar_url)}
                  alt=""
                  className="hakoniwa-directive__face"
                />
                {item.name}
              </button>
            );
          })}
        </div>
      )}
      {selfSwapped ? (
        <p className="hakoniwa-note hakoniwa-note--warning">
          {t("hakoniwa.fusion.selfSwapped", { name: resident.name })}
        </p>
      ) : (
        <p className="hakoniwa-note">
          {candidates.length === 0
            ? t("hakoniwa.fusion.noCandidates")
            : partners.length > 0
              ? t("hakoniwa.fusion.nameNote", { name: outcome.name })
              : t("hakoniwa.fusion.partnersEmpty")}
        </p>
      )}
      {!selfSwapped && swappedCandidates.length > 0 && (
        <p className="hakoniwa-note">
          {t("hakoniwa.fusion.partnerSwapped", {
            names: join(swappedCandidates.map((item) => item.name)),
          })}
        </p>
      )}
      <label className="hakoniwa-toggle" htmlFor={weightsId}>
        <span>
          {t("hakoniwa.fusion.useWeights")}
          <small className="hakoniwa-toggle__hint">
            {t("hakoniwa.fusion.useWeightsHint")}
          </small>
        </span>
        <input
          id={weightsId}
          type="checkbox"
          className="hakoniwa-toggle__input"
          checked={useWeights}
          onChange={(event) => setUseWeights(event.target.checked)}
        />
        <span className="hakoniwa-toggle__switch" aria-hidden />
      </label>
      {useWeights && (
        <div
          className="hakoniwa-fusion__weights"
          role="group"
          aria-labelledby={weightsLabelId}
        >
          <span id={weightsLabelId} className="hakoniwa-resident__subheading">
            {t("hakoniwa.fusion.weightsLabel")}
          </span>
          {members.map((item) => (
            <div className="hakoniwa-relation-edit__row" key={item.id}>
              <span className="hakoniwa-relation-edit__name">{item.name}</span>
              <input
                type="range"
                min={FUSION_WEIGHT_MIN}
                max={FUSION_WEIGHT_MAX}
                step={FUSION_WEIGHT_STEP}
                value={weights[item.id] ?? FUSION_WEIGHT_DEFAULT}
                aria-label={t("hakoniwa.fusion.weightOf", { name: item.name })}
                onChange={(event) =>
                  setWeights((current) => ({
                    ...current,
                    [item.id]: Number(event.target.value),
                  }))
                }
              />
              <span className="hakoniwa-relation-edit__value">
                {t("hakoniwa.fusion.sourceWeight", {
                  weight: shares[item.id],
                })}
              </span>
            </div>
          ))}
          <p className="hakoniwa-note">{t("hakoniwa.fusion.weightsNote")}</p>
        </div>
      )}
      {ready && outcome.lost.length > 0 && (
        <p className="hakoniwa-note hakoniwa-note--warning">
          {t("hakoniwa.fusion.lostWarning", {
            max: HAKONIWA_FUSION_SOURCES_MAX,
            names: join(outcome.lost.map((item) => item.name)),
          })}
        </p>
      )}
      <button
        type="button"
        className="hakoniwa-button hakoniwa-button--primary"
        onClick={handleRun}
        disabled={!ready || locked}
      >
        {busy === "fusion" ? (
          <>
            <span className="hakoniwa-spinner" aria-hidden />
            {t("hakoniwa.fusion.running")}
          </>
        ) : (
          t("hakoniwa.fusion.run")
        )}
      </button>
      <p className="hakoniwa-note">
        {t(
          auxTextOnClick ? "hakoniwa.fusion.noteLater" : "hakoniwa.fusion.note",
        )}
      </p>

      <ConfirmDialog
        open={confirmLost}
        title={t("hakoniwa.fusion.lostTitle")}
        confirmLabel={t("hakoniwa.fusion.run")}
        cancelLabel={t("hakoniwa.residentForm.cancel")}
        onCancel={() => setConfirmLost(false)}
        onConfirm={() => {
          setConfirmLost(false);
          start();
        }}
      >
        <p>
          {t("hakoniwa.fusion.lostBody", {
            max: HAKONIWA_FUSION_SOURCES_MAX,
            names: join(outcome.lost.map((item) => item.name)),
          })}
        </p>
      </ConfirmDialog>
      {fusion && (
        <ConfirmDialog
          open={confirmRelease}
          title={t("hakoniwa.fusion.releaseTitle")}
          confirmLabel={t("hakoniwa.fusion.releaseConfirm")}
          cancelLabel={t("hakoniwa.residentForm.cancel")}
          onCancel={() => setConfirmRelease(false)}
          onConfirm={() => {
            setConfirmRelease(false);
            void releaseFusion(resident.id);
          }}
        >
          <p>
            {t("hakoniwa.fusion.releaseBody", {
              names: join(fusion.sources.map((item) => item.name)),
            })}
          </p>
          {fusion.lost.length > 0 && (
            <p>
              {t("hakoniwa.fusion.releaseLost", {
                names: join(fusion.lost.map((item) => item.name)),
              })}
            </p>
          )}
        </ConfirmDialog>
      )}
    </>
  );
}
