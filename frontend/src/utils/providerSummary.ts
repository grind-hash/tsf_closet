/**
 * いまの構成(文章と絵をどのプロバイダーで作っているか)から決まる表示。
 * 画面の上端の帯(ProviderStatusBar)と設定画面で使う。
 * 判定はバックエンドの振り分け(providers.route_text_provider)と同じにする。
 */
import type { AuxTextProvider } from "../apis/settings";
import type { ImageProvider, TextProvider } from "../apis/system";
import type { SettingsState } from "../contexts/SettingsContext";
import type { TranslationKey } from "../i18n";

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

/** 構成に出てくるプロバイダー(文章・補助・絵のどれかを受け持つもの) */
export type ProviderName = TextProvider | Exclude<AuxTextProvider, "default">;

/** プロバイダーが受け持つ役割 */
export type ProviderRole = "text" | "aux" | "image";

export interface ProviderRoleGroup {
  provider: ProviderName;
  /** 受け持つ役割。文章・補助・絵の順 */
  roles: ProviderRole[];
}

/**
 * 構成を、プロバイダーごとの役割にまとめる。同じプロバイダーは 1 つにし、
 * 並びは文章・補助・絵のうち最初に出てくる順。
 * 例: 文章と絵が NovelAI で補助だけ NanoGPT なら「文章・絵 NovelAI」「補助 NanoGPT」。
 */
export function groupProviderRoles(
  summary: ProviderSummary,
): ProviderRoleGroup[] {
  const entries: [ProviderRole, ProviderName][] = [["text", summary.text]];
  if (summary.aux) entries.push(["aux", summary.aux]);
  entries.push(["image", summary.image]);

  const groups: ProviderRoleGroup[] = [];
  for (const [role, provider] of entries) {
    const group = groups.find((item) => item.provider === provider);
    if (group) group.roles.push(role);
    else groups.push({ provider, roles: [role] });
  }
  return groups;
}

/** 構成の表示に使うプロバイダーの名前 */
export const PROVIDER_NAME_KEYS = {
  novelai: "gameplay.providerStatus.names.novelai",
  nanogpt: "gameplay.providerStatus.names.nanogpt",
  openrouter: "gameplay.providerStatus.names.openrouter",
  selfhost: "gameplay.providerStatus.names.selfhost",
  lmstudio: "gameplay.providerStatus.names.lmstudio",
} as const satisfies Record<ProviderName, TranslationKey>;

/** 構成の表示に使う役割の名前 */
export const PROVIDER_ROLE_KEYS = {
  text: "gameplay.providerStatus.roles.text",
  aux: "gameplay.providerStatus.roles.aux",
  image: "gameplay.providerStatus.roles.image",
} as const satisfies Record<ProviderRole, TranslationKey>;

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
