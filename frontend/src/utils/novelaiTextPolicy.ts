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
