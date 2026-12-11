import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import {
  clampHistoryLookbackCount,
  HISTORY_LOOKBACK_MAX,
  HISTORY_LOOKBACK_MIN,
} from "../../utils/historyLookback";

function parseCount(text: string): number | null {
  const value = Number.parseInt(text, 10);
  return Number.isNaN(value) ? null : value;
}

/**
 * 履歴遡及件数の入力欄。打っている途中の値(「15」の「1」など)は丸めずに持ち、
 * 範囲に入った時点と、欄を離れたとき・Enter で保存する。範囲外は確定時に丸める。
 */
export default function HistoryLookbackCountInput() {
  const { t } = useTranslation();
  const { state, setHistoryLookbackCount } = useSettings();
  const saved = state.historyLookbackCount;
  const [draft, setDraft] = useState(String(saved));

  // 読み込み・保存の失敗で保存済みの値が変わったら、下書きもそろえる
  useEffect(() => {
    setDraft(String(saved));
  }, [saved]);

  const save = (next: number) => {
    if (next !== saved) void setHistoryLookbackCount(next);
  };

  const commit = () => {
    const value = parseCount(draft);
    const next = value === null ? saved : clampHistoryLookbackCount(value);
    setDraft(String(next));
    save(next);
  };

  return (
    <input
      type="number"
      min={HISTORY_LOOKBACK_MIN}
      max={HISTORY_LOOKBACK_MAX}
      step={1}
      value={draft}
      onChange={(e) => {
        setDraft(e.target.value);
        const value = parseCount(e.target.value);
        if (
          value !== null &&
          value >= HISTORY_LOOKBACK_MIN &&
          value <= HISTORY_LOOKBACK_MAX
        ) {
          save(value);
        }
      }}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          commit();
        }
      }}
      className="settings-screen__number-input"
      aria-label={t("settings.historyLookbackCount")}
    />
  );
}
