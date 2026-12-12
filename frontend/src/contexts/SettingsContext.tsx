/**
 * SettingsContext - アプリケーション設定の管理
 * 007-chat-interactive-ux
 */

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from "react";
import { fetchAnlasBalance } from "../apis/anlas";
import {
  HAKONIWA_PLAYER_NAME_MAX,
  type HakoniwaPlayerPresence,
} from "../apis/hakoniwa";
import { getMemoryText as fetchMemoryTextApi } from "../apis/memory";
import type {
  AuxTextProvider,
  SelfProfile,
  UserSettingsResponse,
  UserSettingsUpdate,
} from "../apis/settings";
import {
  getSelfProfile as fetchSelfProfileApi,
  fetchUserSettings,
  isAuxTextProvider,
  updateUserSettings,
} from "../apis/settings";
import {
  fetchHealth,
  type ImageProvider,
  parseImageProvider,
  parseTextProvider,
  shouldShowCost,
  type TextProvider,
} from "../apis/system";
import { DEFAULT_LANGUAGE, type UiLanguage } from "../constants/language";
import {
  DEFAULT_NSFW_IMAGE_MODEL,
  DEFAULT_SFW_IMAGE_MODEL,
  isV5ImageModel,
  type PreciseReferenceFormat,
  preciseReferenceFormat,
  resolveEffectiveNovelaiImageModel,
} from "../constants/novelaiImageModels";
import {
  type NanogptStatus,
  useNanogptStatus,
} from "../hooks/useNanogptStatus";
import {
  type NovelaiConsentStatus,
  useNovelaiConsent,
} from "../hooks/useNovelaiConsent";
import i18n from "../i18n";
import type {
  AnlasBalance,
  InpaintMaskState,
  InpaintSettings,
  InstructionType,
  PreciseReference,
} from "../types";
import { DEFAULT_INPAINT_MASK_STATE, DEFAULT_INPAINT_SETTINGS } from "../types";
import {
  clampHistoryLookbackCount,
  DEFAULT_HISTORY_LOOKBACK_TARGETS,
  HISTORY_LOOKBACK_DEFAULT,
  type HistoryLookbackTarget,
  type HistoryLookbackTargets,
  normalizeHistoryLookbackTargets,
} from "../utils/historyLookback";
import { readStorage, removeStorage, writeStorage } from "../utils/storage";

type FeelingMode = "legacy" | "gender_aware";

/** API / 旧値を feelingMode に正規化する */
function normalizeFeelingMode(raw: unknown): FeelingMode {
  if (raw === "gender_aware") {
    return "gender_aware";
  }
  // 誤って保存された new / experimental は gender_aware 扱い
  if (raw === "new" || raw === "experimental") {
    return "gender_aware";
  }
  return "legacy";
}

// 設定状態の型定義
/** 開幕で遊び方の説明を見せるか(最初の世界だけ / 毎回 / 見せない) */
export type HakoniwaOpeningGuide = "first" | "always" | "never";

/** AI箱庭の、世界をまたぐ設定(新しい世界の既定と開幕) */
export interface HakoniwaPreferences {
  /** 新しい世界であなたを呼ぶ名前(空なら名前で呼ばない) */
  playerName: string;
  /** 新しい世界の「住民とあなた」 */
  playerPresence: HakoniwaPlayerPresence;
  /** 新しい世界で世界の違和感を使うか */
  dissonanceEnabled: boolean;
  /** 新しい世界で Web 検索を使うか(ON にするとき利用条件への同意を確かめる) */
  webSearchEnabled: boolean;
  /** 世界を作った直後に開幕を流すか */
  openingEnabled: boolean;
  openingGuide: HakoniwaOpeningGuide;
  /** 遊び方の説明つきの開幕を見終えたか(「最初の世界だけ」の判定に使う) */
  openingGuideSeen: boolean;
  /** おまかせの住民がいる世界を作った直後に、その住民の立ち絵とドレス姿を順に生成するか */
  randomPortraits: boolean;
}

export const DEFAULT_HAKONIWA_PREFERENCES: HakoniwaPreferences = {
  playerName: "",
  playerPresence: "known",
  dissonanceEnabled: true,
  webSearchEnabled: false,
  openingEnabled: true,
  openingGuide: "first",
  openingGuideSeen: false,
  randomPortraits: true,
};

/** 保存値を読み込むときに、欠けた項目や壊れた値を既定に戻す */
export function normalizeHakoniwaPreferences(
  value: unknown,
): HakoniwaPreferences {
  const saved =
    value && typeof value === "object"
      ? (value as Partial<Record<keyof HakoniwaPreferences, unknown>>)
      : {};
  const base = DEFAULT_HAKONIWA_PREFERENCES;
  const bool = (item: unknown, fallback: boolean) =>
    typeof item === "boolean" ? item : fallback;
  return {
    playerName:
      typeof saved.playerName === "string"
        ? saved.playerName.slice(0, HAKONIWA_PLAYER_NAME_MAX)
        : base.playerName,
    playerPresence:
      saved.playerPresence === "known" || saved.playerPresence === "hidden"
        ? saved.playerPresence
        : base.playerPresence,
    dissonanceEnabled: bool(saved.dissonanceEnabled, base.dissonanceEnabled),
    webSearchEnabled: bool(saved.webSearchEnabled, base.webSearchEnabled),
    openingEnabled: bool(saved.openingEnabled, base.openingEnabled),
    openingGuide:
      saved.openingGuide === "first" ||
      saved.openingGuide === "always" ||
      saved.openingGuide === "never"
        ? saved.openingGuide
        : base.openingGuide,
    openingGuideSeen: bool(saved.openingGuideSeen, base.openingGuideSeen),
    randomPortraits: bool(saved.randomPortraits, base.randomPortraits),
  };
}

export interface SettingsState {
  // 難易度設定
  difficulty: "easy" | "normal" | "hard";
  // 開花度増分の計算方式 (legacy=従来, new=緩やか)
  bloomCalcMethod: "legacy" | "new";
  // 心境生成方式 (legacy=従来TSF抵抗, gender_aware=性別適合を考慮)
  feelingMode: "legacy" | "gender_aware";
  // 性別適合の高度判定 (LLM)。feelingMode=gender_aware 時のみ有効。デフォルト OFF
  genderCongruenceLlmEnabled: boolean;
  language: UiLanguage;

  // NSFWモード
  nsfwMode: boolean;

  // 画像プロバイダー
  imageProvider: ImageProvider;

  // 補助表示情報
  totalCost: number;
  showCost: boolean;
  anlasBalance: AnlasBalance | null;

  // デフォルトの指示タイプ
  defaultInstructionType: InstructionType;

  // インペイント設定
  inpaintSettings: InpaintSettings;
  inpaintEnabled: boolean; // 007: インペイントトグル
  inpaintMask: InpaintMaskState;

  // 通知設定
  showAchievementNotifications: boolean;
  showRealityAttributeNotification: boolean;
  // TSFシナリオをメニューに表示する(既定 ON。v0.9.0 で Experimental から昇格)
  adventureEnabled: boolean;
  experimentalPromptExpanderEnabled: boolean;
  /** キャラチャット(既定 ON。v0.11.0 で Experimental から昇格)。OFF で「話す」の入口を隠す */
  characterChatEnabled: boolean;
  /** サロン経営モード(実験機能)。ON でサイドメニューに出し /salon を開ける */
  experimentalSalonEnabled: boolean;
  /** AI箱庭モード(実験機能)。ON でサイドメニューに出し /hakoniwa を開ける */
  experimentalHakoniwaEnabled: boolean;
  /** AI箱庭: 新しい世界の既定と開幕(設定画面の「AI箱庭」) */
  hakoniwaPreferences: HakoniwaPreferences;
  // キャラチャット: セレナの Web 検索・天気。発言ごとに送り、サーバー側の設定が無ければ使われない
  characterChatWebSearchEnabled: boolean;
  characterChatWeatherEnabled: boolean;
  playMemoryEnabled: boolean;
  playMemorySystemEnabled: boolean;
  playMemoryUserEnabled: boolean;

  // お気に入り一覧からの削除時に確認ダイアログを表示する (spec 009)
  confirmFavoriteRemove: boolean;

  /** ギャラリーの「すべて」にサロン経営の接客のセッションを含める(既定 OFF。「サロン経営」の絞り込みでは常に見られる) */
  includeSalonSessionsInGallery: boolean;

  // 設定画面を検索・カテゴリ別の新しいレイアウトで表示する（既定 ON。OFF の従来の画面は非推奨）
  newSettingsScreenEnabled: boolean;

  // サウンド設定
  soundEnabled: boolean;
  soundVolume: number;

  // UI設定 (007)
  rightPanelOpen: boolean;

  // 精密参照画像 (013)
  preciseReferences: PreciseReference[];

  // Self-profile (US6)
  selfProfile: SelfProfile | null;

  // Seed value for image generation (null = random)
  seed: number | null;

  // US3: Enable surroundings image generation
  enableSurroundingsImage: boolean;
  // Include reactive bystanders in surroundings image
  surroundingsIncludePeople: boolean;

  // Adventureモード: 新規Run作成フォームの「背景と人物を同時に描く」初期値（Run単位で上書き可能）
  adventureEnableCompositeScene: boolean;

  // Font family setting
  fontFamily: string;

  // Clothing color consistency (experimental)
  clothingColorConsistency: boolean;

  // 衣装レイヤーの可視性を考慮する
  respectClothingLayers: boolean;

  // Chat-to-image linking: scroll chat on image navigation
  linkChatToImage: boolean;

  // Multiple people in image generation (experimental)
  enableMultiplePeople: boolean;

  // 【v0.5.0】複数人表示が有効でも、CharacterPanel の multi-character
  // プロンプト注入をバイパスして「いままでどおり」の振る舞いをさせるトグル。
  // true (既定) = SessionCharacters をプロンプトと enable_multiple_people
  // ボディフラグに反映、false = バイパス（単一キャラ JSON 出力）。
  multiCharacterPanelEnabled: boolean;

  // NovelAI text model selection (Opus only)
  novelaiTextModel: string;
  // NovelAI subscription tier (null = unknown)
  novelaiTier: number | null;
  // NovelAI image model selections (backend-persisted)
  novelaiImageModel: string; // NSFW ON 時に使用
  novelaiCuratedImageModel: string; // NSFW OFF 時に使用

  // Text-to-Speech (AivisSpeech)
  ttsEnabled: boolean;
  ttsUseGpu: boolean;
  ttsEngineDir: string;
  /** 音声合成エンジンの待ち受けポート。null なら backend 既定 (10101) を使う */
  ttsEnginePort: number | null;
  ttsModelDir: string;
  ttsSpeakerId: string | null;
  ttsStyleId: string | null;
  ttsOutputFormat: "wav";

  // spec 004 (US4): プロンプト生成時に参照する履歴遡及件数 (5..40, default 15)
  historyLookbackCount: number;
  historyLookbackTargets: HistoryLookbackTargets;

  // NovelAI でも以前の動き(自動の生成・まとめての生成)を使うか。既定は 1 回の操作で 1 枚。
  // バックエンドの users に保存し、localStorage には書かない
  novelaiAutoGeneration: boolean;
  // 設定「NovelAI でも以前の動きを使う」を画面に出すか。バックエンドのソースで決まり
  // (novelai_auto_generation_available)、配布するものでは false。localStorage には書かない
  novelaiAutoGenerationAvailable: boolean;
  // バックエンドのユーザー設定(novelaiAutoGeneration など)を読み終えたか。localStorage には書かない
  userSettingsLoaded: boolean;
  // いまの設定で止めるモード(1 回の操作で NovelAI の文章生成を何回も送るもの)。
  // バックエンドの判定(providers.novelai_text_blocked_modes)をそのまま持つ。localStorage には書かない
  novelaiTextBlockedModes: string[];
  // NovelAI の文章が 1 回の操作で 1 回までに制限されるか(本文／補助も含めて)。
  // バックエンドの判定(providers.novelai_main_text_limited / novelai_aux_text_limited)を
  // そのまま持つ。localStorage には書かない
  novelaiMainTextLimited: boolean;
  novelaiAuxTextLimited: boolean;
  // いまの構成で NovelAI で文章を生成しているか(バックエンドの novelai_text_in_use)。
  // localStorage には書かない
  novelaiTextInUse: boolean;
  // 文章を生成するプロバイダー(サーバーの FEELING_PROVIDER。/health から読む)。
  // 読み込み前と、知らない値のときは null。localStorage には書かない
  textProvider: TextProvider | null;
  // 設定「補助の文章生成」で選んでいる送り先(バックエンドの users に保存した値)と、
  // 準備が済んでいて回せる送り先(aux_text_provider_options)。localStorage には書かない
  auxTextProvider: AuxTextProvider;
  auxTextProviderOptions: string[];
  // いまの構成で NanoGPT へ生成を送ることがあるか(バックエンドの nanogpt_in_use)。
  // 利用状況の表示を出すかを決める。localStorage には書かない
  nanogptInUse: boolean;
  // 画像を NanoGPT で生成する構成か(NanoGPT 版。バックエンドの nanogpt_image_in_use)。
  // API キー利用の同意を確かめるかを決める。localStorage には書かない
  nanogptImageInUse: boolean;
  // 文章を NanoGPT で生成する構成か(バックエンドの nanogpt_text_in_use)。絵だけ NovelAI で
  // 描く構成でも真。API キー利用の同意と、右パネルの文章モデルの欄を出すかを決める。
  // localStorage には書かない
  nanogptTextInUse: boolean;
  // サーバーに NANOGPT_API_KEY があるか。localStorage には書かない
  nanogptConfigured: boolean;
  // NanoGPT で選んでいる文章モデル・画像モデルの ID(バックエンドの users に保存した値)。
  // 設定画面と通常プレイの右パネルで同じ値を見る。読み込み前は null。localStorage には書かない
  nanogptTextModel: string | null;
  nanogptImageModel: string | null;
  // いまの画像の構成で、いまの絵を元に描き変えられるか(衣装の画像を添えられるか)。
  // バックエンドの判定(providers.image_edit_supported)をそのまま持つ。localStorage には書かない
  imageEditSupported: boolean;

  // メモリ機能: ユーザーの好み・性的嗜好を保持するテキスト
  memoryText: string | null;
}

// アクション型
type SettingsAction =
  | { type: "SET_DIFFICULTY"; payload: "easy" | "normal" | "hard" }
  | { type: "SET_BLOOM_CALC_METHOD"; payload: "legacy" | "new" }
  | { type: "SET_FEELING_MODE"; payload: "legacy" | "gender_aware" }
  | { type: "SET_GENDER_CONGRUENCE_LLM_ENABLED"; payload: boolean }
  | { type: "SET_LANGUAGE"; payload: UiLanguage }
  | { type: "SET_NSFW_MODE"; payload: boolean }
  | { type: "TOGGLE_NSFW" }
  | { type: "SET_IMAGE_PROVIDER"; payload: ImageProvider }
  | { type: "SET_TOTAL_COST"; payload: number }
  | { type: "ADD_TOTAL_COST"; payload: number }
  | { type: "RESET_TOTAL_COST" }
  | { type: "SET_SHOW_COST"; payload: boolean }
  | { type: "SET_ANLAS_BALANCE"; payload: AnlasBalance | null }
  | { type: "SET_DEFAULT_INSTRUCTION_TYPE"; payload: InstructionType }
  | { type: "SET_INPAINT_SETTINGS"; payload: Partial<InpaintSettings> }
  | { type: "SET_INPAINT_MASK"; payload: InpaintMaskState }
  | { type: "CLEAR_INPAINT_MASK" }
  | { type: "TOGGLE_INPAINT" }
  | { type: "SET_SHOW_ACHIEVEMENT_NOTIFICATIONS"; payload: boolean }
  | { type: "SET_SHOW_REALITY_ATTRIBUTE_NOTIFICATION"; payload: boolean }
  | { type: "SET_ADVENTURE_ENABLED"; payload: boolean }
  | { type: "SET_EXPERIMENTAL_PROMPT_EXPANDER_ENABLED"; payload: boolean }
  | { type: "SET_CHARACTER_CHAT_ENABLED"; payload: boolean }
  | { type: "SET_EXPERIMENTAL_SALON_ENABLED"; payload: boolean }
  | { type: "SET_EXPERIMENTAL_HAKONIWA_ENABLED"; payload: boolean }
  | { type: "SET_HAKONIWA_PREFERENCES"; payload: Partial<HakoniwaPreferences> }
  | { type: "SET_CHARACTER_CHAT_WEB_SEARCH_ENABLED"; payload: boolean }
  | { type: "SET_CHARACTER_CHAT_WEATHER_ENABLED"; payload: boolean }
  | { type: "SET_PLAY_MEMORY_ENABLED"; payload: boolean }
  | { type: "SET_PLAY_MEMORY_SYSTEM_ENABLED"; payload: boolean }
  | { type: "SET_PLAY_MEMORY_USER_ENABLED"; payload: boolean }
  | { type: "SET_CONFIRM_FAVORITE_REMOVE"; payload: boolean }
  | { type: "SET_INCLUDE_SALON_SESSIONS_IN_GALLERY"; payload: boolean }
  | { type: "SET_NEW_SETTINGS_SCREEN_ENABLED"; payload: boolean }
  | { type: "SET_SOUND_ENABLED"; payload: boolean }
  | { type: "SET_SOUND_VOLUME"; payload: number }
  | { type: "TOGGLE_PANEL" }
  | { type: "SET_PANEL_OPEN"; payload: boolean }
  | { type: "LOAD_SETTINGS"; payload: Partial<SettingsState> }
  | { type: "RESET_SETTINGS" }
  | { type: "ADD_PRECISE_REFERENCE"; payload: PreciseReference }
  | {
      type: "UPDATE_PRECISE_REFERENCE";
      payload: { id: string } & Partial<PreciseReference>;
    }
  | { type: "REMOVE_PRECISE_REFERENCE"; payload: string }
  | { type: "CLEAR_PRECISE_REFERENCES" }
  | { type: "SET_SELF_PROFILE"; payload: SelfProfile | null }
  | { type: "SET_SEED"; payload: number | null }
  | { type: "SET_ENABLE_SURROUNDINGS_IMAGE"; payload: boolean }
  | { type: "SET_SURROUNDINGS_INCLUDE_PEOPLE"; payload: boolean }
  | { type: "SET_ADVENTURE_ENABLE_COMPOSITE_SCENE"; payload: boolean }
  | { type: "SET_FONT_FAMILY"; payload: string }
  | { type: "SET_CLOTHING_COLOR_CONSISTENCY"; payload: boolean }
  | { type: "SET_RESPECT_CLOTHING_LAYERS"; payload: boolean }
  | { type: "SET_LINK_CHAT_TO_IMAGE"; payload: boolean }
  | { type: "SET_ENABLE_MULTIPLE_PEOPLE"; payload: boolean }
  | { type: "SET_MULTI_CHARACTER_PANEL_ENABLED"; payload: boolean }
  | { type: "SET_NOVELAI_TEXT_MODEL"; payload: string }
  | { type: "SET_NOVELAI_TIER"; payload: number | null }
  | { type: "SET_NOVELAI_IMAGE_MODEL"; payload: string }
  | { type: "SET_NOVELAI_CURATED_IMAGE_MODEL"; payload: string }
  | { type: "SET_TTS_ENABLED"; payload: boolean }
  | { type: "SET_TTS_USE_GPU"; payload: boolean }
  | { type: "SET_TTS_ENGINE_DIR"; payload: string }
  | { type: "SET_TTS_ENGINE_PORT"; payload: number | null }
  | { type: "SET_TTS_MODEL_DIR"; payload: string }
  | { type: "SET_TTS_SPEAKER_ID"; payload: string | null }
  | { type: "SET_TTS_STYLE_ID"; payload: string | null }
  | { type: "SET_TTS_OUTPUT_FORMAT"; payload: "wav" }
  | { type: "SET_HISTORY_LOOKBACK_COUNT"; payload: number }
  | { type: "SET_NOVELAI_AUTO_GENERATION"; payload: boolean }
  | {
      type: "SET_NANOGPT_STATUS";
      payload: {
        inUse: boolean;
        imageInUse: boolean;
        textInUse: boolean;
        configured: boolean;
        imageEditSupported: boolean;
        textModel: string | null;
        imageModel: string | null;
      };
    }
  | {
      type: "SET_NOVELAI_TEXT_POLICY";
      payload: {
        blockedModes: string[];
        mainTextLimited: boolean;
        auxTextLimited: boolean;
        textInUse: boolean;
        auxTextProvider: AuxTextProvider;
        auxTextProviderOptions: string[];
      };
    }
  | { type: "SET_TEXT_PROVIDER"; payload: TextProvider | null }
  | { type: "SET_AUX_TEXT_PROVIDER"; payload: AuxTextProvider }
  | {
      type: "SET_HISTORY_LOOKBACK_TARGET";
      payload: { target: HistoryLookbackTarget; enabled: boolean };
    }
  | { type: "SET_MEMORY_TEXT"; payload: string | null };

// デフォルト状態
export const defaultState: SettingsState = {
  difficulty: "normal",
  bloomCalcMethod: "legacy",
  feelingMode: "legacy",
  genderCongruenceLlmEnabled: false,
  language: DEFAULT_LANGUAGE,
  nsfwMode: false,
  imageProvider: "selfhost",
  totalCost: 0,
  showCost: false,
  anlasBalance: null,
  defaultInstructionType: "dress_up",
  inpaintSettings: DEFAULT_INPAINT_SETTINGS,
  inpaintEnabled: false,
  inpaintMask: DEFAULT_INPAINT_MASK_STATE,
  showAchievementNotifications: true,
  showRealityAttributeNotification: true,
  adventureEnabled: true,
  experimentalPromptExpanderEnabled: false,
  characterChatEnabled: true,
  experimentalSalonEnabled: false,
  experimentalHakoniwaEnabled: false,
  hakoniwaPreferences: DEFAULT_HAKONIWA_PREFERENCES,
  characterChatWebSearchEnabled: false,
  characterChatWeatherEnabled: false,
  playMemoryEnabled: false,
  playMemorySystemEnabled: true,
  playMemoryUserEnabled: true,
  confirmFavoriteRemove: true,
  includeSalonSessionsInGallery: false,
  newSettingsScreenEnabled: true,
  soundEnabled: true,
  soundVolume: 0.5,
  rightPanelOpen: false,
  preciseReferences: [],
  selfProfile: null,
  seed: null,
  enableSurroundingsImage: false,
  surroundingsIncludePeople: false,
  adventureEnableCompositeScene: false,
  fontFamily: "system",
  clothingColorConsistency: false,
  respectClothingLayers: false,
  linkChatToImage: false,
  enableMultiplePeople: false,
  multiCharacterPanelEnabled: true,
  novelaiTextModel: "glm-4-6",
  novelaiTier: null,
  novelaiImageModel: DEFAULT_NSFW_IMAGE_MODEL,
  novelaiCuratedImageModel: DEFAULT_SFW_IMAGE_MODEL,
  ttsEnabled: false,
  ttsUseGpu: false,
  ttsEngineDir: "contrib/AivisSpeech",
  ttsEnginePort: null,
  ttsModelDir: "%APPDATA%\\AivisSpeech-Engine\\Models",
  ttsSpeakerId: null,
  ttsStyleId: null,
  ttsOutputFormat: "wav",
  historyLookbackCount: HISTORY_LOOKBACK_DEFAULT,
  historyLookbackTargets: { ...DEFAULT_HISTORY_LOOKBACK_TARGETS },
  novelaiAutoGeneration: false,
  novelaiAutoGenerationAvailable: false,
  userSettingsLoaded: false,
  novelaiTextBlockedModes: [],
  novelaiMainTextLimited: false,
  novelaiAuxTextLimited: false,
  novelaiTextInUse: false,
  textProvider: null,
  auxTextProvider: "default",
  auxTextProviderOptions: [],
  nanogptInUse: false,
  nanogptImageInUse: false,
  nanogptTextInUse: false,
  nanogptConfigured: false,
  nanogptTextModel: null,
  nanogptImageModel: null,
  imageEditSupported: true,
  memoryText: null,
};

// Reducer
function settingsReducer(
  state: SettingsState,
  action: SettingsAction,
): SettingsState {
  switch (action.type) {
    case "SET_DIFFICULTY":
      return { ...state, difficulty: action.payload };
    case "SET_BLOOM_CALC_METHOD":
      return { ...state, bloomCalcMethod: action.payload };
    case "SET_FEELING_MODE":
      return { ...state, feelingMode: action.payload };
    case "SET_GENDER_CONGRUENCE_LLM_ENABLED":
      return { ...state, genderCongruenceLlmEnabled: action.payload };
    case "SET_LANGUAGE":
      return { ...state, language: action.payload };
    case "SET_NSFW_MODE":
      return { ...state, nsfwMode: action.payload };
    case "TOGGLE_NSFW":
      return { ...state, nsfwMode: !state.nsfwMode };
    case "SET_IMAGE_PROVIDER":
      return { ...state, imageProvider: action.payload };
    case "SET_TOTAL_COST":
      return { ...state, totalCost: action.payload };
    case "ADD_TOTAL_COST":
      return { ...state, totalCost: state.totalCost + action.payload };
    case "RESET_TOTAL_COST":
      return { ...state, totalCost: 0 };
    case "SET_SHOW_COST":
      return { ...state, showCost: action.payload };
    case "SET_ANLAS_BALANCE":
      return { ...state, anlasBalance: action.payload };
    case "SET_DEFAULT_INSTRUCTION_TYPE":
      return { ...state, defaultInstructionType: action.payload };
    case "SET_INPAINT_SETTINGS":
      return {
        ...state,
        inpaintSettings: { ...state.inpaintSettings, ...action.payload },
      };
    case "SET_INPAINT_MASK":
      return {
        ...state,
        inpaintMask: action.payload,
      };
    case "CLEAR_INPAINT_MASK":
      return {
        ...state,
        inpaintMask: DEFAULT_INPAINT_MASK_STATE,
      };
    case "TOGGLE_INPAINT":
      if (state.inpaintEnabled) {
        return {
          ...state,
          inpaintEnabled: false,
          inpaintMask: DEFAULT_INPAINT_MASK_STATE,
          inpaintSettings: { ...state.inpaintSettings, enabled: false },
        };
      }
      return {
        ...state,
        inpaintEnabled: true,
        inpaintSettings: { ...state.inpaintSettings, enabled: true },
      };
    case "SET_SHOW_ACHIEVEMENT_NOTIFICATIONS":
      return { ...state, showAchievementNotifications: action.payload };
    case "SET_SHOW_REALITY_ATTRIBUTE_NOTIFICATION":
      return { ...state, showRealityAttributeNotification: action.payload };
    case "SET_ADVENTURE_ENABLED":
      return { ...state, adventureEnabled: action.payload };
    case "SET_EXPERIMENTAL_PROMPT_EXPANDER_ENABLED":
      return { ...state, experimentalPromptExpanderEnabled: action.payload };
    case "SET_CHARACTER_CHAT_ENABLED":
      return { ...state, characterChatEnabled: action.payload };
    case "SET_EXPERIMENTAL_SALON_ENABLED":
      return { ...state, experimentalSalonEnabled: action.payload };
    case "SET_EXPERIMENTAL_HAKONIWA_ENABLED":
      return { ...state, experimentalHakoniwaEnabled: action.payload };
    case "SET_HAKONIWA_PREFERENCES":
      return {
        ...state,
        hakoniwaPreferences: {
          ...state.hakoniwaPreferences,
          ...action.payload,
        },
      };
    case "SET_CHARACTER_CHAT_WEB_SEARCH_ENABLED":
      return { ...state, characterChatWebSearchEnabled: action.payload };
    case "SET_CHARACTER_CHAT_WEATHER_ENABLED":
      return { ...state, characterChatWeatherEnabled: action.payload };
    case "SET_PLAY_MEMORY_ENABLED":
      return { ...state, playMemoryEnabled: action.payload };
    case "SET_PLAY_MEMORY_SYSTEM_ENABLED":
      return { ...state, playMemorySystemEnabled: action.payload };
    case "SET_PLAY_MEMORY_USER_ENABLED":
      return { ...state, playMemoryUserEnabled: action.payload };
    case "SET_CONFIRM_FAVORITE_REMOVE":
      return { ...state, confirmFavoriteRemove: action.payload };
    case "SET_INCLUDE_SALON_SESSIONS_IN_GALLERY":
      return { ...state, includeSalonSessionsInGallery: action.payload };
    case "SET_NEW_SETTINGS_SCREEN_ENABLED":
      return { ...state, newSettingsScreenEnabled: action.payload };
    case "SET_SOUND_ENABLED":
      return { ...state, soundEnabled: action.payload };
    case "SET_SOUND_VOLUME":
      return { ...state, soundVolume: action.payload };
    case "TOGGLE_PANEL":
      return { ...state, rightPanelOpen: !state.rightPanelOpen };
    case "SET_PANEL_OPEN":
      return { ...state, rightPanelOpen: action.payload };
    case "LOAD_SETTINGS":
      return { ...state, ...action.payload };
    case "RESET_SETTINGS":
      // 初期化するのは、このブラウザに保存している設定。サーバーの構成と、サーバーの判定を
      // そのまま持つ読み取り専用の値は初期化では変わらないので引き継ぐ(既定値へ戻すと、
      // 読み込み直すまで構成の表示や項目の出し分けが食い違う)。補助の文章生成の送り先は
      // サーバーに保存した設定で、初期化では書き換えないので同じく引き継ぐ
      return {
        ...defaultState,
        imageProvider: state.imageProvider,
        textProvider: state.textProvider,
        auxTextProvider: state.auxTextProvider,
        auxTextProviderOptions: state.auxTextProviderOptions,
        showCost: state.showCost,
        anlasBalance: state.anlasBalance,
        novelaiTier: state.novelaiTier,
        novelaiAutoGenerationAvailable: state.novelaiAutoGenerationAvailable,
        userSettingsLoaded: state.userSettingsLoaded,
        novelaiTextBlockedModes: state.novelaiTextBlockedModes,
        novelaiMainTextLimited: state.novelaiMainTextLimited,
        novelaiAuxTextLimited: state.novelaiAuxTextLimited,
        novelaiTextInUse: state.novelaiTextInUse,
        nanogptInUse: state.nanogptInUse,
        nanogptImageInUse: state.nanogptImageInUse,
        nanogptTextInUse: state.nanogptTextInUse,
        nanogptConfigured: state.nanogptConfigured,
        imageEditSupported: state.imageEditSupported,
      };
    case "ADD_PRECISE_REFERENCE":
      return {
        ...state,
        preciseReferences: [...state.preciseReferences, action.payload],
      };
    case "UPDATE_PRECISE_REFERENCE":
      return {
        ...state,
        preciseReferences: state.preciseReferences.map((ref) =>
          ref.id === action.payload.id ? { ...ref, ...action.payload } : ref,
        ),
      };
    case "REMOVE_PRECISE_REFERENCE":
      return {
        ...state,
        preciseReferences: state.preciseReferences.filter(
          (ref) => ref.id !== action.payload,
        ),
      };
    case "CLEAR_PRECISE_REFERENCES":
      return { ...state, preciseReferences: [] };
    case "SET_SELF_PROFILE":
      return { ...state, selfProfile: action.payload };
    case "SET_SEED":
      return { ...state, seed: action.payload };
    case "SET_ENABLE_SURROUNDINGS_IMAGE":
      return { ...state, enableSurroundingsImage: action.payload };
    case "SET_SURROUNDINGS_INCLUDE_PEOPLE":
      return { ...state, surroundingsIncludePeople: action.payload };
    case "SET_ADVENTURE_ENABLE_COMPOSITE_SCENE":
      return { ...state, adventureEnableCompositeScene: action.payload };
    case "SET_FONT_FAMILY":
      return { ...state, fontFamily: action.payload };
    case "SET_CLOTHING_COLOR_CONSISTENCY":
      return { ...state, clothingColorConsistency: action.payload };
    case "SET_RESPECT_CLOTHING_LAYERS":
      return { ...state, respectClothingLayers: action.payload };
    case "SET_LINK_CHAT_TO_IMAGE":
      return { ...state, linkChatToImage: action.payload };
    case "SET_ENABLE_MULTIPLE_PEOPLE":
      return { ...state, enableMultiplePeople: action.payload };
    case "SET_MULTI_CHARACTER_PANEL_ENABLED":
      return { ...state, multiCharacterPanelEnabled: action.payload };
    case "SET_NOVELAI_TEXT_MODEL":
      return { ...state, novelaiTextModel: action.payload };
    case "SET_NOVELAI_TIER":
      return { ...state, novelaiTier: action.payload };
    case "SET_NOVELAI_IMAGE_MODEL":
      return { ...state, novelaiImageModel: action.payload };
    case "SET_NOVELAI_CURATED_IMAGE_MODEL":
      return { ...state, novelaiCuratedImageModel: action.payload };
    case "SET_TTS_ENABLED":
      return { ...state, ttsEnabled: action.payload };
    case "SET_TTS_USE_GPU":
      return { ...state, ttsUseGpu: action.payload };
    case "SET_TTS_ENGINE_DIR":
      return { ...state, ttsEngineDir: action.payload };
    case "SET_TTS_ENGINE_PORT":
      return { ...state, ttsEnginePort: action.payload };
    case "SET_TTS_MODEL_DIR":
      return { ...state, ttsModelDir: action.payload };
    case "SET_TTS_SPEAKER_ID":
      return { ...state, ttsSpeakerId: action.payload };
    case "SET_TTS_STYLE_ID":
      return { ...state, ttsStyleId: action.payload };
    case "SET_TTS_OUTPUT_FORMAT":
      return { ...state, ttsOutputFormat: action.payload };
    case "SET_NOVELAI_TEXT_POLICY":
      return {
        ...state,
        novelaiTextBlockedModes: action.payload.blockedModes,
        novelaiMainTextLimited: action.payload.mainTextLimited,
        novelaiAuxTextLimited: action.payload.auxTextLimited,
        novelaiTextInUse: action.payload.textInUse,
        auxTextProvider: action.payload.auxTextProvider,
        auxTextProviderOptions: action.payload.auxTextProviderOptions,
      };
    case "SET_TEXT_PROVIDER":
      return { ...state, textProvider: action.payload };
    case "SET_AUX_TEXT_PROVIDER":
      return { ...state, auxTextProvider: action.payload };
    case "SET_NANOGPT_STATUS":
      return {
        ...state,
        nanogptInUse: action.payload.inUse,
        nanogptImageInUse: action.payload.imageInUse,
        nanogptTextInUse: action.payload.textInUse,
        nanogptConfigured: action.payload.configured,
        imageEditSupported: action.payload.imageEditSupported,
        nanogptTextModel: action.payload.textModel,
        nanogptImageModel: action.payload.imageModel,
      };
    case "SET_NOVELAI_AUTO_GENERATION":
      return { ...state, novelaiAutoGeneration: action.payload };
    case "SET_HISTORY_LOOKBACK_COUNT":
      return {
        ...state,
        historyLookbackCount: clampHistoryLookbackCount(action.payload),
      };
    case "SET_HISTORY_LOOKBACK_TARGET":
      return {
        ...state,
        historyLookbackTargets: {
          ...state.historyLookbackTargets,
          [action.payload.target]: action.payload.enabled,
        },
      };
    case "SET_MEMORY_TEXT":
      return { ...state, memoryText: action.payload };
    default:
      return state;
  }
}

// Context型定義
interface SettingsContextType {
  state: SettingsState;
  setDifficulty: (difficulty: "easy" | "normal" | "hard") => void;
  setBloomCalcMethod: (method: "legacy" | "new") => void;
  setFeelingMode: (mode: "legacy" | "gender_aware") => void;
  setGenderCongruenceLlmEnabled: (enabled: boolean) => void;
  setLanguage: (language: UiLanguage) => void;
  setNsfwMode: (enabled: boolean) => void;
  toggleNsfw: () => void;
  setImageProvider: (provider: ImageProvider) => void;
  setTotalCost: (value: number) => void;
  addTotalCost: (value: number) => void;
  resetTotalCost: () => void;
  setShowCost: (show: boolean) => void;
  setAnlasBalance: (balance: AnlasBalance | null) => void;
  setDefaultInstructionType: (type: InstructionType) => void;
  setInpaintSettings: (settings: Partial<InpaintSettings>) => void;
  setInpaintMask: (
    maskDataUrl: string | null,
    selectedMaskId: string | null,
  ) => void;
  clearInpaintMask: () => void;
  toggleInpaint: () => void;
  setShowAchievementNotifications: (show: boolean) => void;
  setShowRealityAttributeNotification: (show: boolean) => void;
  setAdventureEnabled: (enabled: boolean) => void;
  setExperimentalPromptExpanderEnabled: (enabled: boolean) => void;
  setCharacterChatEnabled: (enabled: boolean) => void;
  setExperimentalSalonEnabled: (enabled: boolean) => void;
  setExperimentalHakoniwaEnabled: (enabled: boolean) => void;
  /** AI箱庭の新しい世界の既定と開幕。渡した項目だけ変える */
  setHakoniwaPreferences: (changes: Partial<HakoniwaPreferences>) => void;
  setCharacterChatWebSearchEnabled: (enabled: boolean) => void;
  setCharacterChatWeatherEnabled: (enabled: boolean) => void;
  setPlayMemoryEnabled: (enabled: boolean) => void;
  setPlayMemorySystemEnabled: (enabled: boolean) => void;
  setPlayMemoryUserEnabled: (enabled: boolean) => void;
  setConfirmFavoriteRemove: (enabled: boolean) => void;
  setIncludeSalonSessionsInGallery: (enabled: boolean) => void;
  setNewSettingsScreenEnabled: (enabled: boolean) => void;
  setSoundEnabled: (enabled: boolean) => void;
  setSoundVolume: (volume: number) => void;
  togglePanel: () => void;
  setPanelOpen: (open: boolean) => void;
  resetSettings: () => void;
  addPreciseReference: (ref: PreciseReference) => void;
  updatePreciseReference: (
    id: string,
    updates: Partial<PreciseReference>,
  ) => void;
  removePreciseReference: (id: string) => void;
  clearPreciseReferences: () => void;
  // US6: Self-profile
  selfProfile: SelfProfile | null;
  setSelfProfile: (profile: SelfProfile | null) => void;
  loadSelfProfile: () => Promise<void>;
  setSeed: (seed: number | null) => void;
  setEnableSurroundingsImage: (enabled: boolean) => void;
  setSurroundingsIncludePeople: (enabled: boolean) => void;
  setAdventureEnableCompositeScene: (enabled: boolean) => void;
  setFontFamily: (fontFamily: string) => void;
  setClothingColorConsistency: (enabled: boolean) => void;
  setLinkChatToImage: (enabled: boolean) => void;
  setRespectClothingLayers: (enabled: boolean) => void;
  setEnableMultiplePeople: (enabled: boolean) => void;
  setMultiCharacterPanelEnabled: (enabled: boolean) => void;
  setNovelaiTextModel: (model: string) => void;
  setNovelaiTier: (tier: number | null) => void;
  setNovelaiImageModel: (model: string) => void;
  setNovelaiCuratedImageModel: (model: string) => void;
  /** 現在のNSFW設定で実際に使われるNovelAI画像モデル */
  effectiveNovelaiImageModel: string;
  /** NovelAIプロバイダーかつ実効モデルがV5系のとき true */
  isNovelaiV5Active: boolean;
  /**
   * 実効モデルでの精密参照の送信形式。NovelAI 以外のプロバイダーと、
   * 精密参照に非対応のモデル（V5 節約モード）では null
   */
  novelaiPreciseReferenceFormat: PreciseReferenceFormat | null;
  setTtsEnabled: (enabled: boolean) => void;
  setTtsUseGpu: (enabled: boolean) => void;
  setTtsEngineDir: (engineDir: string) => void;
  setTtsEnginePort: (port: number) => void;
  setTtsModelDir: (modelDir: string) => void;
  setTtsSpeakerId: (speakerId: string | null) => void;
  setTtsStyleId: (styleId: string | null) => void;
  setTtsOutputFormat: (format: "wav") => void;
  setHistoryLookbackCount: (count: number) => void;
  setNovelaiAutoGeneration: (enabled: boolean) => void;
  /** 止めるモードの判定を取り直す(以前の動き・補助の送り先を変えたあと) */
  refreshNovelaiTextPolicy: () => Promise<void>;
  /**
   * 補助の文章生成の送り先を保存する。保存できたら true。
   * 保存できなければ画面の選択を元へ戻して false を返す
   */
  setAuxTextProvider: (next: AuxTextProvider) => Promise<boolean>;
  /** 保存後の設定から、NanoGPT を使っているか・描き変えられるか・選んでいるモデルを映す */
  syncNanogptStatus: (data: UserSettingsResponse) => void;
  /** NanoGPT の利用状況・料金と、まとめて生成する前の確認 */
  nanogpt: NanogptStatus;
  /** NovelAI の API キー利用の同意 */
  novelaiConsent: NovelaiConsentStatus;
  /**
   * 文章と絵のプロバイダー(/health)とユーザー設定を読み込み終えたか(失敗も含む)。
   * API キー利用の同意は、どのキーをどの範囲で使うかが分かってから出す
   */
  configLoaded: boolean;
  setHistoryLookbackTarget: (
    target: HistoryLookbackTarget,
    enabled: boolean,
  ) => void;
  // メモリ機能
  memoryText: string | null;
  setMemoryText: (memoryText: string | null) => void;
  loadMemoryText: () => Promise<void>;
}

// Context作成
const SettingsContext = createContext<SettingsContextType | null>(null);

/** バックエンドのユーザー設定から、NanoGPT まわりの読み取り専用の値を取り出す */
function nanogptStatusFrom(
  data: UserSettingsResponse,
): Pick<
  SettingsState,
  | "nanogptInUse"
  | "nanogptImageInUse"
  | "nanogptTextInUse"
  | "nanogptConfigured"
  | "imageEditSupported"
  | "nanogptTextModel"
  | "nanogptImageModel"
> {
  return {
    nanogptInUse: data.nanogpt_in_use ?? false,
    nanogptImageInUse: data.nanogpt_image_in_use ?? false,
    nanogptTextInUse: data.nanogpt_text_in_use ?? false,
    nanogptConfigured: data.nanogpt_configured ?? false,
    // 返さない旧サーバーでは、これまでどおり描き変えられるものとして扱う
    imageEditSupported: data.image_edit_supported ?? true,
    nanogptTextModel: data.nanogpt_text_model ?? null,
    nanogptImageModel: data.nanogpt_image_model ?? null,
  };
}

/** バックエンドのユーザー設定から、補助の文章生成の送り先と、回せる送り先を取り出す */
function auxTextStatusFrom(
  data: UserSettingsResponse,
): Pick<SettingsState, "auxTextProvider" | "auxTextProviderOptions"> {
  return {
    auxTextProvider: isAuxTextProvider(data.aux_text_provider)
      ? data.aux_text_provider
      : "default",
    auxTextProviderOptions: data.aux_text_provider_options ?? [],
  };
}

// localStorage キー
const STORAGE_KEY = "app_settings";
// 累計コストは設定 JSON とは別キーで保持する（旧バージョンとの互換）
const LEGACY_TOTAL_COST_KEY = "api_total_cost";

// Lazy initializer: load settings from localStorage synchronously
// to avoid race condition where the save effect overwrites before dispatch is processed
function loadInitialState(initial: SettingsState): SettingsState {
  try {
    // v0.8.0 で削除した「保持する要素」プリセットの残骸を破棄する
    removeStorage("local", "preserve_presets");
    const saved = readStorage("local", STORAGE_KEY);
    const legacyTotalCost = readStorage("local", LEGACY_TOTAL_COST_KEY);
    if (saved) {
      const parsed = JSON.parse(saved);
      // imageProviderはバックエンドから取得するため除外
      const { imageProvider: _ignored, ...rest } = parsed;
      // novelaiTextModelとnovelaiTierはバックエンド/API経由のため除外
      // v0.8.0 で削除した「保持する要素」設定は読み込まない
      const {
        novelaiTextModel: _nai,
        novelaiTier: _tier,
        novelaiImageModel: _naiImg,
        novelaiCuratedImageModel: _naiCuratedImg,
        changeSettings: _legacyChangeSettings,
        // v0.9.0 で廃止: エンディングは常時表示、TSFシナリオは adventureEnabled(既定 ON)へ
        experimentalEndingEnabled: _legacyEnding,
        experimentalAdventureEnabled: _legacyAdventure,
        // v0.11.0 で廃止: キャラチャットは characterChatEnabled(既定 ON)へ
        experimentalCharacterChatEnabled: _legacyCharacterChat,
        ...filtered
      } = rest;
      return {
        ...initial,
        ...filtered,
        historyLookbackTargets: normalizeHistoryLookbackTargets(
          filtered.historyLookbackTargets,
        ),
        hakoniwaPreferences: normalizeHakoniwaPreferences(
          filtered.hakoniwaPreferences,
        ),
        totalCost:
          typeof rest.totalCost === "number"
            ? rest.totalCost
            : legacyTotalCost
              ? parseFloat(legacyTotalCost)
              : initial.totalCost,
      };
    }

    if (legacyTotalCost) {
      return {
        ...initial,
        totalCost: parseFloat(legacyTotalCost),
      };
    }
  } catch (error) {
    console.error("Failed to load settings from localStorage:", error);
  }
  return initial;
}

// Provider コンポーネント
export function SettingsProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(
    settingsReducer,
    defaultState,
    loadInitialState,
  );
  const isInitializedRef = useRef(true);
  const nanogpt = useNanogptStatus(
    state.nanogptInUse,
    state.imageProvider,
    // API キー利用の同意が要る範囲。文章だけを NanoGPT で生成する構成(絵は NovelAI)と、
    // 補助の文章生成の送り先にだけ NanoGPT を選んでいて実際に回る構成も含める
    state.nanogptImageInUse
      ? "all"
      : state.nanogptTextInUse
        ? "textOnly"
        : state.nanogptInUse && state.auxTextProvider === "nanogpt"
          ? "auxOnly"
          : null,
  );

  const novelaiConsent = useNovelaiConsent();
  const [providersLoaded, setProvidersLoaded] = useState(false);
  const [userSettingsSettled, setUserSettingsSettled] = useState(false);
  const configLoaded = providersLoaded && userSettingsSettled;

  // 初回ロード時にバックエンドから画像と文章のプロバイダーを取得
  useEffect(() => {
    const fetchImageProvider = async () => {
      try {
        const data = await fetchHealth();
        const provider = parseImageProvider(data.image_provider);
        if (provider) {
          dispatch({ type: "SET_IMAGE_PROVIDER", payload: provider });
        }
        dispatch({
          type: "SET_TEXT_PROVIDER",
          payload: parseTextProvider(data.feeling_provider),
        });

        const hasCostProvider = shouldShowCost(data);
        dispatch({ type: "SET_SHOW_COST", payload: hasCostProvider });

        if (provider !== "novelai") {
          dispatch({ type: "SET_ANLAS_BALANCE", payload: null });
        }
      } catch (error) {
        console.warn("Failed to fetch image provider from /health:", error);
      } finally {
        setProvidersLoaded(true);
      }
    };
    fetchImageProvider();
  }, []);

  useEffect(() => {
    if (state.imageProvider !== "novelai" && state.anlasBalance !== null) {
      dispatch({ type: "SET_ANLAS_BALANCE", payload: null });
    }
  }, [state.imageProvider, state.anlasBalance]);

  // NovelAI利用時はAnlas残高/利用上限を初期取得する
  // （設定画面・設定パネル・HUDの利用上限バー表示に共通で使う）
  useEffect(() => {
    if (state.imageProvider !== "novelai" || state.anlasBalance !== null) {
      return;
    }
    let cancelled = false;
    fetchAnlasBalance().then((balance) => {
      if (!cancelled && balance) {
        dispatch({ type: "SET_ANLAS_BALANCE", payload: balance });
      }
    });
    return () => {
      cancelled = true;
    };
  }, [state.imageProvider, state.anlasBalance]);

  // 初回ロード時にバックエンドからユーザー設定を取得
  useEffect(() => {
    const loadUserSettings = async () => {
      try {
        const data = await fetchUserSettings();
        dispatch({
          type: "LOAD_SETTINGS",
          payload: {
            nsfwMode: data.nsfw_mode,
            difficulty: data.difficulty,
            bloomCalcMethod: data.bloom_calc_method ?? "legacy",
            feelingMode: normalizeFeelingMode(data.feeling_mode),
            genderCongruenceLlmEnabled:
              data.gender_congruence_llm_enabled ?? false,
            language: data.language ?? DEFAULT_LANGUAGE,
            novelaiTextModel: data.novelai_text_model ?? "glm-4-6",
            novelaiImageModel:
              data.novelai_image_model ?? DEFAULT_NSFW_IMAGE_MODEL,
            novelaiCuratedImageModel:
              data.novelai_curated_image_model ?? DEFAULT_SFW_IMAGE_MODEL,
            ttsEnabled: data.tts_enabled ?? false,
            ttsUseGpu: data.tts_use_gpu ?? false,
            ttsEngineDir: data.tts_engine_dir ?? "contrib/AivisSpeech",
            ttsEnginePort: data.tts_engine_port ?? null,
            ttsModelDir:
              data.tts_model_dir ?? "%APPDATA%\\AivisSpeech-Engine\\Models",
            ttsSpeakerId: data.tts_speaker_id ?? null,
            ttsStyleId: data.tts_style_id ?? null,
            ttsOutputFormat: data.tts_output_format ?? "wav",
            historyLookbackCount:
              data.history_lookback_count ?? HISTORY_LOOKBACK_DEFAULT,
            novelaiAutoGeneration: data.novelai_auto_generation ?? false,
            novelaiAutoGenerationAvailable:
              data.novelai_auto_generation_available ?? false,
            userSettingsLoaded: true,
            novelaiTextBlockedModes: data.novelai_text_blocked_modes ?? [],
            novelaiMainTextLimited: data.novelai_main_text_limited ?? false,
            novelaiAuxTextLimited: data.novelai_aux_text_limited ?? false,
            novelaiTextInUse: data.novelai_text_in_use ?? false,
            ...auxTextStatusFrom(data),
            ...nanogptStatusFrom(data),
          },
        });
      } catch (error) {
        console.warn("Failed to fetch user settings from backend:", error);
      } finally {
        setUserSettingsSettled(true);
      }
    };
    loadUserSettings();
  }, []);

  // Load self-profile from backend on init (US6)
  useEffect(() => {
    const loadProfile = async () => {
      try {
        const profile = await fetchSelfProfileApi();
        if (profile) {
          dispatch({ type: "SET_SELF_PROFILE", payload: profile });
        }
      } catch (error) {
        console.warn("Failed to fetch self-profile:", error);
      }
    };
    loadProfile();
  }, []);

  // メモリテキストをバックエンドから初期読み込み
  useEffect(() => {
    const loadMemory = async () => {
      try {
        const memoryText = await fetchMemoryTextApi();
        dispatch({ type: "SET_MEMORY_TEXT", payload: memoryText });
      } catch (error) {
        console.warn("Failed to fetch memory text:", error);
      }
    };
    loadMemory();
  }, []);

  // 状態変更時にlocalStorageに保存（imageProviderは除外）
  // 初期化完了後のみ保存（初期状態での上書きを防ぐ）
  useEffect(() => {
    if (!isInitializedRef.current) return;
    try {
      const {
        imageProvider: _ignored,
        preciseReferences: _ignored2,
        selfProfile: _ignored3,
        seed: _ignored4,
        anlasBalance: _ignored5,
        novelaiTextModel: _ignored6,
        novelaiTier: _ignored7,
        novelaiImageModel: _ignored9,
        novelaiCuratedImageModel: _ignored10,
        memoryText: _ignored8,
        novelaiAutoGeneration: _ignored11,
        userSettingsLoaded: _ignored12,
        novelaiTextBlockedModes: _ignored13,
        novelaiMainTextLimited: _ignored14,
        novelaiAuxTextLimited: _ignored15,
        novelaiTextInUse: _ignored16,
        novelaiAutoGenerationAvailable: _ignored17,
        nanogptInUse: _ignored18,
        nanogptConfigured: _ignored19,
        imageEditSupported: _ignored20,
        nanogptImageInUse: _ignored21,
        nanogptTextModel: _ignored22,
        nanogptImageModel: _ignored23,
        nanogptTextInUse: _ignored24,
        textProvider: _ignored25,
        auxTextProvider: _ignored26,
        auxTextProviderOptions: _ignored27,
        ...rest
      } = state;
      writeStorage("local", STORAGE_KEY, JSON.stringify(rest));
      writeStorage("local", LEGACY_TOTAL_COST_KEY, String(state.totalCost));
    } catch (error) {
      console.error("Failed to save settings to localStorage:", error);
    }
  }, [state]);

  useEffect(() => {
    if (i18n.language !== state.language) {
      void i18n.changeLanguage(state.language);
    }
  }, [state.language]);

  // Apply font family to document root (fonts are bundled via @fontsource)
  useEffect(() => {
    const fontMap: Record<string, string> = {
      "browser-default": "initial",
      system:
        '"Segoe UI", "Noto Sans", system-ui, -apple-system, "Hiragino Sans", sans-serif',
      "biz-udgothic": '"BIZ UDGothic", "Segoe UI", system-ui, sans-serif',
      "noto-sans-jp": '"Noto Sans JP", "Segoe UI", system-ui, sans-serif',
      "biz-udmincho": '"BIZ UDMincho", "Segoe UI", system-ui, serif',
      inter: '"Inter", "Segoe UI", system-ui, sans-serif',
      "roboto-mono": '"Roboto Mono", "Courier New", monospace',
    };

    const fontValue = fontMap[state.fontFamily] ?? fontMap.system;
    document.documentElement.style.setProperty("--app-font-family", fontValue);
  }, [state.fontFamily]);

  // アクション関数

  // 最新の状態。保存に失敗したときに戻す値と、戻してよいかの判定に使う
  const stateRef = useRef(state);
  stateRef.current = state;

  // 項目ごとの、保存を待っている件数と、待ち始める前の値(戻し先)
  const pendingSavesRef = useRef(
    new Map<string, { count: number; fallback: unknown }>(),
  );

  /**
   * 画面の値を先に変えてから、バックエンドへ保存する。
   * 保存に失敗したら、画面の値を保存前の値へ戻す(画面とバックエンドを食い違わせない)。
   * 保存を待つあいだに別の値へ変えていたら、その新しい変更は残す。
   * 同じ項目を続けて変えて保存がどれも失敗したときは、続けて変える前の値まで戻す。
   */
  const saveSetting = useCallback(
    async <T,>(
      name: string,
      update: UserSettingsUpdate,
      select: (current: SettingsState) => T,
      next: T,
      apply: (value: T) => void,
    ): Promise<void> => {
      const pending = pendingSavesRef.current;
      const entry = pending.get(name) ?? {
        count: 0,
        fallback: select(stateRef.current),
      };
      entry.count += 1;
      pending.set(name, entry);
      apply(next);
      try {
        await updateUserSettings(update);
        // 保存できた値を、以後の戻し先にする
        entry.fallback = next;
      } catch (error) {
        if (Object.is(select(stateRef.current), next)) {
          apply(entry.fallback as T);
        }
        console.error(`Failed to save ${name} to backend:`, error);
      } finally {
        entry.count -= 1;
        if (entry.count === 0) {
          pending.delete(name);
        }
      }
    },
    [],
  );
  const setDifficulty = useCallback(
    (difficulty: "easy" | "normal" | "hard") =>
      saveSetting(
        "difficulty",
        { difficulty },
        (current) => current.difficulty,
        difficulty,
        (value) => dispatch({ type: "SET_DIFFICULTY", payload: value }),
      ),
    [saveSetting],
  );

  const setBloomCalcMethod = useCallback(
    (method: "legacy" | "new") =>
      saveSetting(
        "bloom_calc_method",
        { bloom_calc_method: method },
        (current) => current.bloomCalcMethod,
        method,
        (value) => dispatch({ type: "SET_BLOOM_CALC_METHOD", payload: value }),
      ),
    [saveSetting],
  );

  const setFeelingMode = useCallback(
    (mode: "legacy" | "gender_aware") =>
      saveSetting(
        "feeling_mode",
        { feeling_mode: mode },
        (current) => current.feelingMode,
        mode,
        (value) => dispatch({ type: "SET_FEELING_MODE", payload: value }),
      ),
    [saveSetting],
  );

  const setGenderCongruenceLlmEnabled = useCallback(
    (enabled: boolean) =>
      saveSetting(
        "gender_congruence_llm_enabled",
        { gender_congruence_llm_enabled: enabled },
        (current) => current.genderCongruenceLlmEnabled,
        enabled,
        (value) =>
          dispatch({
            type: "SET_GENDER_CONGRUENCE_LLM_ENABLED",
            payload: value,
          }),
      ),
    [saveSetting],
  );

  const setNsfwMode = useCallback(
    (enabled: boolean) =>
      saveSetting(
        "nsfw_mode",
        { nsfw_mode: enabled },
        (current) => current.nsfwMode,
        enabled,
        (value) => dispatch({ type: "SET_NSFW_MODE", payload: value }),
      ),
    [saveSetting],
  );

  const setLanguage = useCallback(
    (language: UiLanguage) =>
      // 戻すときは表示の言語も保存前の言語へ戻す
      saveSetting(
        "language",
        { language },
        (current) => current.language,
        language,
        (value) => {
          dispatch({ type: "SET_LANGUAGE", payload: value });
          void i18n.changeLanguage(value);
        },
      ),
    [saveSetting],
  );

  const toggleNsfw = useCallback(
    () => setNsfwMode(!stateRef.current.nsfwMode),
    [setNsfwMode],
  );

  const setImageProvider = useCallback((provider: ImageProvider) => {
    dispatch({ type: "SET_IMAGE_PROVIDER", payload: provider });
  }, []);

  const setTotalCost = useCallback((value: number) => {
    dispatch({ type: "SET_TOTAL_COST", payload: value });
  }, []);

  const addTotalCost = useCallback((value: number) => {
    dispatch({ type: "ADD_TOTAL_COST", payload: value });
  }, []);

  const resetTotalCost = useCallback(() => {
    dispatch({ type: "RESET_TOTAL_COST" });
  }, []);

  const setShowCost = useCallback((show: boolean) => {
    dispatch({ type: "SET_SHOW_COST", payload: show });
  }, []);

  const setAnlasBalance = useCallback((balance: AnlasBalance | null) => {
    dispatch({ type: "SET_ANLAS_BALANCE", payload: balance });
  }, []);

  const setDefaultInstructionType = useCallback((type: InstructionType) => {
    dispatch({ type: "SET_DEFAULT_INSTRUCTION_TYPE", payload: type });
  }, []);

  const setInpaintSettings = useCallback(
    (settings: Partial<InpaintSettings>) => {
      dispatch({ type: "SET_INPAINT_SETTINGS", payload: settings });
    },
    [],
  );

  const toggleInpaint = useCallback(() => {
    dispatch({ type: "TOGGLE_INPAINT" });
  }, []);

  const setInpaintMask = useCallback(
    (maskDataUrl: string | null, selectedMaskId: string | null) => {
      dispatch({
        type: "SET_INPAINT_MASK",
        payload: {
          maskDataUrl,
          selectedMaskId,
        },
      });
    },
    [],
  );

  const clearInpaintMask = useCallback(() => {
    dispatch({ type: "CLEAR_INPAINT_MASK" });
  }, []);

  const setShowAchievementNotifications = useCallback((show: boolean) => {
    dispatch({ type: "SET_SHOW_ACHIEVEMENT_NOTIFICATIONS", payload: show });
  }, []);

  const setShowRealityAttributeNotification = useCallback((show: boolean) => {
    dispatch({
      type: "SET_SHOW_REALITY_ATTRIBUTE_NOTIFICATION",
      payload: show,
    });
  }, []);

  const setAdventureEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_ADVENTURE_ENABLED", payload: enabled });
  }, []);
  const setExperimentalPromptExpanderEnabled = useCallback(
    (enabled: boolean) => {
      dispatch({
        type: "SET_EXPERIMENTAL_PROMPT_EXPANDER_ENABLED",
        payload: enabled,
      });
    },
    [],
  );
  const setCharacterChatEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_CHARACTER_CHAT_ENABLED", payload: enabled });
  }, []);
  const setExperimentalSalonEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_EXPERIMENTAL_SALON_ENABLED", payload: enabled });
  }, []);
  const setExperimentalHakoniwaEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_EXPERIMENTAL_HAKONIWA_ENABLED", payload: enabled });
  }, []);
  const setHakoniwaPreferences = useCallback(
    (changes: Partial<HakoniwaPreferences>) => {
      dispatch({ type: "SET_HAKONIWA_PREFERENCES", payload: changes });
    },
    [],
  );
  const setCharacterChatWebSearchEnabled = useCallback((enabled: boolean) => {
    dispatch({
      type: "SET_CHARACTER_CHAT_WEB_SEARCH_ENABLED",
      payload: enabled,
    });
  }, []);
  const setCharacterChatWeatherEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_CHARACTER_CHAT_WEATHER_ENABLED", payload: enabled });
  }, []);
  const setPlayMemoryEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_PLAY_MEMORY_ENABLED", payload: enabled });
  }, []);
  const setPlayMemorySystemEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_PLAY_MEMORY_SYSTEM_ENABLED", payload: enabled });
  }, []);
  const setPlayMemoryUserEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_PLAY_MEMORY_USER_ENABLED", payload: enabled });
  }, []);
  const setConfirmFavoriteRemove = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_CONFIRM_FAVORITE_REMOVE", payload: enabled });
  }, []);
  const setIncludeSalonSessionsInGallery = useCallback((enabled: boolean) => {
    dispatch({
      type: "SET_INCLUDE_SALON_SESSIONS_IN_GALLERY",
      payload: enabled,
    });
  }, []);
  const setNewSettingsScreenEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_NEW_SETTINGS_SCREEN_ENABLED", payload: enabled });
  }, []);

  const setSoundEnabled = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_SOUND_ENABLED", payload: enabled });
  }, []);

  const setSoundVolume = useCallback((volume: number) => {
    dispatch({ type: "SET_SOUND_VOLUME", payload: volume });
  }, []);

  const togglePanel = useCallback(() => {
    dispatch({ type: "TOGGLE_PANEL" });
  }, []);

  const setPanelOpen = useCallback((open: boolean) => {
    dispatch({ type: "SET_PANEL_OPEN", payload: open });
  }, []);

  const resetSettings = useCallback(() => {
    dispatch({ type: "RESET_SETTINGS" });
  }, []);

  const addPreciseReference = useCallback((ref: PreciseReference) => {
    dispatch({ type: "ADD_PRECISE_REFERENCE", payload: ref });
  }, []);

  const updatePreciseReference = useCallback(
    (id: string, updates: Partial<PreciseReference>) => {
      dispatch({
        type: "UPDATE_PRECISE_REFERENCE",
        payload: { id, ...updates },
      });
    },
    [],
  );

  const removePreciseReference = useCallback((id: string) => {
    dispatch({ type: "REMOVE_PRECISE_REFERENCE", payload: id });
  }, []);

  const clearPreciseReferences = useCallback(() => {
    dispatch({ type: "CLEAR_PRECISE_REFERENCES" });
  }, []);

  const setSelfProfile = useCallback((profile: SelfProfile | null) => {
    dispatch({ type: "SET_SELF_PROFILE", payload: profile });
  }, []);

  const loadSelfProfile = useCallback(async () => {
    try {
      const profile = await fetchSelfProfileApi();
      dispatch({ type: "SET_SELF_PROFILE", payload: profile });
    } catch (error) {
      console.warn("Failed to load self-profile:", error);
    }
  }, []);

  const setSeed = useCallback((seed: number | null) => {
    dispatch({ type: "SET_SEED", payload: seed });
  }, []);

  const setEnableSurroundingsImage = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_ENABLE_SURROUNDINGS_IMAGE", payload: enabled });
  }, []);

  const setSurroundingsIncludePeople = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_SURROUNDINGS_INCLUDE_PEOPLE", payload: enabled });
  }, []);

  const setAdventureEnableCompositeScene = useCallback((enabled: boolean) => {
    dispatch({
      type: "SET_ADVENTURE_ENABLE_COMPOSITE_SCENE",
      payload: enabled,
    });
  }, []);

  const setFontFamily = useCallback((fontFamily: string) => {
    dispatch({ type: "SET_FONT_FAMILY", payload: fontFamily });
  }, []);

  const setClothingColorConsistency = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_CLOTHING_COLOR_CONSISTENCY", payload: enabled });
  }, []);

  const setRespectClothingLayers = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_RESPECT_CLOTHING_LAYERS", payload: enabled });
  }, []);
  const setLinkChatToImage = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_LINK_CHAT_TO_IMAGE", payload: enabled });
  }, []);

  const setEnableMultiplePeople = useCallback((enabled: boolean) => {
    dispatch({ type: "SET_ENABLE_MULTIPLE_PEOPLE", payload: enabled });
  }, []);

  const setMultiCharacterPanelEnabled = useCallback((enabled: boolean) => {
    dispatch({
      type: "SET_MULTI_CHARACTER_PANEL_ENABLED",
      payload: enabled,
    });
  }, []);

  const setNovelaiTextModel = useCallback(
    (model: string) =>
      saveSetting(
        "novelai_text_model",
        { novelai_text_model: model },
        (current) => current.novelaiTextModel,
        model,
        (value) => dispatch({ type: "SET_NOVELAI_TEXT_MODEL", payload: value }),
      ),
    [saveSetting],
  );

  const setNovelaiTier = useCallback((tier: number | null) => {
    dispatch({ type: "SET_NOVELAI_TIER", payload: tier });
  }, []);

  const setNovelaiImageModel = useCallback(
    (model: string) =>
      saveSetting(
        "novelai_image_model",
        { novelai_image_model: model },
        (current) => current.novelaiImageModel,
        model,
        (value) =>
          dispatch({ type: "SET_NOVELAI_IMAGE_MODEL", payload: value }),
      ),
    [saveSetting],
  );

  const setNovelaiCuratedImageModel = useCallback(
    (model: string) =>
      saveSetting(
        "novelai_curated_image_model",
        { novelai_curated_image_model: model },
        (current) => current.novelaiCuratedImageModel,
        model,
        (value) =>
          dispatch({ type: "SET_NOVELAI_CURATED_IMAGE_MODEL", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsEnabled = useCallback(
    (enabled: boolean) =>
      saveSetting(
        "tts_enabled",
        { tts_enabled: enabled },
        (current) => current.ttsEnabled,
        enabled,
        (value) => dispatch({ type: "SET_TTS_ENABLED", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsUseGpu = useCallback(
    (enabled: boolean) =>
      saveSetting(
        "tts_use_gpu",
        { tts_use_gpu: enabled },
        (current) => current.ttsUseGpu,
        enabled,
        (value) => dispatch({ type: "SET_TTS_USE_GPU", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsEngineDir = useCallback(
    (engineDir: string) =>
      saveSetting(
        "tts_engine_dir",
        { tts_engine_dir: engineDir },
        (current) => current.ttsEngineDir,
        engineDir,
        (value) => dispatch({ type: "SET_TTS_ENGINE_DIR", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsEnginePort = useCallback(
    (port: number) =>
      saveSetting(
        "tts_engine_port",
        { tts_engine_port: port },
        (current) => current.ttsEnginePort,
        port,
        (value) => dispatch({ type: "SET_TTS_ENGINE_PORT", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsModelDir = useCallback(
    (modelDir: string) =>
      saveSetting(
        "tts_model_dir",
        { tts_model_dir: modelDir },
        (current) => current.ttsModelDir,
        modelDir,
        (value) => dispatch({ type: "SET_TTS_MODEL_DIR", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsSpeakerId = useCallback(
    (speakerId: string | null) =>
      saveSetting(
        "tts_speaker_id",
        { tts_speaker_id: speakerId ?? "" },
        (current) => current.ttsSpeakerId,
        speakerId,
        (value) => dispatch({ type: "SET_TTS_SPEAKER_ID", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsStyleId = useCallback(
    (styleId: string | null) =>
      saveSetting(
        "tts_style_id",
        { tts_style_id: styleId ?? "" },
        (current) => current.ttsStyleId,
        styleId,
        (value) => dispatch({ type: "SET_TTS_STYLE_ID", payload: value }),
      ),
    [saveSetting],
  );

  const setTtsOutputFormat = useCallback(
    (format: "wav") =>
      saveSetting(
        "tts_output_format",
        { tts_output_format: format },
        (current) => current.ttsOutputFormat,
        format,
        (value) => dispatch({ type: "SET_TTS_OUTPUT_FORMAT", payload: value }),
      ),
    [saveSetting],
  );

  const setHistoryLookbackCount = useCallback(
    (count: number) => {
      const clamped = clampHistoryLookbackCount(count);
      return saveSetting(
        "history_lookback_count",
        { history_lookback_count: clamped },
        (current) => current.historyLookbackCount,
        clamped,
        (value) =>
          dispatch({ type: "SET_HISTORY_LOOKBACK_COUNT", payload: value }),
      );
    },
    [saveSetting],
  );

  const syncNanogptStatus = useCallback((data: UserSettingsResponse) => {
    const status = nanogptStatusFrom(data);
    dispatch({
      type: "SET_NANOGPT_STATUS",
      payload: {
        inUse: status.nanogptInUse,
        imageInUse: status.nanogptImageInUse,
        textInUse: status.nanogptTextInUse,
        configured: status.nanogptConfigured,
        imageEditSupported: status.imageEditSupported,
        textModel: status.nanogptTextModel,
        imageModel: status.nanogptImageModel,
      },
    });
  }, []);

  const refreshNovelaiTextPolicy = useCallback(async () => {
    try {
      const data = await fetchUserSettings();
      dispatch({
        type: "SET_NOVELAI_TEXT_POLICY",
        payload: {
          blockedModes: data.novelai_text_blocked_modes ?? [],
          mainTextLimited: data.novelai_main_text_limited ?? false,
          auxTextLimited: data.novelai_aux_text_limited ?? false,
          textInUse: data.novelai_text_in_use ?? false,
          ...auxTextStatusFrom(data),
        },
      });
      // 補助の送り先を NanoGPT にすると、利用状況の表示も出すようになる
      syncNanogptStatus(data);
    } catch (error) {
      console.warn("Failed to refresh the NovelAI text policy:", error);
    }
  }, [syncNanogptStatus]);

  const setAuxTextProvider = useCallback(
    async (next: AuxTextProvider) => {
      const previous = stateRef.current.auxTextProvider;
      dispatch({ type: "SET_AUX_TEXT_PROVIDER", payload: next });
      try {
        await updateUserSettings({ aux_text_provider: next });
      } catch (error) {
        // 保存できなければ画面の選択を元へ戻す
        dispatch({ type: "SET_AUX_TEXT_PROVIDER", payload: previous });
        console.error("Failed to save aux_text_provider to backend:", error);
        return false;
      }
      // OpenRouter は従量課金なので、料金の表示を出す
      if (next === "openrouter") {
        dispatch({ type: "SET_SHOW_COST", payload: true });
      }
      // 送り先によって NovelAI の文章の方針で止めるモードが変わる
      // (NanoGPT にしたときの利用状況の表示も、この読み直しで切り替わる)
      await refreshNovelaiTextPolicy();
      return true;
    },
    [refreshNovelaiTextPolicy],
  );

  const setNovelaiAutoGeneration = useCallback(
    async (enabled: boolean) => {
      dispatch({ type: "SET_NOVELAI_AUTO_GENERATION", payload: enabled });
      try {
        await updateUserSettings({ novelai_auto_generation: enabled });
        // 以前の動きの ON/OFF で、止めるモードが変わる
        await refreshNovelaiTextPolicy();
      } catch (error) {
        // 保存できなければ画面の表示をバックエンドの判定(元の値)に戻す
        dispatch({ type: "SET_NOVELAI_AUTO_GENERATION", payload: !enabled });
        console.error(
          "Failed to save novelai_auto_generation to backend:",
          error,
        );
      }
    },
    [refreshNovelaiTextPolicy],
  );

  const setHistoryLookbackTarget = useCallback(
    (target: HistoryLookbackTarget, enabled: boolean) => {
      dispatch({
        type: "SET_HISTORY_LOOKBACK_TARGET",
        payload: { target, enabled },
      });
    },
    [],
  );

  const setMemoryText = useCallback((memoryText: string | null) => {
    dispatch({ type: "SET_MEMORY_TEXT", payload: memoryText });
  }, []);

  const loadMemoryText = useCallback(async () => {
    try {
      const memoryText = await fetchMemoryTextApi();
      dispatch({ type: "SET_MEMORY_TEXT", payload: memoryText });
    } catch (error) {
      console.warn("Failed to load memory text:", error);
    }
  }, []);

  // 現在のNSFW設定で実際に使われるNovelAI画像モデルとV5判定
  const effectiveNovelaiImageModel = resolveEffectiveNovelaiImageModel(state);
  const isNovelaiV5Active =
    state.imageProvider === "novelai" &&
    isV5ImageModel(effectiveNovelaiImageModel);
  const novelaiPreciseReferenceFormat =
    state.imageProvider === "novelai"
      ? preciseReferenceFormat(effectiveNovelaiImageModel)
      : null;

  const value = useMemo<SettingsContextType>(
    () => ({
      state,
      setDifficulty,
      setBloomCalcMethod,
      setFeelingMode,
      setGenderCongruenceLlmEnabled,
      setLanguage,
      setNsfwMode,
      toggleNsfw,
      setImageProvider,
      setTotalCost,
      addTotalCost,
      resetTotalCost,
      setShowCost,
      setAnlasBalance,
      setDefaultInstructionType,
      setInpaintSettings,
      setInpaintMask,
      clearInpaintMask,
      toggleInpaint,
      setShowAchievementNotifications,
      setShowRealityAttributeNotification,
      setAdventureEnabled,
      setExperimentalPromptExpanderEnabled,
      setCharacterChatEnabled,
      setExperimentalSalonEnabled,
      setExperimentalHakoniwaEnabled,
      setHakoniwaPreferences,
      setCharacterChatWebSearchEnabled,
      setCharacterChatWeatherEnabled,
      setPlayMemoryEnabled,
      setPlayMemorySystemEnabled,
      setPlayMemoryUserEnabled,
      setConfirmFavoriteRemove,
      setIncludeSalonSessionsInGallery,
      setNewSettingsScreenEnabled,
      setSoundEnabled,
      setSoundVolume,
      togglePanel,
      setPanelOpen,
      resetSettings,
      addPreciseReference,
      updatePreciseReference,
      removePreciseReference,
      clearPreciseReferences,
      selfProfile: state.selfProfile,
      setSelfProfile,
      loadSelfProfile,
      setSeed,
      setEnableSurroundingsImage,
      setSurroundingsIncludePeople,
      setAdventureEnableCompositeScene,
      setFontFamily,
      setClothingColorConsistency,
      setLinkChatToImage,
      setEnableMultiplePeople,
      setRespectClothingLayers,
      setMultiCharacterPanelEnabled,
      setNovelaiTextModel,
      setNovelaiTier,
      setNovelaiImageModel,
      setNovelaiCuratedImageModel,
      effectiveNovelaiImageModel,
      isNovelaiV5Active,
      novelaiPreciseReferenceFormat,
      setTtsEnabled,
      setTtsUseGpu,
      setTtsEngineDir,
      setTtsEnginePort,
      setTtsModelDir,
      setTtsSpeakerId,
      setTtsStyleId,
      setTtsOutputFormat,
      setHistoryLookbackCount,
      setNovelaiAutoGeneration,
      refreshNovelaiTextPolicy,
      setAuxTextProvider,
      syncNanogptStatus,
      nanogpt,
      novelaiConsent,
      configLoaded,
      setHistoryLookbackTarget,
      memoryText: state.memoryText,
      setMemoryText,
      loadMemoryText,
    }),
    [
      state,
      setDifficulty,
      setBloomCalcMethod,
      setFeelingMode,
      setGenderCongruenceLlmEnabled,
      setLanguage,
      setNsfwMode,
      toggleNsfw,
      setImageProvider,
      setTotalCost,
      addTotalCost,
      resetTotalCost,
      setShowCost,
      setAnlasBalance,
      setDefaultInstructionType,
      setInpaintSettings,
      setInpaintMask,
      clearInpaintMask,
      toggleInpaint,
      setShowAchievementNotifications,
      setShowRealityAttributeNotification,
      setAdventureEnabled,
      setExperimentalPromptExpanderEnabled,
      setCharacterChatEnabled,
      setExperimentalSalonEnabled,
      setExperimentalHakoniwaEnabled,
      setHakoniwaPreferences,
      setCharacterChatWebSearchEnabled,
      setCharacterChatWeatherEnabled,
      setPlayMemoryEnabled,
      setPlayMemorySystemEnabled,
      setPlayMemoryUserEnabled,
      setConfirmFavoriteRemove,
      setIncludeSalonSessionsInGallery,
      setNewSettingsScreenEnabled,
      setSoundEnabled,
      setSoundVolume,
      togglePanel,
      setPanelOpen,
      resetSettings,
      addPreciseReference,
      updatePreciseReference,
      removePreciseReference,
      clearPreciseReferences,
      setSelfProfile,
      loadSelfProfile,
      setSeed,
      setEnableSurroundingsImage,
      setSurroundingsIncludePeople,
      setAdventureEnableCompositeScene,
      setFontFamily,
      setClothingColorConsistency,
      setLinkChatToImage,
      setEnableMultiplePeople,
      setRespectClothingLayers,
      setMultiCharacterPanelEnabled,
      setNovelaiTextModel,
      setNovelaiTier,
      setNovelaiImageModel,
      setNovelaiCuratedImageModel,
      effectiveNovelaiImageModel,
      isNovelaiV5Active,
      novelaiPreciseReferenceFormat,
      setTtsEnabled,
      setTtsUseGpu,
      setTtsEngineDir,
      setTtsEnginePort,
      setTtsModelDir,
      setTtsSpeakerId,
      setTtsStyleId,
      setTtsOutputFormat,
      setHistoryLookbackCount,
      setNovelaiAutoGeneration,
      refreshNovelaiTextPolicy,
      setAuxTextProvider,
      syncNanogptStatus,
      nanogpt,
      novelaiConsent,
      configLoaded,
      setHistoryLookbackTarget,
      setMemoryText,
      loadMemoryText,
    ],
  );

  return (
    <SettingsContext.Provider value={value}>
      {children}
    </SettingsContext.Provider>
  );
}

// Custom Hook
export function useSettings(): SettingsContextType {
  const context = useContext(SettingsContext);
  if (!context) {
    throw new Error("useSettings must be used within a SettingsProvider");
  }
  return context;
}
