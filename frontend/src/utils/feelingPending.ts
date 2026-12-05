import type { ChatMessage, FeelingPendingKind } from "../types";
import { stripHintMarkers } from "./hintMarkers";

/** 心境メッセージの本文の先頭に付ける印 */
export const FEELING_PREFIX = "💭 ";

/** API の text_pending を画面側の種類へ直す。知らない値は待ちなしとして扱う */
export function toFeelingPendingKind(
  value: unknown,
): FeelingPendingKind | undefined {
  return value === "feeling" || value === "request" ? value : undefined;
}

/** 手番の心境メッセージの ID */
export function feelingMessageId(historyId: string): string {
  return `feeling-${historyId}`;
}

interface FeelingPendingChange {
  historyId: string;
  /** null はその手番の待ちを外す */
  kind: FeelingPendingKind | null;
  sessionId: string;
  createdAt: string;
}

/**
 * 本文を待つ手番を1つに決め、チャットのメッセージへ反映する。
 * 待てるのは最新の手番だけなので、ほかの手番の待ちは外す。
 * 本文の無い待ちメッセージは、外すときに消す。
 */
export function applyFeelingPending(
  messages: ChatMessage[],
  { historyId, kind, sessionId, createdAt }: FeelingPendingChange,
): ChatMessage[] {
  const targetId = feelingMessageId(historyId);
  const next = messages.flatMap((message) => {
    if (!message.feelingPending) return [message];
    if (kind !== null && message.relatedHistoryId === historyId) {
      return [message];
    }
    return message.content.trim()
      ? [{ ...message, feelingPending: undefined }]
      : [];
  });
  if (kind === null) return next;

  if (next.some((message) => message.id === targetId)) {
    return next.map((message) =>
      message.id === targetId ? { ...message, feelingPending: kind } : message,
    );
  }
  return [
    ...next,
    {
      id: targetId,
      sessionId,
      role: "system",
      content: "",
      createdAt,
      isFeelingText: true,
      relatedHistoryId: historyId,
      feelingPending: kind,
    },
  ];
}

/**
 * 書きはじめる前からメッセージにあった文(臨界点のセリフなど)。
 * 本文はこの前に置く。
 */
export function feelingSuffix(content: string): string {
  const body = content.startsWith(FEELING_PREFIX)
    ? content.slice(FEELING_PREFIX.length)
    : content;
  return body.trim() ? body : "";
}

/** 届いた本文と、もとからあった文を1つの心境メッセージにする */
export function composeFeelingContent(text: string, suffix: string): string {
  return `${FEELING_PREFIX}${stripHintMarkers(text)}${suffix}`;
}
