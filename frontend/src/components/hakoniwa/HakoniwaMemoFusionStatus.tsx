import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  HAKONIWA_FUSION_SOURCES_MAX,
  type HakoniwaMemoFusionGroup,
  type HakoniwaResident,
} from "../../apis/hakoniwa";
import { useHakoniwa } from "../../contexts/HakoniwaContext";
import ConfirmDialog from "../ui/ConfirmDialog";
import { fusionOutcome, fusionShares } from "./fusionCast";

const REASON_KEYS = {
  member_missing: "hakoniwa.memoFusion.reasonMissing",
  too_many_members: "hakoniwa.memoFusion.reasonTooMany",
  in_swap: "hakoniwa.memoFusion.reasonSwap",
} as const;

/**
 * 世界のメモから読み取った住民の融合。読み取るだけでは融合させず、組ごとの「融合させる」で
 * 反映する。メモから記述が消えても自動では戻さない(戻すのは住民パネルの「元の住民に戻す」)。
 */
export default function HakoniwaMemoFusionStatus() {
  const { t } = useTranslation();
  const { world, busy, playbackQueue, planMemoFusion, applyMemoFusion } =
    useHakoniwa();
  const [confirmLost, setConfirmLost] = useState<{
    index: number;
    names: string;
  } | null>(null);
  // 押した組だけを進行中の表示にする
  const [applying, setApplying] = useState<number | null>(null);
  if (!world) return null;
  const memoFusion = world.memo_fusion ?? { planned: true, groups: [] };
  const locked = busy !== null || playbackQueue.length > 0;
  const join = (names: string[]) => names.join(t("hakoniwa.panel.listJoin"));

  if (busy === "memoFusion") {
    return (
      <div className="hakoniwa-progress" role="status">
        <span className="hakoniwa-spinner" aria-hidden />
        {t("hakoniwa.memoFusion.planning")}
      </div>
    );
  }
  if (!memoFusion.planned) {
    return (
      <div className="hakoniwa-settings__memo-look">
        <div className="hakoniwa-settings__memo-look-head">
          <p className="hakoniwa-note">{t("hakoniwa.memoFusion.unread")}</p>
          <button
            type="button"
            className="hakoniwa-button hakoniwa-button--ghost"
            onClick={() => void planMemoFusion()}
            disabled={locked}
          >
            {t("hakoniwa.memoFusion.read")}
          </button>
        </div>
      </div>
    );
  }

  /** この組を融合させると失われる元の姿の名前(無ければ空) */
  const lostNames = (group: HakoniwaMemoFusionGroup) => {
    const members = group.resident_ids
      .map((id) => world.residents.find((item) => item.id === id))
      .filter((item): item is HakoniwaResident => item !== undefined);
    const ids = members.map((item) => item.id);
    const shares =
      Object.keys(group.weights).length > 0
        ? group.weights
        : fusionShares(ids, null);
    return fusionOutcome(members, shares, world.day).lost.map(
      (item) => item.name,
    );
  };

  const apply = (index: number) => {
    setApplying(index);
    applyMemoFusion(index);
  };

  const handleApply = (group: HakoniwaMemoFusionGroup) => {
    const lost = lostNames(group);
    if (lost.length > 0) {
      setConfirmLost({ index: group.index, names: join(lost) });
    } else {
      apply(group.index);
    }
  };

  return (
    <div className="hakoniwa-settings__memo-look">
      <div className="hakoniwa-settings__memo-look-head">
        {memoFusion.groups.length > 0 ? (
          <strong>{t("hakoniwa.memoFusion.heading")}</strong>
        ) : (
          <p className="hakoniwa-note">{t("hakoniwa.memoFusion.none")}</p>
        )}
        <button
          type="button"
          className="hakoniwa-button hakoniwa-button--ghost"
          onClick={() => void planMemoFusion(true)}
          disabled={locked}
        >
          {t("hakoniwa.memoFusion.reread")}
        </button>
      </div>
      {memoFusion.groups.length > 0 && (
        <ul className="hakoniwa-memo-fusion">
          {memoFusion.groups.map((group) => (
            <li key={group.index} className="hakoniwa-memo-fusion__item">
              <span className="hakoniwa-memo-fusion__text">
                <span className="hakoniwa-memo-fusion__names">
                  {group.names.join(t("hakoniwa.memoFusion.join"))}
                </span>
                {group.note && (
                  <span className="hakoniwa-memo-fusion__note">
                    {group.note}
                  </span>
                )}
                {group.status === "invalid" && group.reason && (
                  <span className="hakoniwa-note hakoniwa-note--warning">
                    {t(REASON_KEYS[group.reason])}
                  </span>
                )}
              </span>
              {group.status === "pending" && (
                <button
                  type="button"
                  className="hakoniwa-button hakoniwa-button--primary"
                  onClick={() => handleApply(group)}
                  disabled={locked}
                >
                  {busy === "fusion" && applying === group.index ? (
                    <>
                      <span className="hakoniwa-spinner" aria-hidden />
                      {t("hakoniwa.fusion.running")}
                    </>
                  ) : (
                    t("hakoniwa.fusion.run")
                  )}
                </button>
              )}
              {group.status === "applied" && (
                <span className="hakoniwa-badge hakoniwa-badge--accent">
                  {t("hakoniwa.memoFusion.applied")}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      {memoFusion.groups.length > 0 && (
        <p className="hakoniwa-note">{t("hakoniwa.memoFusion.note")}</p>
      )}
      <ConfirmDialog
        open={confirmLost !== null}
        title={t("hakoniwa.fusion.lostTitle")}
        confirmLabel={t("hakoniwa.fusion.run")}
        cancelLabel={t("hakoniwa.residentForm.cancel")}
        onCancel={() => setConfirmLost(null)}
        onConfirm={() => {
          if (confirmLost) apply(confirmLost.index);
          setConfirmLost(null);
        }}
      >
        <p>
          {t("hakoniwa.fusion.lostBody", {
            max: HAKONIWA_FUSION_SOURCES_MAX,
            names: confirmLost?.names ?? "",
          })}
        </p>
      </ConfirmDialog>
    </div>
  );
}
