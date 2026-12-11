import { useCallback, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useChat } from "../contexts/ChatContext";
import { useGame } from "../contexts/GameContext";
import { useNotification } from "../contexts/NotificationContext";
import { useSettings } from "../contexts/SettingsContext";
import { toFeelingPendingKind } from "../utils/feelingPending";
import { useSSE } from "./useSSE";
import { useTurnEventHandlers } from "./useTurnEventHandlers";

export function useGameSSE() {
  const { t } = useTranslation();
  const game = useGame();
  const chat = useChat();
  const settings = useSettings();
  const { showNotification } = useNotification();
  const turnEventHandlers = useTurnEventHandlers();
  const activePendingTokenRef = useRef<string | null>(null);

  const resolvePendingToken = useCallback(() => {
    if (activePendingTokenRef.current) {
      return activePendingTokenRef.current;
    }
    return chat.getLatestPendingIdentity()?.tempToken ?? null;
  }, [chat]);

  const sse = useSSE({
    ...turnEventHandlers,
    onText: (chunk) => {
      game.appendFeelingText(chunk);
    },
    onTextReset: () => {
      game.clearFeelingText();
    },
    onTextFiltered: (message) => {
      showNotification(
        "warning",
        t("gameplay.textFilteredTitle"),
        message || undefined,
        8000,
      );
    },
    onTextError: (message) => {
      showNotification("warning", t("gameplay.textErrorTitle"), message, 8000);
    },
    onImage: async (_image, historyId, seed) => {
      const tempToken = resolvePendingToken();
      if (tempToken) {
        chat.resolvePendingIdentity(tempToken, historyId);
      }
      game.updateFromSSE({ image: _image, historyId, seed });
      await game.restoreActiveSession();
    },
    onSurroundingsImage: (imageBase64, historyId, seed) => {
      game.setLastSurroundingsImage({ imageBase64, historyId, seed });
    },
    onStats: (stats) => {
      game.updateStats(stats);
    },
    onCritical: (data) => {
      game.appendFeelingText(`\n\n【${data.name}】\n${data.speech}`);
    },
    onEnding: (data) => {
      game.setEnding({
        id: data.ending_id,
        name: data.title,
        description: data.description,
        triggerCondition: "",
        badge: data.badge,
        speech: data.final_speech,
        summary: data.summary,
      });
    },
    onComplete: (historyId, transformationCount, textPending) => {
      const tempToken = resolvePendingToken();
      if (tempToken) {
        chat.finalizePendingIdentity(tempToken, historyId);
      }
      // 本文を別の操作で書く手番なら、心境の場所に「書く」ボタンを置く。
      // 新しい手番が保存されたら、前の手番の待ちはサーバー側でも消えている
      if (historyId && game.state.sessionId) {
        chat.setFeelingPending(
          historyId,
          toFeelingPendingKind(textPending) ?? null,
          game.state.sessionId,
        );
      }
      activePendingTokenRef.current = null;
      chat.setStreaming(false);
      game.setTransformationCount(transformationCount);
      game.setTransforming(false);
      // NanoGPT: 次の定期の読み込みを待たずに、残りと料金の表示を手番に追いつかせる
      if (settings.state.nanogptInUse) void settings.nanogpt.refresh();
      if (settings.state.playMemoryEnabled) {
        void game.restoreActiveSession();
      }
      // FR-010: 複数人モード時、バックエンドが主人公レコードを
      // 自動 upsert するため、CharacterPanel の表示を最新化する。
      if (
        settings.state.enableMultiplePeople &&
        settings.state.multiCharacterPanelEnabled
      ) {
        void game.loadSessionCharacters();
      }
    },
    onRealityAttributeAdded: (data) => {
      game.updateAttributesFromSSE({
        id: data.attribute_id,
        text: data.attribute_text,
      });
      if (settings.state.showRealityAttributeNotification) {
        const message =
          t("settings.realityAttributeAddedMsg", {
            attr: data.attribute_text,
          }) +
          "\n" +
          t("settings.realityAttributeAddedLink");
        showNotification(
          "info",
          t("settings.realityAttributeAdded"),
          message,
          8000,
        );
      }
    },
    onError: (message) => {
      const tempToken = resolvePendingToken();
      if (tempToken) {
        chat.failPendingIdentity(tempToken);
      }
      activePendingTokenRef.current = null;
      chat.setStreaming(false);
      game.setError(message);
      game.setTransforming(false);
    },
  });

  const startPostStream = useCallback(
    (url: string, body: Record<string, unknown>, tempToken?: string) => {
      activePendingTokenRef.current = tempToken ?? null;
      chat.setStreaming(true);
      game.clearFeelingText();
      game.setTransforming(true);
      sse.startPostStream(url, body);
    },
    [chat, game, sse],
  );

  const startStream = useCallback(
    (url: string, tempToken?: string) => {
      activePendingTokenRef.current = tempToken ?? null;
      chat.setStreaming(true);
      game.clearFeelingText();
      game.setTransforming(true);
      sse.startStream(url);
    },
    [chat, game, sse],
  );

  return {
    startPostStream,
    startStream,
    stopStream: sse.stopStream,
    isStreaming: sse.isStreaming,
  };
}
