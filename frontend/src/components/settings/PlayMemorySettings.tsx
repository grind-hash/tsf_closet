import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  type PlayMemoryContinuation,
  useGame,
} from "../../contexts/GameContext";
import { useSettings } from "../../contexts/SettingsContext";
import { textGenerationNeedsClick } from "../../utils/novelaiTextPolicy";
import "./PlayMemorySettings.css";

export default function PlayMemorySettings() {
  const { t } = useTranslation();
  const { state: settings } = useSettings();
  const { state, updatePlayMemory, regeneratePlayMemory } = useGame();
  const memory = state.playMemory;
  const [draft, setDraft] = useState(memory.userText ?? "");
  const [busy, setBusy] = useState<"save" | "regenerate" | "toggle" | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);
  // 作り直しでまだ取り込んでいない分。押すごとに続きを1回ぶん取り込む。
  // 続きの位置はセッションごとなので、別のセッションでは使わない
  const [pending, setPending] = useState<{
    sessionId: string | null;
    continuation: PlayMemoryContinuation | null;
  }>({ sessionId: null, continuation: null });
  const continuation =
    pending.sessionId === state.sessionId ? pending.continuation : null;
  const manualOnly = textGenerationNeedsClick(settings, "aux");

  useEffect(() => setDraft(memory.userText ?? ""), [memory.userText]);

  const regenerate = (offset: number) =>
    run("regenerate", async () => {
      const sessionId = state.sessionId;
      const next = await regeneratePlayMemory(settings.language, offset);
      setPending({ sessionId, continuation: next });
    });

  const run = async (
    kind: "save" | "regenerate" | "toggle",
    action: () => Promise<void>,
  ) => {
    setBusy(kind);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : t("settings.playMemory.error"),
      );
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="play-memory">
      <label className="play-memory__toggle">
        <span>{t("settings.playMemory.system")}</span>
        <input
          type="checkbox"
          checked={memory.systemEnabled}
          disabled={busy !== null}
          onChange={(event) =>
            void run("toggle", () =>
              updatePlayMemory({ system_enabled: event.target.checked }),
            )
          }
        />
      </label>
      <textarea
        className="right-panel__textarea play-memory__textarea"
        value={memory.systemText ?? ""}
        readOnly
        rows={5}
        placeholder={t("settings.playMemory.systemPlaceholder")}
      />
      {memory.systemUpdatedAt && (
        <small>
          {t("settings.playMemory.updatedAt", {
            value: new Date(memory.systemUpdatedAt).toLocaleString(),
          })}
        </small>
      )}
      {manualOnly && (
        <small className="play-memory__note">
          {t("settings.playMemory.manualOnlyNote")}
        </small>
      )}
      <button
        type="button"
        className="right-panel__btn-primary play-memory__button"
        disabled={!state.sessionId || busy !== null}
        onClick={() => void regenerate(0)}
      >
        {busy === "regenerate"
          ? t("settings.playMemory.regenerating")
          : t("settings.playMemory.regenerate")}
      </button>
      {continuation && (
        <>
          <button
            type="button"
            className="right-panel__btn-primary play-memory__button"
            disabled={!state.sessionId || busy !== null}
            onClick={() => void regenerate(continuation.nextOffset)}
          >
            {t("settings.playMemory.continue", {
              count: continuation.remaining,
            })}
          </button>
          <small className="play-memory__note">
            {t("settings.playMemory.continueNote")}
          </small>
        </>
      )}

      <label className="play-memory__toggle">
        <span>{t("settings.playMemory.user")}</span>
        <input
          type="checkbox"
          checked={memory.userEnabled}
          disabled={busy !== null}
          onChange={(event) =>
            void run("toggle", () =>
              updatePlayMemory({ user_enabled: event.target.checked }),
            )
          }
        />
      </label>
      <textarea
        className="right-panel__textarea play-memory__textarea"
        value={draft}
        maxLength={4000}
        rows={5}
        onChange={(event) => setDraft(event.target.value)}
        placeholder={t("settings.playMemory.userPlaceholder")}
      />
      <small>{draft.length} / 4000</small>
      <button
        type="button"
        className="right-panel__btn-primary play-memory__button"
        disabled={
          !state.sessionId || busy !== null || draft === (memory.userText ?? "")
        }
        onClick={() =>
          void run("save", () => updatePlayMemory({ user_text: draft }))
        }
      >
        {busy === "save"
          ? t("settings.playMemory.saving")
          : t("settings.playMemory.save")}
      </button>
      {error && <p className="play-memory__error">{error}</p>}
    </div>
  );
}
