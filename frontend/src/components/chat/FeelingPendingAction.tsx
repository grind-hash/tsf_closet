import { useTranslation } from "react-i18next";
import { useChat } from "../../contexts/ChatContext";
import { useGame } from "../../contexts/GameContext";
import { useTurnText } from "../../hooks/useTurnText";
import type { ChatMessage } from "../../types";

interface FeelingPendingActionProps {
  message: ChatMessage;
}

/**
 * 本文をまだ書いていない手番の心境メッセージに置く操作。
 * 絵と本文を別の操作で作る構成で出る。1回押すと本文を1回書く。
 * 依頼モードの手番は、採点と反応をまとめて受け取る。
 */
export function FeelingPendingAction({ message }: FeelingPendingActionProps) {
  const { t } = useTranslation();
  const { state: gameState } = useGame();
  const { state: chatState } = useChat();
  const { writeText, isWriting, error } = useTurnText();
  const variant = message.feelingPending === "request" ? "Request" : "";
  const isBusy = gameState.isTransforming || chatState.isStreaming;

  return (
    <div className="chat-message__pending" data-testid="feeling-pending">
      {isWriting ? (
        <div className="chat-message__pending-progress" role="status">
          <span className="chat-message__pending-spinner" aria-hidden="true" />
          {t(`chat.feelingPending.writing${variant}`)}
        </div>
      ) : (
        <>
          <button
            type="button"
            className="chat-message__pending-btn"
            onClick={() => writeText(message)}
            disabled={isBusy}
          >
            {t(`chat.feelingPending.ask${variant}`)}
          </button>
          <p className="chat-message__pending-hint">
            {t(`chat.feelingPending.hint${variant}`)}
          </p>
        </>
      )}
      {error && !isWriting && (
        <p className="chat-message__pending-error" role="alert">
          {t("chat.feelingPending.failed", { message: error })}
        </p>
      )}
    </div>
  );
}
