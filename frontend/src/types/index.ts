/**
 * TypeScript type definitions for TSF Game.
 * Uses original parameter names (bloom, shame, adaptation).
 */

// Session statistics with original parameter names
export interface SessionStats {
  bloom: number; // 開花度
  shame: number; // 羞恥心
  adaptation: number; // 順応度
  passedCriticalPoints: number[];
  difficulty: string;
  nsfwMode: boolean; // NSFWモード
  enablePromptPreview: boolean; // プロンプト確認
}

// History item
export interface HistoryItem {
  id: string;
  instruction: string;
  imageUrl: string;
  feelingText: string;
  beforeDescription: string;
  afterDescription: string;
  timestamp: string;
  instructionType?: string;
  costumeCategory?: string;
  exposureLevel?: string; // exposure_level を維持
  ageImpression?: string;
  relatedMessageId?: string; // 007: 関連するチャットメッセージID
  seed?: number;
  surroundingsImageUrl?: string;
  /** 絵と本文を別の操作で作る構成で、本文をまだ書いていない手番の種類 */
  textPending?: FeelingPendingKind;
}

/** 本文を待っている手番の種類。request は依頼モード(採点と反応をまとめて作る) */
export type FeelingPendingKind = "feeling" | "request";

// Character
export interface Character {
  id: string;
  name: string;
  thumbnail: string;
  description: string;
  /** 以下はテンプレートキャラクター一覧(/game/characters)が返す人物像 */
  pronoun?: string;
  personality?: string;
  gender?: string;
  /** TSF(性転換・変身)への態度。依頼モードの依頼文と反応に使う */
  tsf_attitude?: string;
}

// Ending
export interface Ending {
  id: string;
  name: string;
  description: string;
  triggerCondition: string;
  badge: string;
  speech: string;
  summary?: string;
}

// Difficulty preset
export interface DifficultyPreset {
  id: string;
  name: string;
  description: string;
}

// NovelAI Subscription response from backend API
export interface NovelAISubscriptionResponse {
  tier: number; // 0: Free, 1: Tablet, 2: Scroll, 3: Opus
  active: boolean; // サブスクリプションがアクティブか
  expires_at?: string; // 有効期限 (ISO 8601)
  usage?: {
    percent: number;
    is_negative: boolean;
    time_until_next_percent: number;
  } | null; // V5 利用上限（未対応アカウントは null）
}

// NovelAI Subscription state in frontend
export interface NovelAISubscriptionState {
  tier: number | null; // nullは未取得
  isOpus: boolean; // tier === 3
  warningDismissed: boolean; // 警告を無視して続行を選択
  checkFailed: boolean; // API呼び出し失敗
}

// NovelAI タグサジェスト (006-novelai-prompt-enhancement)
export interface TagSuggestion {
  tag: string; // タグ文字列 (例: tifa_lockhart)
  count?: number; // 関連度/出現数スコア (optional)
}

export interface TagSuggestResponse {
  tags: TagSuggestion[]; // タグ候補リスト
  query?: string; // 元のクエリ (デバッグ用)
}

// localStorage保存用のInpaintSettings (永続化対象フィールドのみ)
export interface StoredInpaintSettings {
  promptOverride: string; // 直接プロンプト
  negativePrompt: string; // ネガティブプロンプト
  i2iStrength: number; // i2i強度 (0.05-0.99)
  maskStrength: number; // マスク強度 (0.05-1.0)
  inpaintNoise: number; // ノイズ (0-0.5)
}

// SSE event types
export type SSEEventType =
  | "text"
  | "image"
  | "stats"
  | "critical"
  | "ending"
  | "complete"
  | "cost"
  | "error"
  | "surroundings_image"
  | "anlas";

// SSE stats data
export interface SSEStatsData {
  bloom: number;
  shame: number;
  adaptation: number;
}

// SSE ending data (バックエンドのフィールド名に合わせる)
export interface SSEEndingData {
  ending_id: string;
  title: string; // バックエンドはtitleを送信
  description: string;
  badge: string;
  final_speech: string; // バックエンドはfinal_speechを送信
  summary?: string;
  is_new?: boolean;
}

// SSE critical point data
export interface SSECriticalData {
  threshold: number;
  name: string;
  effect_type: string;
  speech: string;
}

// SSE achievement data (007-chat-interactive-ux)
export interface SSEAchievementData {
  achievement_id: string;
  name: string;
  description: string;
  icon: string;
  category: string;
}

// API response types
export interface SessionResponse {
  session_id: string;
  character_id: string | null;
  current_image_url: string;
  transformation_count: number;
  history: HistoryItem[];
  stats: SessionStats | null;
  created_at: string;
  updated_at: string;
  // 復帰用データ
  attributes: SessionAttribute[];
  conversation_history: ConversationMessage[];
}

export interface CharactersResponse {
  characters: Character[];
}

export interface StartSessionRequest {
  character_id?: string;
  difficulty?: string;
  nsfw_mode?: boolean;
}

export interface StartCustomSessionRequest {
  image: string; // Base64 encoded image
  difficulty?: string;
  nsfw_mode?: boolean;
}

// Conversation message
export interface ConversationMessage {
  id: string;
  role: "user" | "character";
  content: string;
  createdAt: string;
  instruction_type?: string | null;
}

// Session attribute
export interface SessionAttribute {
  id: string;
  text: string;
}

// Session summary (for list view)
export interface SessionSummary {
  sessionId: string;
  characterId: string | null;
  characterName: string | null;
  thumbnailUrl: string | null;
  transformationCount: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
  lastInstruction: string | null;
}

// Session list response
export interface SessionListResponse {
  sessions: SessionSummary[];
  totalCount: number;
}

// Mask info (NovelAI専用)
export interface MaskInfo {
  id: string;
  name: string;
  type: "system" | "history" | "preset";
  url: string;
  created_at?: string; // バックエンドの命名規則に合わせる
}

// Mask list response (NovelAI専用)
export interface MaskListResponse {
  system: MaskInfo[];
  history: MaskInfo[];
  presets: MaskInfo[];
}

// Mask preset (NovelAI専用)
export interface MaskPreset {
  id: string;
  name: string;
  type: "preset";
  url: string;
  created_at: string;
}

// Attribute preset (localStorage保存用)
export interface AttributePreset {
  id: string;
  name: string;
  attributes: string[];
  createdAt: string;
}

// Inpaint settings (モーダル内で管理)
export interface InpaintSettings {
  enabled: boolean; // インペイント有効
  brushSize: number; // ブラシサイズ (4-96)
  eraserMode: boolean; // 消しゴムモード
  i2iStrength: number; // i2i強度 (0.05-0.99)
  maskStrength: number; // マスク強度 (0.05-1.0)
  inpaintNoise: number; // ノイズ (0-0.5)
  invertMask: boolean; // マスク反転
  negativePrompt: string; // ネガティブプロンプト
  promptOverride: string; // 直接プロンプト
}

export interface InpaintMaskState {
  maskDataUrl: string | null;
  selectedMaskId: string | null;
}

export interface SurroundingsImageState {
  imageBase64: string;
  historyId: string;
  seed?: number;
}

// Default inpaint settings
export const DEFAULT_INPAINT_SETTINGS: InpaintSettings = {
  enabled: false,
  brushSize: 32,
  eraserMode: false,
  i2iStrength: 0.9,
  maskStrength: 1.0,
  inpaintNoise: 0.0,
  invertMask: false,
  negativePrompt: "",
  promptOverride: "",
};

export const DEFAULT_INPAINT_MASK_STATE: InpaintMaskState = {
  maskDataUrl: null,
  selectedMaskId: null,
};

// =============================================================================
// 007-chat-interactive-ux: 新規型定義
// =============================================================================

/**
 * 指示タイプ (着せ替え/現実改変/会話)
 */
export type InstructionType =
  | "dress_up"
  | "reality_alter"
  | "conversation"
  | "action"
  | "image_only";

/**
 * 指示タイプのラベル (日本語)
 */
export const INSTRUCTION_TYPE_LABELS: Record<InstructionType, string> = {
  dress_up: "着せ替え",
  reality_alter: "現実改変",
  conversation: "会話",
  action: "行動",
  image_only: "画像のみ",
};

/**
 * 実績定義
 */
export interface Achievement {
  id: string;
  name: string;
  description: string;
  category: string; // transform, crossdress, reality, collection, self, salon
  icon: string;
  condition_type: string; // count, specific, threshold
  condition_target: string;
  condition_value: number;
  is_hidden: boolean;
  hint?: string | null; // 未開放時のヒントテキスト
}

/**
 * ユーザー実績達成状態
 */
export interface UserAchievementStatus {
  achievement_id: string;
  achieved_at: string | null; // 達成日時（ISO 8601）、未達成はnull
  progress: number; // 現在の進捗値
  is_achieved: boolean;
}

/**
 * ギャラリーアイテム
 * 履歴から派生したギャラリー表示用データ
 * バックエンドAPIに合わせてスネークケースを使用
 */
export interface GalleryItem {
  id: string;
  session_id: string;
  image_url: string;
  instruction: string;
  feeling_text: string | null;
  before_description: string | null;
  after_description: string | null;
  timestamp: string;
  costume_category: string | null;
  exposure_level: string | null;
  /** お気に入り登録済みか (spec 009) */
  is_favorited?: boolean;
}

/**
 * ギャラリーセッション
 * セッション毎にグループ化されたギャラリー表示用データ
 */
export interface GallerySession {
  session_id: string;
  character_name: string | null;
  thumbnail_url: string;
  item_count: number;
  first_timestamp: string;
  last_timestamp: string;
  self_mode?: boolean;
  has_summary?: boolean;
  /** 検索ヒット時の代表スニペット */
  match_snippet?: string | null;
  /** 最新 History の指示テキスト（セッション識別用） */
  last_instruction?: string | null;
  /** play: 通常のプレイ / salon: サロン経営の接客から生まれたセッション */
  origin?: "play" | "salon";
}

/**
 * ギャラリーの表示モード
 */
export type GalleryViewMode = "card" | "list";

/**
 * 精密参照画像の参照種類。衣装（costume）は V5 のみ
 */
export type PreciseReferenceType =
  | "character"
  | "style"
  | "character&style"
  | "costume";

/**
 * 精密参照画像（NovelAI Character Reference）
 * セッション内の一時状態として管理され、永続化しない
 */
export interface PreciseReference {
  id: string;
  imageData: string;
  fileName: string;
  type: PreciseReferenceType;
  /** キャラ系の参照で衣装も参照するか（V5 のみ有効） */
  includeOutfit: boolean;
  strength: number;
  /** 忠実度（V4.5 のみ有効。V5 では廃止） */
  fidelity: number;
  enabled: boolean;
}

/**
 * チャットメッセージ
 * フロントエンドでのチャット表示用データ
 */
export interface ChatMessage {
  id: string;
  sessionId: string;
  role: "user" | "system" | "character";
  content: string;
  createdAt: string;
  instructionType?: InstructionType;
  attachedImageUrl?: string;
  relatedHistoryId?: string;
  /** バックエンド会話レコードのID */
  conversationId?: string;
  pendingToken?: string;
  isStreaming?: boolean;
  /** 心境テキストメッセージかどうか */
  isFeelingText?: boolean;
  /** 本文をまだ書いていない手番の心境メッセージ。ボタンを押すと本文を書く */
  feelingPending?: FeelingPendingKind;
  surroundingsImageUrl?: string;
  seed?: number;
}

export type PendingMessageStatus =
  | "pending"
  | "resolvable"
  | "resolved"
  | "failed";

export interface PendingMessageIdentity {
  tempToken: string;
  userMessageId: string;
  feelingMessageId: string | null;
  resolvedHistoryId: string | null;
  status: PendingMessageStatus;
}

// NovelAI V5 usage limit information
export interface NovelAIUsage {
  percent: number;
  isNegative: boolean;
  timeUntilNextPercent: number;
}

// Anlas balance information
export interface AnlasBalance {
  fixedAnlas: number;
  purchasedAnlas: number;
  totalAnlas: number;
  usage?: NovelAIUsage | null; // V5 利用上限（レスポンスに無ければ null）
}

// Surroundings image SSE event data
export interface SurroundingsImageEvent {
  image: string;
  historyId: string;
}

// =============================================================================
// Multi-character persistence (spec 005)
// =============================================================================

export type CharacterPosition =
  | "left"
  | "center-left"
  | "center"
  | "center-right"
  | "right";

export type CharacterReactionStyle =
  | "default"
  | "bold"
  | "gentle"
  | "cheerful"
  | "shy"
  | "calm"
  | "passionate";

/** 登場人物の性格プロフィール（自分自身モードの SelfProfile と同じ項目） */
export interface CharacterProfile {
  personality: string;
  reaction_style: CharacterReactionStyle;
  pronoun: string;
  /** 空文字は未設定 */
  gender: "man" | "woman" | "";
  interests: string[];
  tsf_attitude: string;
  /** 自動生成の元にするメモ */
  memo: string;
  /*
   * ここから下はキャラクターメイクで足した項目。キャラチャットの人物設定にだけ
   * 使う。バックエンドは常に返すが、登場人物の編集など古い経路では省略できる。
   */
  /** 口調・話し方 */
  speech_style?: string;
  /** セリフの例(改行区切り) */
  sample_lines?: string;
  /** 知識・背景 */
  knowledge?: string;
  /** キャラチャットを始めたときの最初のひとこと */
  greeting?: string;
}

/** キャラクターの声(AivisSpeech)。未設定ならユーザー設定の声を使う */
export interface CharacterVoice {
  speaker_id: string;
  style_id: string;
}

/** 今の姿の出どころ: 設定 / 直前の手番の結果（履歴） / 姿を固定 */
export type CharacterLookSource = "spec" | "history" | "fixed";

/** 主人公以外の人物が指示の対象になったときに持つパラメータ（履歴に残した値） */
export interface CharacterStats {
  bloom: number;
  shame: number;
  adaptation: number;
  transformation_count: number;
}

// Note: AGENTS.md naming exception - backend returns snake_case fields,
// so the frontend types follow snake_case as well for direct mapping.
export interface SessionCharacter {
  id: string;
  session_id: string;
  slot_index: number;
  name: string;
  appearance_natural: string;
  appearance_tags: string;
  position: CharacterPosition;
  is_protagonist: boolean;
  appearance_lock: boolean;
  exclude_from_effects: boolean;
  source_preset_id: string | null;
  /** 人物ごとのネガティブタグ（NovelAI の character prompt の uc） */
  negative_tags: string;
  profile: CharacterProfile | null;
  /** false の人物は登録を残したまま画像・テキストに反映しない */
  on_stage: boolean;
  /** 姿を選んだソースのサムネイル（API 相対パス） */
  thumbnail_url: string | null;
  /** 次の手番で使う姿の出どころ */
  look_source: CharacterLookSource;
  /** 直前の手番で描いた姿（履歴に残したタグ）。まだ無ければ null */
  current_tags: string | null;
  /** 主人公以外のパラメータ。まだ指示の対象になっていなければ null */
  stats: CharacterStats | null;
  created_at: string;
  updated_at: string;
}

export interface CharacterPreset {
  id: string;
  name: string;
  appearance_natural: string;
  appearance_tags: string;
  default_position: CharacterPosition;
  negative_tags: string;
  profile: CharacterProfile | null;
  thumbnail_url: string | null;
  /** 3D モデル(登録済み VRM)の ID。削除済みのモデルを指していることもある */
  avatar_model_id: string | null;
  voice: CharacterVoice | null;
  /** 立ち絵(API 相対 URL)。未設定なら null */
  portrait_url: string | null;
  /** サロン経営でお客様として来店するか(立ち絵があるときだけ来店候補に入る) */
  salon_enabled: boolean;
  created_at: string;
  updated_at: string;
}

/** 組み合わせプリセットに保存された 1 人分 */
export interface CharacterGroupMember {
  name: string;
  appearance_natural: string;
  appearance_tags: string;
  negative_tags: string;
  position: CharacterPosition;
  appearance_lock: boolean;
  exclude_from_effects: boolean;
  on_stage: boolean;
  profile: CharacterProfile | null;
  thumbnail_url: string | null;
}

/** 登場人物の組み合わせ（主人公以外の一式） */
export interface CharacterGroupPreset {
  id: string;
  name: string;
  members: CharacterGroupMember[];
  created_at: string;
  updated_at: string;
}

/** 依頼モード: 依頼の好み1件。本文は一度満たされるまで null */
export interface SessionRequestPreference {
  id: string;
  /** 好みの分類(色合い・丈など)。未開示でも見える手掛かり */
  hint: string;
  text: string | null;
  /** 最新の手番で満たしているか */
  met: boolean;
}

/** 依頼モードの依頼(公開ビュー)。backend の SessionRequestResponse と同じ形 */
export interface SessionRequestView {
  wish: string;
  status: "active" | "fulfilled" | string;
  /** 最新の手番の満足度 (0-100) */
  satisfaction: number;
  /** 1つ前の評価済み手番の満足度。無ければ null(増減の表示に使う) */
  previous_satisfaction?: number | null;
  /** 依頼達成となる満足度 */
  threshold: number;
  fit: string | null;
  /** 最新の手番のヒント。好みを全部満たしていれば空 */
  hint: string;
  /** ヒントと心境のほのめかしが指している(まだ満たしていない)好みの id */
  focus_preference_id?: string | null;
  preferences: SessionRequestPreference[];
  evaluated_turns: number;
  /** 施術の手数の上限。null は上限なし */
  turn_limit: number | null;
  /** 使った手数(評価に失敗した手番も含む) */
  turns_used: number;
  /** 残りの手数。null は上限なし */
  turns_remaining: number | null;
  /** カウンセリングで質問できる回数と、そのやり取り */
  question_limit: number;
  questions: SessionRequestQuestion[];
  questions_remaining: number;
  /** 最新の手番で、カウンセリングの答えを汲んだことによる加点 */
  listening_bonus: number;
  /** 依頼を作り直せるか(最初の着せ替えの前だけ) */
  can_regenerate: boolean;
  /** 心境の中のヒントの一文が〔〕で囲まれているか(サロンのやさしい・ふつう) */
  emphasize_hints?: boolean;
  /** カウンセリングの答えの手掛かりの強さ(サロンは難易度で決まる) */
  clue_level?: "plain" | "normal" | "subtle" | string;
  /** 成人向けの依頼か(サロンの過激施術) */
  sensitive?: boolean;
  /** 成人向けの依頼で、願いの姿でしたいこと(お披露目の体験の場面の指示) */
  experience?: string;
  /** 姿や願いに未成年を思わせる目印があり、体験の場面を描かないか */
  experience_blocked?: boolean;
  /** 成人向けの依頼を作れず、全年齢の依頼に切り戻したか(生成した直後の応答だけ) */
  sensitive_fallback?: boolean;
  /** 全年齢に切り戻した理由(依頼主の設定か姿に未成年の目印があった / 生成に失敗した) */
  sensitive_fallback_reason?: "minor_markers" | "generation_failed" | null;
}

/** カウンセリングのやり取り1件 */
export interface SessionRequestQuestion {
  question: string;
  answer: string;
  /** 最新の手番の姿がこの答えを汲んでいるか(加点の対象) */
  reflected: boolean;
  /** 答えに手掛かりを滲ませた好みの id */
  target_id?: string | null;
}
