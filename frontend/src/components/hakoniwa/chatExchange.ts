import type { HakoniwaChatEntry } from "../../apis/hakoniwa";

/** 会話の外での住民の発言(一言・タッチの反応)の kind */
export const CHAT_ASIDE_KINDS = ["greeting", "touch"] as const;
export type HakoniwaChatAsideKind = (typeof CHAT_ASIDE_KINDS)[number];

export function chatAsideKind(
  entry: HakoniwaChatEntry | undefined,
): HakoniwaChatAsideKind | null {
  const kind = entry?.kind;
  return CHAT_ASIDE_KINDS.find((item) => item === kind) ?? null;
}

/**
 * 会話の窓に出す最新の返事(プレイヤー以外の最後の発言)と、その前のプレイヤーの最後の言葉。
 * 変身のあとは [player, system, resident] の順なので、返事の直前とは限らない。
 * 最新が一言・タッチの反応なら、プレイヤーの言葉への返事ではないので lastPlayerLine は無し。
 */
export function latestExchange(history: HakoniwaChatEntry[]): {
  latest: HakoniwaChatEntry | undefined;
  lastPlayerLine: string | undefined;
} {
  let index = history.length - 1;
  while (index >= 0 && history[index].role === "player") index -= 1;
  const latest = index >= 0 ? history[index] : undefined;
  if (index === history.length - 1 && chatAsideKind(latest)) {
    return { latest, lastPlayerLine: undefined };
  }
  for (let at = (index >= 0 ? index : history.length) - 1; at >= 0; at -= 1) {
    if (history[at].role === "player") {
      return { latest, lastPlayerLine: history[at].text };
    }
  }
  return { latest, lastPlayerLine: undefined };
}
