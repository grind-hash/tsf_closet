/**
 * Self-profile API functions
 * US6 - Self-mode personality profile management
 */

import type { UiLanguage } from "../constants/language";
import { API_BASE } from "../utils/api";
import { jsonInit, requestJson } from "../utils/http";

export interface SelfProfile {
  display_name: string;
  personality: string;
  reaction_style: string;
  pronoun: string;
  gender: string;
  interests: string[];
  tsf_attitude: string;
  raw_input: string;
}

/**
 * Generate a self-profile from free-form text via LLM
 */
export async function generateSelfProfile(
  inputText: string,
): Promise<SelfProfile> {
  return requestJson<SelfProfile>(
    `${API_BASE}/settings/self-profile/generate`,
    jsonInit("POST", { input_text: inputText }),
    { fallbackMessage: "Failed to generate profile" },
  );
}

/**
 * Save the user's self-profile
 */
export async function saveSelfProfile(
  profile: SelfProfile,
): Promise<SelfProfile> {
  return requestJson<SelfProfile>(
    `${API_BASE}/settings/self-profile`,
    jsonInit("PUT", profile),
    { fallbackMessage: "Failed to save profile" },
  );
}

/**
 * Retrieve the user's self-profile
 */
export async function getSelfProfile(): Promise<SelfProfile | null> {
  const data = await requestJson<SelfProfile | Record<string, never> | null>(
    `${API_BASE}/settings/self-profile`,
    undefined,
    { fallbackMessage: "Failed to fetch self-profile" },
  );
  // Empty object means no profile set
  if (!data || Object.keys(data).length === 0) {
    return null;
  }
  return data as SelfProfile;
}

// ----------------------------------------------------------------
// ユーザー設定 / アプリ設定（SettingsContext から使う）
// ----------------------------------------------------------------

/** GET /api/settings/user の応答（バックエンドの UserSettingsResponse） */
export interface UserSettingsResponse {
  nsfw_mode: boolean;
  difficulty: "easy" | "normal" | "hard";
  bloom_calc_method?: "legacy" | "new";
  feeling_mode?: string;
  gender_congruence_llm_enabled?: boolean;
  language?: UiLanguage;
  novelai_text_model?: string;
  novelai_image_model?: string;
  novelai_curated_image_model?: string;
  tts_enabled?: boolean;
  tts_use_gpu?: boolean;
  tts_engine_dir?: string | null;
  tts_engine_port?: number | null;
  tts_model_dir?: string | null;
  tts_speaker_id?: string | null;
  tts_style_id?: string | null;
  tts_output_format?: "wav";
  /** プロンプト生成時の履歴遡及件数 (5..20, default 10) */
  history_lookback_count?: number;
  /** NovelAI でも以前の動き(自動の生成・まとめての生成)を使うか(default false) */
  novelai_auto_generation?: boolean;
  /** 設定「NovelAI でも以前の動きを使う」を画面に出すか。配布するものでは false。読み取り専用 */
  novelai_auto_generation_available?: boolean;
  /** 補助の文章生成(計画・判定・タグ変換・要約など)の送り先。"default" は変えない */
  aux_text_provider?: AuxTextProvider;
  /** 補助の文章生成の送り先のうち、準備が済んでいて回せるプロバイダー。読み取り専用 */
  aux_text_provider_options?: string[];
  /** 設定ファイルで準備する送り先(openrouter / selfhost / nanogpt)の、いまの設定(読み取り専用) */
  aux_text_provider_details?: Record<string, AuxTextProviderDetails>;
  /** LM Studio を動かす場所。local は同じ PC、remote は LAN 内の別の PC */
  lmstudio_mode?: LmStudioMode;
  /** 「LAN 内の別の PC」のときのつなぎ先(http://ホスト:ポート) */
  lmstudio_base_url?: string;
  /** 準備で決めたモデル。空なら準備が済んでいない */
  lmstudio_model?: string;
  /** API トークンを保存しているか(中身は返らない)。読み取り専用 */
  lmstudio_api_key_set?: boolean;
  /** いまの構成で NovelAI へ文章生成を送ることがあるか。読み取り専用 */
  novelai_text_in_use?: boolean;
  /** いまの設定で止めるモード(1 回の操作で NovelAI の文章生成を何回も送るもの)。読み取り専用 */
  novelai_text_blocked_modes?: string[];
  /** 本文の生成が NovelAI へ向かい、1 回の操作で 1 回までに制限されるか。読み取り専用 */
  novelai_main_text_limited?: boolean;
  /** 補助の生成も NovelAI へ向かい、本文と合わせて 1 回までに制限されるか。読み取り専用 */
  novelai_aux_text_limited?: boolean;
  /** NanoGPT の文章モデルの ID。空なら既定 */
  nanogpt_text_model?: string;
  /** NanoGPT の画像モデルの ID。空なら既定 */
  nanogpt_image_model?: string;
  /** いまの構成で NanoGPT へ生成を送ることがあるか。読み取り専用 */
  nanogpt_in_use?: boolean;
  /** 画像を NanoGPT で生成する構成か(NanoGPT 版)。読み取り専用 */
  nanogpt_image_in_use?: boolean;
  /** 文章を NanoGPT で生成する構成か(絵だけ NovelAI で描く構成でも真)。読み取り専用 */
  nanogpt_text_in_use?: boolean;
  /** サーバーに NANOGPT_API_KEY があるか。読み取り専用 */
  nanogpt_configured?: boolean;
  /** いまの画像の構成で、いまの絵を元に描き変えられるか(衣装の画像を添えられるか)。読み取り専用 */
  image_edit_supported?: boolean;
  /** ENABLE_PROMPT_PREVIEW。読み取り専用(PUT では送らない) */
  enable_prompt_preview?: boolean;
  /** サーバーに TAVILY_API_KEY があるか(キャラチャットの Web 検索)。読み取り専用 */
  web_search_configured?: boolean;
  /** サーバーに WEATHER_LOCATION があるか(キャラチャットの天気)。読み取り専用 */
  weather_configured?: boolean;
}

export type AuxTextProvider =
  | "default"
  | "openrouter"
  | "lmstudio"
  | "selfhost"
  | "nanogpt";

export function isAuxTextProvider(value: unknown): value is AuxTextProvider {
  return (
    value === "default" ||
    value === "openrouter" ||
    value === "lmstudio" ||
    value === "selfhost" ||
    value === "nanogpt"
  );
}

/** 設定ファイルで準備する送り先の、いまの設定(表示用。API キーは含まない) */
export interface AuxTextProviderDetails {
  base_url?: string;
  models?: string[];
}

export type LmStudioMode = "local" | "remote";

/** PUT /api/settings/user に送る差分（未指定の項目は据え置き） */
export type UserSettingsUpdate = Partial<UserSettingsResponse> & {
  /** LM Studio の API トークン(送るだけ。空文字で消す) */
  lmstudio_api_key?: string;
};

export async function fetchUserSettings(): Promise<UserSettingsResponse> {
  return requestJson<UserSettingsResponse>(`${API_BASE}/settings/user`);
}

/** 保存し、保存後の設定を返す */
export async function updateUserSettings(
  update: UserSettingsUpdate,
): Promise<UserSettingsResponse> {
  return requestJson<UserSettingsResponse>(
    `${API_BASE}/settings/user`,
    jsonInit("PUT", update),
  );
}
