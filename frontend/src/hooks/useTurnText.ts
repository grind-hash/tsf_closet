import { useCallback, useRef, useState } from "react";
import { useChat } from "../contexts/ChatContext";
import { useGame } from "../contexts/GameContext";
import { useNotification } from "../contexts/NotificationContext";
import type { ChatMessage } from "../types";
import { API_BASE } from "../utils/api";
import {
  composeFeelingContent,
  feelingMessageId,
  feelingSuffix,
} from "../utils/feelingPending";
import { useSSE } from "./useSSE";
import { useTurnEventHandlers } from "./useTurnEventHandlers";

/** サーバーが「この手番はもう本文を待っていない」と答えたときのエラーの種類 */
const NO_LONGER_PENDING_CODES = new Set([
  "text_not_pending",
  "history_not_found",
]);

interface ActiveTurnText {
  messageId: string;
  historyId: string;
  sessionId: string;
  /** 押す前のメッセージの本文。失敗したらここへ戻す */
  original: string;
  /** 押す前からあった文(臨界点のセリフなど)。本文はこの前に置く */
  suffix: string;
  text: string;
}

/**
 * 絵と本文を別の操作で作る構成で、本文を待っている手番の本文を書く。
 * 1回の呼び出しが1回の操作で、/game/history/{id}/feeling/stream へ送る。
 * 届いた本文は、その手番の心境メッセージへ流し込む。チャットを出さない画面
 * (サロンの接客)は writeHistoryText で送り、書いている途中の本文を text で受け取る。
 */
export function useTurnText() {
  const game = useGame();
  const chat = useChat();
  const { showNotification } = useNotification();
  const turnEventHandlers = useTurnEventHandlers();
  const activeRef = useRef<ActiveTurnText | null>(null);
  const [isWriting, setIsWriting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // 書いている途中の本文(書き終えると空に戻る。本文は履歴から読む)
  const [text, setText] = useState("");

  const sse = useSSE({
    ...turnEventHandlers,
    onText: (chunk) => {
      const active = activeRef.current;
      if (!active) return;
      active.text += chunk;
      setText(active.text);
      chat.updateMessage(
        active.messageId,
        composeFeelingContent(active.text, active.suffix),
        { isStreaming: true },
      );
    },
    onComplete: () => {
      const active = activeRef.current;
      activeRef.current = null;
      if (active) {
        chat.updateMessage(
          active.messageId,
          composeFeelingContent(active.text, active.suffix),
          { isStreaming: false, feelingPending: undefined },
        );
      }
      chat.setStreaming(false);
      // 履歴の心境と、待ちの印を読み直す。読み直しが済むまで「書いている」のままにし、
      // 待ちの印が残った履歴で、もう一度押せる状態に戻さない
      void game.restoreActiveSession().finally(() => {
        setIsWriting(false);
        setText("");
      });
    },
    onError: (message, code) => {
      const active = activeRef.current;
      activeRef.current = null;
      setIsWriting(false);
      setText("");
      chat.setStreaming(false);
      if (!active) return;
      // 途中まで流した本文は保存されていないので、押す前の表示へ戻す
      chat.updateMessage(active.messageId, active.original, {
        isStreaming: false,
      });
      if (code && NO_LONGER_PENDING_CODES.has(code)) {
        chat.setFeelingPending(active.historyId, null, active.sessionId);
        showNotification("info", message);
        // 履歴に残っている待ちの印も読み直す
        void game.restoreActiveSession();
        return;
      }
      setError(message);
    },
  });

  const writeText = useCallback(
    (message: ChatMessage) => {
      if (activeRef.current || !message.relatedHistoryId) return;
      activeRef.current = {
        messageId: message.id,
        historyId: message.relatedHistoryId,
        sessionId: message.sessionId,
        original: message.content,
        suffix: feelingSuffix(message.content),
        text: "",
      };
      setError(null);
      setText("");
      setIsWriting(true);
      chat.setStreaming(true);
      sse.startPostStream(
        `${API_BASE}/game/history/${encodeURIComponent(
          message.relatedHistoryId,
        )}/feeling/stream`,
        {},
      );
    },
    [chat, sse],
  );

  /** 手番の ID から本文を書く(その手番の心境メッセージがチャットに無くてもよい) */
  const writeHistoryText = useCallback(
    (historyId: string, sessionId: string) => {
      const messageId = feelingMessageId(historyId);
      const existing = chat.state.messages.find(
        (message) => message.id === messageId,
      );
      writeText(
        existing ?? {
          id: messageId,
          sessionId,
          role: "system",
          content: "",
          createdAt: new Date().toISOString(),
          isFeelingText: true,
          relatedHistoryId: historyId,
        },
      );
    },
    [chat.state.messages, writeText],
  );

  return { writeText, writeHistoryText, isWriting, error, text };
}
