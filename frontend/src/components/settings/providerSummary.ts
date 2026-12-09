/**
 * 設定画面で、いまの構成(文章と絵をどのプロバイダーで作っているか)から決まる表示。
 * 判定はバックエンドの振り分け(providers.route_text_provider)と同じにする。
 */
import type { AuxTextProvider } from "../../apis/settings";
import type { ImageProvider, TextProvider } from "../../apis/system";
import type { SettingsState } from "../../contexts/SettingsContext";
import type { TranslationKey } from "../../i18n";

export interface ProviderSummary {
  text: TextProvider;
  /** 補助の文章生成を回している送り先。回していなければ null */
  aux: Exclude<AuxTextProvider, "default"> | null;
  image: ImageProvider;
}

type SummaryState = Pick<
  SettingsState,
  | "textProvider"
  | "imageProvider"
  | "userSettingsLoaded"
  | "novelaiTextInUse"
  | "nanogptTextInUse"
  | "auxTextProvider"
  | "auxTextProviderOptions"
>;

/**
 * いまの構成。サーバーの値を読み終えるまで(と、文章のプロバイダーが知らない値のとき)は null。
 *
 * 補助の送り先は、NovelAI へ向かう文章生成があり、既定以外を選んでいて、その準備が
 * 済んでいるときだけ回る。文章を NanoGPT で作る構成では、設定によらず補助も NanoGPT で
 * 行うので、補助としては出さない。
 */
export function resolveProviderSummary(
  state: SummaryState,
): ProviderSummary | null {
  if (state.textProvider === null || !state.userSettingsLoaded) return null;
  const chosen = state.auxTextProvider;
  const routed =
    state.novelaiTextInUse &&
    !state.nanogptTextInUse &&
    chosen !== "default" &&
    chosen !== state.textProvider &&
    state.auxTextProviderOptions.includes(chosen);
  return {
    text: state.textProvider,
    aux: routed ? chosen : null,
    image: state.imageProvider,
  };
}

/** 構成の表示に使うプロバイダーの名前 */
export const PROVIDER_NAME_KEYS = {
  novelai: "settings.providerSummary.names.novelai",
  nanogpt: "settings.providerSummary.names.nanogpt",
  openrouter: "settings.providerSummary.names.openrouter",
  selfhost: "settings.providerSummary.names.selfhost",
  lmstudio: "settings.providerSummary.names.lmstudio",
} as const satisfies Record<
  TextProvider | Exclude<AuxTextProvider, "default">,
  TranslationKey
>;

type NovelaiNoteState = Pick<
  SettingsState,
  "imageProvider" | "novelaiTextInUse" | "userSettingsLoaded"
>;

/**
 * 節「NovelAI の利用」の先頭に出す注記。
 * 絵だけ NovelAI で描く構成と、NovelAI を使わない構成では、文章の制限の説明を出さない。
 */
export function novelaiSectionNoteKey(state: NovelaiNoteState): TranslationKey {
  // 読み終えるまでは、これまでどおりの説明を出す
  if (!state.userSettingsLoaded || state.novelaiTextInUse) {
    return "settings.novelaiSectionNote";
  }
  return state.imageProvider === "novelai"
    ? "settings.novelaiSectionNoteImageOnly"
    : "settings.novelaiSectionNoteNotInUse";
}
