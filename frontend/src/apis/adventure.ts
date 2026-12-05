import { API_BASE } from "../utils/api";
import { apiErrorFromResponse, requestJson } from "../utils/http";
import { readSseEvents } from "../utils/sse";

export type AdventurePreset =
  | "infiltration"
  | "escape"
  | "negotiation"
  | "disguise"
  | "romance";
export type AdventureStatus = "active" | "success" | "partial" | "failure";
/**
 * gift / work / confess は romance プリセット専用の行動。
 * item_action は持ち物パネルのボタン(渡す・使う・着る・脱ぐ・捨てる)
 */
export type AdventureInputKind =
  | "choice"
  | "free_text"
  | "reality_alter"
  | "gift"
  | "work"
  | "confess"
  | "item_action";
/** 物語の語りの人称。second_person が従来どおりの既定 */
export type AdventureNarrationVoice =
  | "second_person"
  | "third_person"
  | "first_person";
/** セリフの口調。polite が既定。custom のときだけ自由入力を使う */
export type AdventureSpeechStyle = "polite" | "casual" | "formal" | "custom";
/**
 * LLMが返すBGMカテゴリ。有効なキー集合はバックエンドのカタログJSONが
 * 定義するため、フロントでは自由文字列として扱い未知キーは既定曲へ倒す。
 */
export type AdventureBgmKey = string;

/** GET /adventure/bgm が返す1曲分の情報。url は API_BASE 適用済み */
export interface AdventureBgmTrack {
  key: string;
  url: string;
  /** 音声ファイル名。BGMテスト画面では曲名としてそのまま表示する */
  file: string;
  /** LLM の選曲ガイドに使う用途説明 */
  description: string;
  /**
   * 出所の表記。表示文そのものが入るのでフロントでは加工せずそのまま出す
   * （例: "SUNO v4.5-all で作成"）。表記不要な曲では未設定。
   */
  credit?: string | null;
  /**
   * どのモードの曲か。salon はサロン経営の画面だけが使う。salon_se はサロンの効果音。
   * hakoniwa は AI箱庭のふだんの曲(出来事の曲は adventure から選ぶ)
   */
  scope?: "adventure" | "salon" | "salon_se" | "hakoniwa";
}

/** GET /adventure/bgm が返すBGMカタログ */
export interface AdventureBgmCatalog {
  default_key: string;
  tracks: AdventureBgmTrack[];
}

export interface AdventureChoice {
  id: string;
  label: string;
}

export interface AdventureMilestone {
  id: string;
  label: string;
}

export interface AdventureVisualCharacter {
  name: string;
  description: string;
  clothing: string;
  action: string;
}

export interface AdventureVisualState {
  location: string;
  appearance: string;
  clothing: string;
  surroundings: string;
  main_characters: AdventureVisualCharacter[];
}

export interface AdventureImagePrompt {
  scene_tags: string;
  player_tags: string;
  npc_tags: string[];
}

export type AdventureGiftTier = "budget" | "standard" | "luxury";

export interface AdventureGift {
  id: string;
  name: string;
  price: number;
  tier: AdventureGiftTier;
}

/** 持ち物システム。語彙は backend の consts/adventure_inventory.py と一致させる */
export type AdventureInventoryCategory =
  | "clothing"
  | "underwear"
  | "accessory"
  | "consumable"
  | "tool"
  | "document"
  | "key"
  | "gift"
  | "other";
export type AdventureItemActionKind =
  | "give"
  | "use"
  | "wear"
  | "unwear"
  | "discard";

export interface AdventureInventoryItem {
  id: string;
  name: string;
  category: AdventureInventoryCategory | string;
  tags: string[];
  quantity: number;
  /** 着用中(衣類系のみ)。ビジュアルの服装に反映される */
  worn: boolean;
  capabilities: AdventureItemActionKind[];
  /** 入手元: player / world / reality / character:<名前> */
  obtained_from: string;
  obtained_turn: number;
}

/**
 * 改変の代償。現実改変を確定させた手番ごとに1件生まれる。
 * amount があるもの(romance のみ)は請求で、HUD から支払うと解決する
 */
export interface AdventureRealityCost {
  id: string;
  text: string;
  severity: "minor" | "major" | string;
  /** 代償を生んだ現実改変ルール */
  source_rule: string;
  /** romance の請求額。物語上の障害(非 romance)は null */
  amount: number | null;
  created_turn: number | null;
  /** 解決した手番。未解決は null */
  resolved_turn: number | null;
  /** story(物語の中で解決) / paid(支払い済み)。未解決は null */
  resolution: "story" | "paid" | string | null;
}

/** 手番で発生・解決した代償の記録 */
export interface AdventureRealityCostApplied {
  type: "created" | "resolved" | string;
  id: string;
  text: string;
  amount: number | null;
}

/** 持ち物の変化の記録。origin は event(判定)/reality(現実改変)/action(パネル操作) */
export interface AdventureInventoryLogEntry {
  turn: number;
  type: string;
  item?: string | null;
  item_id?: string | null;
  quantity?: number | null;
  from?: string | null;
  to?: string | null;
  npc?: string | null;
  reason?: string | null;
  origin: "event" | "reality" | "action";
}

export interface AdventureInventory {
  items: AdventureInventoryItem[];
  log: AdventureInventoryLogEntry[];
}

/** NPC ごとの境界侵害の記録(ノートは隠し情報なので配信されない) */
export interface AdventureNpcState {
  boundary_violations: number;
  last_violation_turn: number | null;
}

/** 持ち物パネルの行動。target は渡す相手(NPC 名) */
export interface AdventureItemAction {
  item_id: string;
  action: AdventureItemActionKind;
  target?: string;
}

/** submitTurn の追加オプション */
export interface AdventureTurnOptions {
  giftId?: string;
  itemAction?: AdventureItemAction;
}

/** romance の公開状態。隠し好みはサーバ側で除外済み */
export interface AdventureSim {
  total_days: number;
  /** 次に行動する日。1始まり */
  day: number;
  /** 次に行動する時間帯 */
  slot: "day" | "night";
  /** 今表示している場面(直前に解決した手番)の日。開幕フレームでは null */
  scene_day?: number | null;
  /** 今表示している場面の時間帯。day/slot とは常に半日ずれる */
  scene_slot?: "day" | "night" | null;
  /** この手番がエピローグ(期限なし継続プレイ)中か */
  epilogue?: boolean;
  affection: number;
  stage: "stranger" | "friend" | "aware" | "mutual";
  money: number;
  partner_name: string;
  /** 攻略対象の口調。空なら人物像に任せる。導入前の旧 run では未定義 */
  partner_speech_style?: string;
  /** 攻略対象の外見。現実改変で書き換わる。配信前の旧 run では未定義 */
  partner_appearance?: string;
  /** 主人公(自分)。導入前の旧 run では未定義 */
  player_name?: string;
  player_character_id?: string;
  job: { name: string; wage: number };
  gift_catalog: AdventureGift[];
  given_gift_ids: string[];
  confession_available: boolean;
}

/**
 * タグを省略するとサーバが現在の状態からプロンプトを組み直す。
 * 立ち絵の再試行のように「今の状態でもう一度」だけしたい経路で使う。
 */
export interface AdventureImageRegenerateOptions
  extends Partial<AdventureImagePrompt> {
  redraw_from_reference: boolean;
  /**
   * portrait は主人公の立ち絵だけ、partner は romance の攻略対象の立ち絵だけを
   * 作り直す(対面会話モードの↻)。next は NovelAI で残した絵の次の 1 枚を描く。
   * 既定は場面画像
   */
  target?: "scene" | "portrait" | "partner" | "next";
}

export interface AdventureTurn {
  id: string;
  turn_number: number;
  client_turn_id: string;
  user_input: string;
  input_kind: AdventureInputKind;
  /** 対面会話モードの 3D モデル向け。攻略対象の表情・身振り(旧ターンは null) */
  partner_expression?: string | null;
  partner_gesture?: string | null;
  /**
   * このターン確定時点の 3D モデル(VRM)。着替え(衣装差分の切替)が起きると
   * 前ターンと変わる。romance 以外・旧ターン・未設定は null
   */
  companion_avatar_id?: string | null;
  companion_avatar_url?: string | null;
  narrative: string;
  /** このターン時点の現在地。旧ターンでは null */
  location: string | null;
  /** このターン時点のBGMカテゴリ。旧ターンでは null */
  bgm?: AdventureBgmKey | null;
  /** このターン時点のBGM選曲理由(LLM出力)。旧ターンでは null */
  bgm_reason?: string | null;
  choices: AdventureChoice[];
  image_url: string | null;
  image_status: string;
  /** 中央の立ち絵のこのターン時点の画像 */
  portrait_image_url: string | null;
  portrait_status: string;
  created_at: string | null;
  run_status?: AdventureStatus;
  remaining_turns?: number;
  clues?: string[];
  completed_milestones?: string[];
  visual_state?: AdventureVisualState | null;
  ending_title?: string | null;
  ending_summary?: string | null;
  /** romance のみ。ターン確定時点の公開シミュ状態 */
  sim?: AdventureSim | null;
  /** romance のみ。ターン確定時点の攻略対象の様子。無ければ null */
  partner_note?: string | null;
  /** romance のみ。ターン確定時点の攻略対象の立ち絵 */
  partner_portrait_url?: string | null;
  /**
   * romance のみ。この手番で攻略対象の立ち絵を描いたか、据え置いた理由。
   * 旧ターンは null(FE は前手番と URL が一致するかで据え置きを判定する)
   */
  partner_portrait_status?: AdventurePartnerPortraitStatus | null;
  /** romance のみ。ターン確定時点の背景(現在地・時間帯ごとに変わる) */
  background_image_url?: string | null;
  /** 持ち物 ON のみ。この手番確定時点の所持品と履歴 */
  inventory?: AdventureInventory | null;
  /** 持ち物 ON のみ。この手番で適用した持ち物の変化 */
  world_events_applied?: AdventureInventoryLogEntry[];
  /** 改変の代償 ON のみ。この手番確定時点の代償の一覧 */
  reality_costs?: AdventureRealityCost[];
  /** 改変の代償 ON のみ。この手番で発生・解決した代償 */
  reality_costs_applied?: AdventureRealityCostApplied[];
}

/**
 * 攻略対象の立ち絵をその手番で描いたか、据え置いた理由。
 * backend の consts/adventure_partner_portrait.py と同じ集合
 */
export type AdventurePartnerPortraitStatus =
  | "generated"
  | "not_requested"
  | "scene_unchanged"
  | "partner_absent"
  | "failed"
  | "visual_failed"
  | "pending";

/** NovelAI で描く操作を待っている絵の種類(backend の pending_images の steps) */
export type AdventurePendingImageStep =
  | "background"
  | "portrait"
  | "partner"
  | "composite";

export interface AdventureRun {
  id: string;
  source_session_id: string | null;
  source_history_id: string | null;
  /** Prompt Expander のエントリから開始した run。セッション由来なら null */
  source_prompt_expander_entry_id: string | null;
  preset: AdventurePreset;
  scenario_template_id: string | null;
  title: string;
  objective: string;
  setting: string;
  constraints: string[];
  status: AdventureStatus;
  /** エンディング後の継続プレイ中。status は終了のまま操作だけ許可される */
  epilogue?: boolean;
  /** 開始時点(手番0)への巻き戻しに対応しているか。旧runでは false */
  can_rewind_to_opening?: boolean;
  turn_count: number;
  max_turns: number;
  remaining_turns: number;
  ending_title: string | null;
  ending_summary: string | null;
  clues: string[];
  /** プレイ中に「現実改変：〜」で宣言された世界ルール。旧runでは未定義 */
  reality_rules?: string[];
  /** ENABLE_PROMPT_PREVIEW。プロンプト確認UIの出し分けに使う */
  enable_prompt_preview?: boolean;
  milestones: AdventureMilestone[];
  completed_milestones: string[];
  /** 現在地・登場人物などの最新ビジュアル状態。開始直後は null のことがある */
  visual_state: AdventureVisualState | null;
  opening_narrative: string;
  opening_image_url: string;
  /** 現在(最新state)のBGMカテゴリ。旧runでは null */
  bgm?: AdventureBgmKey | null;
  /** 現在のBGM選曲理由(LLM出力)。旧runでは null */
  bgm_reason?: string | null;
  /** 開幕(手番0)時点のBGMカテゴリ。旧runでは null */
  opening_bgm?: AdventureBgmKey | null;
  /** 開幕時点のBGM選曲理由。旧runでは null */
  opening_bgm_reason?: string | null;
  choices: AdventureChoice[];
  current_image_url: string;
  current_image_prompt: AdventureImagePrompt | null;
  /** NovelAI精密参照。既定false。trueのとき参照1枚あたりAnlas追加消費 */
  use_precise_reference: boolean;
  /** 既定false。trueのときのみポートレート更新後に合成シーンも直列で再生成する */
  enable_composite_scene: boolean;
  /** 衣装レイヤー考慮。trueのとき外衣に覆われた下着を画像タグから外す */
  respect_clothing_layers: boolean;
  /** この run 専用の NovelAI 画像モデル上書き。null ならグローバル設定に従う */
  image_model_override?: string | null;
  /** 物語の語りの人称。旧runは second_person 扱い */
  narration_voice: AdventureNarrationVoice;
  /** first_person のときに使う一人称語 */
  narration_pronoun: string;
  /** 主人公のセリフの口調。旧runは polite 扱い */
  player_speech_style: AdventureSpeechStyle;
  /** custom のときに使う自由入力 */
  player_speech_custom: string;
  /** 開始時に一度だけ生成される背景。非合成モードの固定背景として使用 */
  background_image_url: string | null;
  /** 現在の中央の立ち絵（最新ターン分） */
  portrait_image_url: string | null;
  /** 開始時ポートレート（ターンストリップの先頭用） */
  opening_portrait_url: string | null;
  /** romance のみ。非合成モードで並置表示する攻略対象の立ち絵(最新) */
  partner_portrait_url?: string | null;
  /** romance のみ。開幕(手番0)時点の攻略対象の立ち絵 */
  opening_partner_portrait_url?: string | null;
  /** romance のみ。最新手番で攻略対象の立ち絵を描いたか、据え置いた理由 */
  partner_portrait_status?: AdventurePartnerPortraitStatus | null;
  /** NovelAI で描く操作を待っている絵(描く順)。無ければ空 */
  pending_image_steps?: AdventurePendingImageStep[];
  /**
   * 待っている絵のタグがまだ無い(本文と判定を 1 回で作った手番・開幕)。
   * 最初の「絵を描く」が場面を読み取ってから 1 枚描き、描く枚数はそこで決まる
   */
  pending_images_unread?: boolean;
  /**
   * romance のみ。攻略対象の設定だけ済み、開幕がまだ無い。
   * 「物語を始める」(startAdventureOpening)で開幕を作る
   */
  opening_pending?: boolean;
  /** romance のみ。他プリセットでは未定義 */
  sim?: AdventureSim | null;
  /** romance のみ。開幕(手番0)時点の公開シミュ状態 */
  opening_sim?: AdventureSim | null;
  /**
   * 対面会話モード(romance のみ)。ON なら攻略対象の立ち絵を中央に1枚だけ置き、
   * 手番の画像は背景(現在地変化時のみ)と攻略対象だけを生成する
   */
  companion_mode: boolean;
  /** 対面会話モードで描く 3D モデル(VRM)の登録 ID と配信 URL。未設定は null */
  companion_avatar_id?: string | null;
  companion_avatar_url?: string | null;
  /** 持ち物システム(全プリセット)。既定 OFF。作品シナリオでは常に false */
  inventory_enabled: boolean;
  /** 持ち物 ON のときだけ配信される所持品と履歴。OFF は null */
  inventory?: AdventureInventory | null;
  /** 持ち物 ON のときだけ。NPC ごとの境界侵害の記録 */
  npc_states?: Record<string, AdventureNpcState> | null;
  /** 改変の代償(全プリセット)。既定 OFF。作品シナリオでは常に false */
  reality_cost_enabled: boolean;
  /** 改変の代償の一覧(解決済みを含む)。一度も ON にしていない run は null */
  reality_costs?: AdventureRealityCost[] | null;
  turns: AdventureTurn[];
  created_at: string | null;
  updated_at: string | null;
  /** OpenRouter利用時のRun作成応答のみ。作成で発生したAPI料金(USD) */
  cost_usd?: number;
}

export interface AdventureTemplate {
  id: string;
  preset: AdventurePreset;
  title: string;
  synopsis: string;
  setting: string;
  objective: string;
  constraints: string[];
  max_turns: number;
  content_rating: "mature";
}

export interface AdventureSetupRequest {
  /** 開始セッション。Prompt Expander エントリから開始する場合は省略可 */
  source_session_id?: string;
  source_history_id?: string;
  /** Prompt Expander のエントリから開始する。session と両方あればこちらが優先される */
  source_prompt_expander_entry_id?: string;
  /**
   * キャラクターメイクのキャラクターから開始する。最優先。romance では攻略対象、
   * それ以外では主人公本人になり、性格・口調も反映される
   */
  source_character_preset_id?: string;
  preset: AdventurePreset;
  /** 自動生成タイプのターン数。未指定なら15。作品シナリオ・リプレイでは無視される */
  scenario_max_turns?: number;
  /**
   * ユーザーが入力済みの舞台・ゴール・制約。空でない項目だけを送ると、
   * LLM はそれを下書きとして意味を保ったまま仕上げ、空欄を補完する
   */
  scenario_setting?: string;
  scenario_objective?: string;
  scenario_constraints?: string[];
  /** 対面会話モード(romance のみ)。ゴール文面を日数でなくターン数で書かせる */
  companion_mode?: boolean;
}

export interface AdventureSetup {
  setting: string;
  objective: string;
  constraints: string[];
  /** OpenRouter利用時のみ。この生成で発生したAPI料金(USD) */
  cost_usd?: number;
}

export interface AdventureCreateRequest extends AdventureSetupRequest {
  custom_setup: string;
  scenario_setting: string;
  scenario_objective: string;
  scenario_constraints: string[];
  scenario_template_id?: string;
  replay_run_id?: string;
  /** 既定false。ON時のみ開始画像を精密参照に使う */
  use_precise_reference?: boolean;
  /** 既定false。ON時のみ合成シーンも生成する */
  enable_composite_scene?: boolean;
  /** 設定画面の「服の重なりを考慮」をそのまま引き継ぐ */
  respect_clothing_layers?: boolean;
  /** 未指定なら second_person（従来どおりの語り口） */
  narration_voice?: AdventureNarrationVoice;
  /** first_person のときだけ使う。未指定なら「僕」 */
  narration_pronoun?: string;
  /** 主人公のセリフの口調。未指定なら polite（丁寧語） */
  player_speech_style?: AdventureSpeechStyle;
  /** custom のときだけ使う自由入力 */
  player_speech_custom?: string;
  /** romance の主人公テンプレートキャラクター。未指定なら既定(char1) */
  romance_player_character_id?: string;
  /** romance の主人公を特定セッション時点の変身状態にする場合に指定 */
  romance_player_session_id?: string;
  romance_player_history_id?: string;
  /** romance の主人公を Prompt Expander エントリの姿にする場合に指定 */
  romance_player_prompt_expander_entry_id?: string;
  /** romance の主人公をキャラクターメイクのキャラクター本人にする場合に指定 */
  romance_player_character_preset_id?: string;
  /** romance の主人公の呼び名(攻略対象がセリフで呼ぶ名前)。空ならキャラクター名 */
  romance_player_name?: string;
  /** romance の攻略対象の口調。空なら人物像からLLMが決める */
  romance_partner_speech_style?: string;
  /** この run 専用の NovelAI 画像モデル。未指定ならグローバル設定に従う */
  image_model?: string;
  /** 対面会話モード(romance のみ)。既定 false */
  companion_mode?: boolean;
  /** 対面会話モードで攻略対象の立ち絵の代わりに描く 3D モデル(VRM)の登録 ID */
  companion_avatar_id?: string;
  /** 持ち物システム(全プリセット)。既定 false。作品シナリオでは無視される */
  inventory_enabled?: boolean;
  /** 改変の代償(全プリセット)。既定 false。作品シナリオでは無視される */
  reality_cost_enabled?: boolean;
}

export interface AdventureSettingsUpdateRequest {
  use_precise_reference: boolean;
  enable_composite_scene: boolean;
  /** 未指定なら run 側の既存値を維持する */
  respect_clothing_layers?: boolean;
  /** 未指定なら run 側の既存値を維持する。次の手番から反映される */
  player_speech_style?: AdventureSpeechStyle;
  player_speech_custom?: string;
  /** romance 以外の run では無視される */
  partner_speech_style?: string;
  /** "default" で上書き解除、モデル名で run 単位の上書き。未指定なら維持 */
  image_model?: string;
  /** 対面会話モード。未指定なら維持(romance 以外では無視される) */
  companion_mode?: boolean;
  /** 3D モデル。"none" で解除、登録 ID で設定。未指定なら既存値を維持 */
  companion_avatar_id?: string;
  /** 持ち物システム。未指定なら維持(作品シナリオでは無視される) */
  inventory_enabled?: boolean;
  /** 改変の代償。未指定なら維持(作品シナリオでは無視される) */
  reality_cost_enabled?: boolean;
}

export interface AdventureStreamEvent {
  type:
    | "status"
    | "narrative_chunk"
    | "narrative_done"
    | "turn"
    | "image"
    | "portrait_image"
    | "partner_image"
    | "background_image"
    | "images_pending"
    | "cost"
    | "complete"
    | "error";
  data: Record<string, unknown>;
}

function withApiBase(url: string | null): string | null {
  if (!url) return null;
  return url.startsWith("/") ? `${API_BASE}${url}` : url;
}

function normalizeRun(run: AdventureRun): AdventureRun {
  return {
    ...run,
    use_precise_reference: Boolean(run.use_precise_reference),
    enable_composite_scene: Boolean(run.enable_composite_scene),
    respect_clothing_layers: Boolean(run.respect_clothing_layers),
    companion_mode: Boolean(run.companion_mode),
    companion_avatar_id: run.companion_avatar_id ?? null,
    companion_avatar_url: withApiBase(run.companion_avatar_url ?? null),
    inventory_enabled: Boolean(run.inventory_enabled),
    inventory: run.inventory ?? null,
    npc_states: run.npc_states ?? null,
    reality_cost_enabled: Boolean(run.reality_cost_enabled),
    reality_costs: run.reality_costs ?? null,
    image_model_override: run.image_model_override ?? null,
    // 旧runやモック応答にキーが無くても表示側が undefined を掴まないようにする
    narration_voice: run.narration_voice ?? "second_person",
    narration_pronoun: run.narration_pronoun || "僕",
    player_speech_style: run.player_speech_style ?? "polite",
    player_speech_custom: run.player_speech_custom ?? "",
    bgm: run.bgm ?? null,
    bgm_reason: run.bgm_reason ?? null,
    opening_bgm: run.opening_bgm ?? null,
    opening_bgm_reason: run.opening_bgm_reason ?? null,
    sim: run.sim ?? null,
    opening_sim: run.opening_sim ?? null,
    partner_portrait_url: withApiBase(run.partner_portrait_url ?? null),
    opening_partner_portrait_url: withApiBase(
      run.opening_partner_portrait_url ?? null,
    ),
    current_image_url: withApiBase(run.current_image_url) ?? "",
    opening_image_url:
      withApiBase(run.opening_image_url) ??
      withApiBase(run.current_image_url) ??
      "",
    background_image_url: withApiBase(run.background_image_url),
    portrait_image_url: withApiBase(run.portrait_image_url),
    opening_portrait_url:
      withApiBase(run.opening_portrait_url) ??
      withApiBase(run.portrait_image_url),
    turns: (run.turns ?? []).map((turn) => ({
      ...turn,
      image_url: withApiBase(turn.image_url),
      portrait_image_url: withApiBase(turn.portrait_image_url),
      partner_portrait_url: withApiBase(turn.partner_portrait_url ?? null),
      background_image_url: withApiBase(turn.background_image_url ?? null),
    })),
  };
}

export async function fetchAdventureBgmCatalog(): Promise<AdventureBgmCatalog> {
  const payload = await requestJson<AdventureBgmCatalog>(
    `${API_BASE}/adventure/bgm`,
  );
  return {
    default_key: payload.default_key,
    tracks: payload.tracks.map((track) => ({
      ...track,
      url: withApiBase(track.url) ?? track.url,
    })),
  };
}

export async function fetchAdventureTemplates(): Promise<AdventureTemplate[]> {
  const payload = await requestJson<{ templates: AdventureTemplate[] }>(
    `${API_BASE}/adventure/templates`,
  );
  return payload.templates;
}

export async function fetchAdventureRuns(): Promise<AdventureRun[]> {
  const payload = await requestJson<{ runs: AdventureRun[] }>(
    `${API_BASE}/adventure/runs`,
  );
  return payload.runs.map(normalizeRun);
}

export async function fetchAdventureRun(runId: string): Promise<AdventureRun> {
  return normalizeRun(
    await requestJson<AdventureRun>(`${API_BASE}/adventure/runs/${runId}`),
  );
}

/**
 * 遊んだ run の作成時の設定。新規作成フォームへ写すために使う。
 * 開始素材は1種類だけ値が入り、残りは null。romance_* は恋愛シミュレーションのときだけ入る。
 */
export interface AdventureRunSetup {
  run_id: string;
  title: string;
  preset: AdventurePreset;
  scenario_template_id: string | null;
  setting: string;
  objective: string;
  constraints: string[];
  max_turns: number;
  /** 恋愛シミュレーションの日数(開幕時点)。恋愛以外と対面会話モードは null になりうる */
  total_days: number | null;
  companion_mode: boolean;
  source_session_id: string | null;
  source_history_id: string | null;
  source_prompt_expander_entry_id: string | null;
  source_character_preset_id: string | null;
  narration_voice: AdventureNarrationVoice;
  narration_pronoun: string;
  player_speech_style: AdventureSpeechStyle;
  player_speech_custom: string;
  partner_speech_style: string;
  romance_player_character_id: string | null;
  romance_player_session_id: string | null;
  romance_player_history_id: string | null;
  romance_player_prompt_expander_entry_id: string | null;
  romance_player_character_preset_id: string | null;
  romance_player_name: string;
}

export async function fetchAdventureRunSetup(
  runId: string,
): Promise<AdventureRunSetup> {
  return requestJson<AdventureRunSetup>(
    `${API_BASE}/adventure/runs/${runId}/setup`,
  );
}

export async function generateAdventureSetup(
  request: AdventureSetupRequest,
): Promise<AdventureSetup> {
  return requestJson<AdventureSetup>(`${API_BASE}/adventure/setup/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
}

export async function createAdventureRun(
  request: AdventureCreateRequest,
): Promise<AdventureRun> {
  return normalizeRun(
    await requestJson<AdventureRun>(`${API_BASE}/adventure/runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    }),
  );
}

export async function deleteAdventureRun(runId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/adventure/runs/${runId}`, {
    method: "DELETE",
  });
  if (!response.ok) throw await apiErrorFromResponse(response);
}

/** 操作(ターン送信・ギフト・属性付与など)を受け付ける状態か。
 * 進行中に加え、終了後でもエピローグ移行済みなら操作できる */
export function canActOnRun(
  run: Pick<AdventureRun, "status" | "epilogue"> | null | undefined,
): boolean {
  if (!run) return false;
  return run.status === "active" || Boolean(run.epilogue);
}

/** 指定手番の完了時点まで巻き戻す(それ以降のターンは削除される) */
export async function rewindAdventureRun(
  runId: string,
  turnNumber: number,
): Promise<AdventureRun> {
  const run = await requestJson<AdventureRun>(
    `${API_BASE}/adventure/runs/${runId}/rewind`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turn_number: turnNumber }),
    },
  );
  return normalizeRun(run);
}

/** 生成待ちの開幕を作って物語を始める(恋愛シミュレーションの 2 回目の操作) */
export async function startAdventureOpening(
  runId: string,
): Promise<AdventureRun> {
  const run = await requestJson<AdventureRun>(
    `${API_BASE}/adventure/runs/${runId}/opening`,
    { method: "POST" },
  );
  return normalizeRun(run);
}

/** 終了済み run をエピローグ(継続プレイ)へ移行する */
export async function startAdventureEpilogue(
  runId: string,
): Promise<AdventureRun> {
  const run = await requestJson<AdventureRun>(
    `${API_BASE}/adventure/runs/${runId}/epilogue`,
    { method: "POST" },
  );
  return normalizeRun(run);
}

async function readSse(
  response: Response,
  onEvent: (event: AdventureStreamEvent) => void,
): Promise<void> {
  if (!response.ok || !response.body) {
    throw new Error(response.statusText || "Streaming request failed");
  }
  for await (const { event, data } of readSseEvents(response.body)) {
    if (event === "message") continue;
    const parsed = JSON.parse(data) as Record<string, unknown>;
    onEvent({ type: event as AdventureStreamEvent["type"], data: parsed });
  }
}

export async function streamAdventureTurn(
  runId: string,
  body: {
    client_turn_id: string;
    user_input: string;
    input_kind: AdventureInputKind;
    /** romance のプレゼント贈呈時のみ指定する */
    gift_id?: string;
    /** 持ち物パネルの行動(input_kind=item_action のとき) */
    item_action?: AdventureItemAction;
    /** false のとき主人公の立ち絵の毎ターン生成を省略する(精密参照OFFかつ非合成モードのみ有効) */
    generate_portrait?: boolean;
    /** false のとき攻略対象(romance)の立ち絵の毎ターン生成を省略する。条件は同上 */
    generate_partner_portrait?: boolean;
    /** false のとき新しい手掛かり(romanceではヒント)を抽出しない。判定処理自体は走るため時間短縮はわずか */
    generate_clues?: boolean;
  },
  onEvent: (event: AdventureStreamEvent) => void,
): Promise<void> {
  const response = await fetch(
    `${API_BASE}/adventure/runs/${runId}/turns/stream`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  await readSse(response, onEvent);
}

export async function streamAdventureImage(
  runId: string,
  options: AdventureImageRegenerateOptions | null,
  onEvent: (event: AdventureStreamEvent) => void,
): Promise<void> {
  const response = await fetch(
    `${API_BASE}/adventure/runs/${runId}/image/stream`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(options ?? { redraw_from_reference: true }),
    },
  );
  await readSse(response, onEvent);
}

export interface AdventureChoicesResult {
  choices: AdventureChoice[];
  /** OpenRouter利用時のみ。この再生成で発生したAPI料金(USD) */
  cost_usd?: number;
}

export async function regenerateAdventureChoices(
  runId: string,
): Promise<AdventureChoicesResult> {
  return requestJson<AdventureChoicesResult>(
    `${API_BASE}/adventure/runs/${runId}/choices/regenerate`,
    { method: "POST" },
  );
}

export async function updateAdventureRunSettings(
  runId: string,
  request: AdventureSettingsUpdateRequest,
): Promise<AdventureRun> {
  return normalizeRun(
    await requestJson<AdventureRun>(
      `${API_BASE}/adventure/runs/${runId}/settings`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      },
    ),
  );
}

/** LLM1回分のプロンプト。user は実際に送られる文字列そのもの */
export interface AdventurePromptPair {
  system: string;
  user: string;
  /** ビジュアル呼び出しのみ。本文は生成後に決まるため占位文字列が入る */
  narrative_is_placeholder?: boolean;
}

export interface AdventureImagePromptPreview {
  scene_prompt: string;
  player_prompt: string;
  npc_prompts: string[];
  portrait_prompt: string;
  negative_prompt: string;
  nsfw_mode: boolean;
  use_precise_reference: boolean;
  /** 生成に使われる画像プロバイダー。非NovelAIでは scene_prompt が畳み込み済み */
  image_provider?: string;
}

export interface AdventurePromptPreview {
  /** 「現実改変：〜」検出で昇格した後の種別 */
  input_kind: AdventureInputKind;
  narrative: AdventurePromptPair;
  resolution: AdventurePromptPair;
  visual: AdventurePromptPair;
  /** 場面タグが未生成の run では null */
  image: AdventureImagePromptPreview | null;
}

/**
 * 次の手番で送られるプロンプトを、LLMを呼ばずに組み立てて取得する。
 * ENABLE_PROMPT_PREVIEW が有効なときだけ使える。
 */
export async function previewAdventurePrompts(
  runId: string,
  request: { user_input: string; input_kind: AdventureInputKind },
): Promise<AdventurePromptPreview> {
  return requestJson<AdventurePromptPreview>(
    `${API_BASE}/adventure/runs/${runId}/preview-prompt`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

/**
 * 付与済みの現実改変ルールを丸ごと置き換える。手番は消費しない。
 * 追加・編集・削除・並べ替えをこの1本で賄う(ルールにIDが無いため)。
 */
export async function updateAdventureRealityRules(
  runId: string,
  rules: string[],
): Promise<AdventureRun> {
  return normalizeRun(
    await requestJson<AdventureRun>(
      `${API_BASE}/adventure/runs/${runId}/reality-rules`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rules }),
      },
    ),
  );
}

/** romance の代償(請求)を所持金から支払う。手番は消費しない */
export async function payAdventureRealityCost(
  runId: string,
  costId: string,
): Promise<AdventureRun> {
  return normalizeRun(
    await requestJson<AdventureRun>(
      `${API_BASE}/adventure/runs/${runId}/reality-costs/${encodeURIComponent(costId)}/pay`,
      { method: "POST" },
    ),
  );
}

export function normalizeAdventureImageUrl(url: unknown): string | null {
  return typeof url === "string" ? withApiBase(url) : null;
}
