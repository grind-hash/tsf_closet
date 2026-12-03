import { useTranslation } from "react-i18next";
import { useCharacterChat } from "../../contexts/CharacterChatContext";

/**
 * 入力欄のすぐ上に置く「ここまでの会話を覚えてもらう」。
 * 会話の要約を自動で作らない構成(補助の文章生成も NovelAI へ向かう)で、要約して
 * いない発言がたまったときに出す。押すと要約を 1 回作る。作っている間は進捗を出す。
 */
export default function CharacterChatSummaryChip() {
  const { t } = useTranslation();
  const { sending, summaryBusy, summarizeThread } = useCharacterChat();
  if (summaryBusy) {
    return (
      <span className="character-chat__progress" role="status">
        <span />
        {t("characterChat.thread.phase.memory")}
      </span>
    );
  }
  return (
    <button
      type="button"
      className="character-chat__proposal-chip"
      disabled={sending}
      title={t("characterChat.room.summarizeHint")}
      onClick={() => void summarizeThread()}
    >
      {t("characterChat.room.summarize")}
    </button>
  );
}
