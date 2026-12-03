/**
 * NovelAI の文章生成の方針(生成 1 回ごとに人の操作)に合わせて止めるモードの判定。
 *
 * 止めるかどうかはバックエンド(providers.novelai_text_blocked_modes)が決め、
 * SettingsContext の novelaiTextBlockedModes に入る。ここでは名前の対応だけを持つ。
 */

/** 画面ごと止めるモード */
export type NovelaiTextScreenMode =
  | "game"
  | "adventure"
  | "characterChat"
  | "salon"
  | "hakoniwa";

/** 補助の文章生成の送り先を選んでも使えないモード(本文を何回も作る) */
const AUX_NOT_ENOUGH: ReadonlySet<NovelaiTextScreenMode> = new Set([
  "salon",
  "hakoniwa",
]);

export function isNovelaiTextModeBlocked(
  settings: { novelaiTextBlockedModes: readonly string[] },
  mode: NovelaiTextScreenMode | "memory",
): boolean {
  return settings.novelaiTextBlockedModes.includes(mode);
}

/** 補助の文章生成の送り先を選べば使えるようになるか */
export function auxProviderUnblocks(mode: NovelaiTextScreenMode): boolean {
  return !AUX_NOT_ENOUGH.has(mode);
}

/**
 * NovelAI の文章を 1 回の操作で 1 回までにするか。
 *
 * - "main": 本文が NovelAI へ向かう。1 回の操作で本文を何回も作らない
 * - "aux": 補助(判定・タグづくり・要約など)も NovelAI へ向かう。本文に続けて補助を
 *   自動では作らず、ボタンを押したときに 1 回だけ作る
 *
 * 判定はバックエンド(providers.novelai_main_text_limited / novelai_aux_text_limited)が
 * 行い、SettingsContext に入る。「NovelAI でも以前の動きを使う」が ON ならどちらも false。
 */
export function textGenerationNeedsClick(
  settings: {
    novelaiMainTextLimited: boolean;
    novelaiAuxTextLimited: boolean;
  },
  kind: "main" | "aux",
): boolean {
  return kind === "main"
    ? settings.novelaiMainTextLimited
    : settings.novelaiAuxTextLimited;
}
