import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import {
  type AdventureCreateRequest,
  type AdventureImageRegenerateOptions,
  type AdventureInputKind,
  type AdventurePendingImageStep,
  type AdventureRun,
  type AdventureSettingsUpdateRequest,
  type AdventureSetup,
  type AdventureSetupRequest,
  type AdventureTemplate,
  type AdventureTurn,
  type AdventureTurnOptions,
  canActOnRun,
  createAdventureRun,
  deleteAdventureRun,
  fetchAdventureRun,
  fetchAdventureRuns,
  fetchAdventureTemplates,
  generateAdventureSetup,
  normalizeAdventureImageUrl,
  payAdventureRealityCost,
  regenerateAdventureChoices,
  rewindAdventureRun,
  startAdventureEpilogue,
  startAdventureOpening,
  streamAdventureImage,
  streamAdventureTurn,
  updateAdventureRealityRules,
  updateAdventureRunSettings,
} from "../apis/adventure";
import {
  type AvatarModel,
  avatarModelFileUrl,
  listAvatarModels,
} from "../apis/avatars";
import {
  isV5ImageModel,
  preciseReferenceFormat,
  V5_USAGE_WARN_SUPPRESSED_KEY,
} from "../constants/novelaiImageModels";
import { estimateAdventureImageMax } from "../utils/adventureImageEstimate";
import {
  clearLastAdventureRunId,
  readLastAdventureRunId,
  saveLastAdventureRunId,
} from "../utils/adventureLastRun";
import { drawingNeedsClick } from "../utils/imageGenerationPolicy";
import {
  readStorage,
  readStorageFlag,
  writeStorageFlag,
} from "../utils/storage";
import { useNotification } from "./NotificationContext";
import { useSettings } from "./SettingsContext";

/** scene_read は、場面を読み取ってから 1 枚描く「絵を描く」の 1 回目(画面側だけの値) */
export type AdventurePhase =
  | "narrative"
  | "clue_check"
  | "image_generation"
  | "scene_read";

// 立ち絵を毎ターン描くかのブラウザ単位設定(主人公/攻略対象で個別)。
// トグルUIは AdventureScreen 側にあり、送信経路(選択肢・自由入力・ギフト・
// 属性付与)が分散しても漏れないよう submitTurn で一元的にリクエストへ反映する
export const DRAW_PORTRAIT_STORAGE_KEY = "adventure_draw_portrait_every_turn";
export const DRAW_PARTNER_STORAGE_KEY = "adventure_draw_partner_every_turn";

// 精密参照ONの画像生成(run開始・romanceのターン送信)はAnlasを消費するため、
// 実行前に確認ダイアログを挟む。抑止はブラウザセッション単位(sessionStorage)
export const ANLAS_WARN_SUPPRESSED_KEY = "adventure_anlas_warn_suppressed";

// V5 利用上限使い切り後の生成はAnlasを消費するため警告する。
// 抑止キーは通常ゲーム側 / Prompt Expander と共有(ブラウザセッション単位)。
// 定数本体は constants/novelaiImageModels.ts にあり、互換のため再エクスポートする
export { V5_USAGE_WARN_SUPPRESSED_KEY };

function readDrawEveryTurn(storageKey: string): boolean {
  return readStorage("local", storageKey) !== "false";
}

export function readDrawPortraitEveryTurn(): boolean {
  return readDrawEveryTurn(DRAW_PORTRAIT_STORAGE_KEY);
}

export function readDrawPartnerEveryTurn(): boolean {
  return readDrawEveryTurn(DRAW_PARTNER_STORAGE_KEY);
}

// 攻略対象(partner)は romance で主人公の次に描かれる工程。捨てると進捗バーが
// 主人公工程に張り付き、対面会話モード(主人公工程なし)では 0% のままになる
export type AdventureImageStep = "portrait" | "partner" | "composite";

export interface AdventurePhaseStep {
  step: AdventureImageStep;
  index: number;
  count: number;
}

interface AdventureContextValue {
  runs: AdventureRun[];
  templates: AdventureTemplate[];
  activeRun: AdventureRun | null;
  loading: boolean;
  setupGenerating: boolean;
  streaming: boolean;
  phase: AdventurePhase | null;
  phaseStep: AdventurePhaseStep | null;
  pendingUserInput: string | null;
  /** 手番ストリームの本文(narrative_done)が確定したか。ストリーム終了で false に戻る */
  narrativeSettled: boolean;
  error: string | null;
  loadRuns: () => Promise<void>;
  loadTemplates: () => Promise<void>;
  /** 直前に開いた/作成した run の ID（localStorage に永続化。削除・消失時は null） */
  lastRunId: string | null;
  loadRun: (runId: string) => Promise<void>;
  generateSetup: (request: AdventureSetupRequest) => Promise<AdventureSetup>;
  createRun: (request: AdventureCreateRequest) => Promise<AdventureRun>;
  removeRun: (runId: string) => Promise<void>;
  /**
   * 手番を送る。まとめて生成する前の確認(NanoGPT)でやめたときだけ false を返す
   * (自由入力を入力欄へ戻すのに使う)
   */
  submitTurn: (
    input: string,
    inputKind: AdventureInputKind,
    options?: AdventureTurnOptions,
  ) => Promise<boolean>;
  /** Anlas確認ダイアログ待ちのターン送信(romanceで精密参照ON時のみ) */
  pendingAnlasTurn: AdventurePendingConfirm | null;
  confirmPendingAnlasTurn: (suppressUntilBrowserClose: boolean) => void;
  cancelPendingAnlasTurn: () => void;
  /** V5利用上限使い切り警告の確認待ちターン送信 */
  pendingUsageWarnTurn: AdventurePendingConfirm | null;
  confirmPendingUsageWarnTurn: (suppressUntilBrowserClose: boolean) => void;
  cancelPendingUsageWarnTurn: () => void;
  regenerateImage: (options?: AdventureImageRegenerateOptions) => Promise<void>;
  /**
   * NovelAI で手番・開幕に残した絵を 1 枚描く(押した操作 1 回につき 1 枚)。
   * V5 の利用上限・精密参照の Anlas 確認は、手番の送信ではなくここで挟む
   */
  drawNextImage: () => void;
  regenerateChoices: () => Promise<void>;
  /** 指定手番の完了時点まで巻き戻す(以降のターンは削除) */
  rewindRun: (turnNumber: number) => Promise<void>;
  /** 終了済み run をエピローグ(継続プレイ)へ移行する */
  startEpilogue: () => Promise<void>;
  /**
   * 生成待ちの開幕を作って物語を始める(恋愛シミュレーションの 2 回目の操作)。
   * 失敗したときは待ちを残し、押し直しでもう一度作る
   */
  startOpening: () => Promise<void>;
  updateSettings: (settings: AdventureSettingsUpdateRequest) => Promise<void>;
  /** 付与済みの現実改変ルールを丸ごと置き換える(手番は消費しない) */
  updateRealityRules: (rules: string[]) => Promise<void>;
  /** romance の代償(請求)を所持金から支払う(手番は消費しない) */
  payRealityCost: (costId: string) => Promise<void>;
  clearError: () => void;
  /** 登録済みの 3D モデル(VRM)。セットアップと⚙ポップオーバーの選択肢 */
  avatarModels: AvatarModel[];
  refreshAvatarModels: () => Promise<void>;
  /**
   * 対面会話モードの 3D モデルの読込に失敗したか。true の間は立ち絵へ戻し、
   * 手番の攻略対象立ち絵も従来どおり生成する。run 切替でリセット
   */
  companionAvatarFailed: boolean;
  setCompanionAvatarFailed: (failed: boolean) => void;
  /**
   * 表示中の run の実効モデル(run 単位の上書きを含む)で精密参照が使えるか。
   * NovelAI 以外のプロバイダーと V5 節約モードでは false
   */
  activeRunPreciseReferenceAvailable: boolean;
}

/**
 * Anlas・V5 利用上限の確認を待っている操作。drawStep があれば手番の送信ではなく、
 * NovelAI で残した絵を 1 枚描く確認(input・inputKind は使わない)
 */
export interface AdventurePendingConfirm {
  input: string;
  inputKind: AdventureInputKind;
  options?: AdventureTurnOptions;
  drawStep?: AdventurePendingImageStep;
  /**
   * 描く絵のタグがまだ無い(場面を読み取ってから描く 1 回目)。
   * 最初に描く絵が決まっていないので、drawStep は仮の値
   */
  drawUnread?: boolean;
}

/**
 * 確認待ちの操作が精密参照を使いうるか。背景は参照を使わないが、タグがまだ無い絵は
 * 場面を読み取るまで最初に描く絵が決まらないので、使うものとして扱う
 */
function drawMayUseReference(pending: AdventurePendingConfirm): boolean {
  return pending.drawStep !== "background" || Boolean(pending.drawUnread);
}

const AdventureContext = createContext<AdventureContextValue | null>(null);
const AdventureStreamingNarrativeContext = createContext<string>("");

function parsePhaseStep(
  data: Record<string, unknown>,
): AdventurePhaseStep | null {
  const step = data.step;
  if (step !== "portrait" && step !== "partner" && step !== "composite") {
    return null;
  }
  return {
    step,
    index: Number(data.step_index ?? 1),
    count: Number(data.step_count ?? 1),
  };
}

const PENDING_IMAGE_STEPS: readonly AdventurePendingImageStep[] = [
  "background",
  "portrait",
  "partner",
  "composite",
];

function parsePendingImageSteps(value: unknown): AdventurePendingImageStep[] {
  if (!Array.isArray(value)) return [];
  return value.filter((step): step is AdventurePendingImageStep =>
    PENDING_IMAGE_STEPS.includes(step as AdventurePendingImageStep),
  );
}

export function AdventureProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const { showNotification } = useNotification();
  // API料金(OpenRouter)の累計加算と、Anlas確認のプロバイダー判定に使う
  const {
    state: settingsState,
    addTotalCost,
    effectiveNovelaiImageModel,
    nanogpt,
  } = useSettings();
  const imageProvider = settingsState.imageProvider;
  const confirmImageBatch = nanogpt.confirmImageBatch;
  // NovelAI は生成ごとに人の操作が要るため、手番では描かず「描く」で 1 枚ずつ描く。
  // 画像が NovelAI 以外でも、絵のタグづくりが NovelAI の文章へ向く構成では同じ
  const drawImagesOnClick = drawingNeedsClick(settingsState);
  const anlasUsage = settingsState.anlasBalance?.usage ?? null;
  const [runs, setRuns] = useState<AdventureRun[]>([]);
  const [templates, setTemplates] = useState<AdventureTemplate[]>([]);
  const [activeRun, setActiveRun] = useState<AdventureRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [setupGenerating, setSetupGenerating] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [phase, setPhase] = useState<AdventurePhase | null>(null);
  const [phaseStep, setPhaseStep] = useState<AdventurePhaseStep | null>(null);
  const [streamingNarrative, setStreamingNarrative] = useState("");
  const [pendingUserInput, setPendingUserInput] = useState<string | null>(null);
  const [narrativeSettled, setNarrativeSettled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // 直前に開いた/作成した run。Hub の再開バナーと SideMenu の導線が参照する
  const [lastRunId, setLastRunId] = useState<string | null>(() =>
    readLastAdventureRunId(),
  );

  const loadRuns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setRuns(await fetchAdventureRuns());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadTemplates = useCallback(async () => {
    setError(null);
    try {
      setTemplates(await fetchAdventureTemplates());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, []);

  const loadRun = useCallback(async (runId: string) => {
    setLoading(true);
    setError(null);
    try {
      setActiveRun(await fetchAdventureRun(runId));
      // 開いた run を「直前のシナリオ」として覚える
      saveLastAdventureRunId(runId);
      setLastRunId(runId);
    } catch (caught) {
      // 削除済み等で開けない run を指し続けないよう、一致する保存 ID は消す
      clearLastAdventureRunId(runId);
      setLastRunId((current) => (current === runId ? null : current));
      setError(caught instanceof Error ? caught.message : String(caught));
      throw caught;
    } finally {
      setLoading(false);
    }
  }, []);

  const generateSetup = useCallback(
    async (request: AdventureSetupRequest) => {
      setSetupGenerating(true);
      setError(null);
      try {
        const setup = await generateAdventureSetup(request);
        if (setup.cost_usd) {
          addTotalCost(setup.cost_usd);
        }
        return setup;
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      } finally {
        setSetupGenerating(false);
      }
    },
    [addTotalCost],
  );

  const createRun = useCallback(
    async (request: AdventureCreateRequest) => {
      setLoading(true);
      setError(null);
      try {
        const created = await createAdventureRun(request);
        if (created.cost_usd) {
          addTotalCost(created.cost_usd);
        }
        setActiveRun(created);
        setRuns((current) => [created, ...current]);
        saveLastAdventureRunId(created.id);
        setLastRunId(created.id);
        return created;
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      } finally {
        setLoading(false);
      }
    },
    [addTotalCost],
  );

  const removeRun = useCallback(async (runId: string) => {
    setError(null);
    try {
      await deleteAdventureRun(runId);
      setRuns((current) => current.filter((run) => run.id !== runId));
      setActiveRun((current) => (current?.id === runId ? null : current));
      clearLastAdventureRunId(runId);
      setLastRunId((current) => (current === runId ? null : current));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      throw caught;
    }
  }, []);

  const [pendingAnlasTurn, setPendingAnlasTurn] =
    useState<AdventurePendingConfirm | null>(null);
  const [pendingUsageWarnTurn, setPendingUsageWarnTurn] =
    useState<AdventurePendingConfirm | null>(null);

  const [avatarModels, setAvatarModels] = useState<AvatarModel[]>([]);
  const [companionAvatarFailed, setCompanionAvatarFailed] = useState(false);

  const refreshAvatarModels = useCallback(async () => {
    try {
      setAvatarModels(await listAvatarModels());
    } catch (caught) {
      // 一覧が取れなくてもプレイは続けられる(選択肢が空になるだけ)
      console.warn("3Dモデル一覧の取得に失敗しました", caught);
    }
  }, []);

  useEffect(() => {
    void refreshAvatarModels();
  }, [refreshAvatarModels]);

  // 確認待ちの送信を別の run へ持ち越さない
  // biome-ignore lint/correctness/useExhaustiveDependencies: activeRun.id の変化を検知して保留をクリアするための依存
  useEffect(() => {
    setPendingAnlasTurn(null);
    setPendingUsageWarnTurn(null);
  }, [activeRun?.id]);

  // 3D モデルの読込失敗は run の切替と割り当ての変更(手動・着替え)でやり直す
  // biome-ignore lint/correctness/useExhaustiveDependencies: run と割り当ての変化を検知して失敗状態を戻すための依存
  useEffect(() => {
    setCompanionAvatarFailed(false);
  }, [activeRun?.id, activeRun?.companion_avatar_id]);

  /** この手番で立ち絵を描くか(主人公・攻略対象)。手番の送信と枚数の見積もりで共用する */
  const turnPortraitFlags = useCallback(
    (run: AdventureRun) => {
      // 対面会話モードで 3D モデルを表示中は攻略対象の立ち絵を描き直さない
      // (開幕分はフォールバック用に残る)。読込失敗中は従来どおり描く
      const avatarActive =
        run.preset === "romance" &&
        run.companion_mode &&
        Boolean(run.companion_avatar_id) &&
        !companionAvatarFailed;
      return {
        // 立ち絵の毎ターン生成OFFは、合成モード・精密参照の有無に関わらず効く
        generatePortrait: readDrawPortraitEveryTurn(),
        generatePartnerPortrait: readDrawPartnerEveryTurn() && !avatarActive,
      };
    },
    [companionAvatarFailed],
  );

  const performSubmitTurn = useCallback(
    async (
      input: string,
      inputKind: AdventureInputKind,
      options?: AdventureTurnOptions,
    ) => {
      if (!activeRun || streaming) return;
      const runId = activeRun.id;
      const { generatePortrait, generatePartnerPortrait } =
        turnPortraitFlags(activeRun);
      setStreaming(true);
      setPhase("narrative");
      setPhaseStep(null);
      setStreamingNarrative("");
      setPendingUserInput(input);
      setNarrativeSettled(false);
      setError(null);
      try {
        await streamAdventureTurn(
          runId,
          {
            client_turn_id: crypto.randomUUID(),
            user_input: input,
            input_kind: inputKind,
            ...(options?.giftId ? { gift_id: options.giftId } : {}),
            ...(options?.itemAction ? { item_action: options.itemAction } : {}),
            ...(generatePortrait ? {} : { generate_portrait: false }),
            ...(generatePartnerPortrait
              ? {}
              : { generate_partner_portrait: false }),
          },
          (event) => {
            if (event.type === "status") {
              setPhase((event.data.phase as AdventurePhase) ?? null);
              setPhaseStep(parsePhaseStep(event.data));
            } else if (event.type === "narrative_chunk") {
              const chunk = String(event.data.chunk ?? "");
              if (chunk) {
                // narrative_done はstrip済み全文を送るため、蓄積が空の間だけ
                // 先頭空白を除去してストリーム表示との差分をなくす
                setStreamingNarrative((current) =>
                  current ? current + chunk : chunk.replace(/^\s+/, ""),
                );
              }
            } else if (event.type === "narrative_done") {
              setStreamingNarrative(String(event.data.narrative ?? ""));
              // turn 到着まで保持する(先読み読み上げ済みの判定に使う)
              setNarrativeSettled(true);
            } else if (event.type === "turn") {
              const turn = event.data as unknown as AdventureTurn;
              setStreamingNarrative("");
              setPendingUserInput(null);
              setActiveRun((current) =>
                current
                  ? {
                      ...current,
                      turns: [...current.turns, turn],
                      choices: turn.choices,
                      turn_count: turn.turn_number,
                      remaining_turns:
                        turn.remaining_turns ?? current.remaining_turns,
                      clues: turn.clues ?? current.clues,
                      completed_milestones:
                        turn.completed_milestones ??
                        current.completed_milestones,
                      visual_state: turn.visual_state ?? current.visual_state,
                      status: turn.run_status ?? current.status,
                      ending_title: turn.ending_title ?? current.ending_title,
                      ending_summary:
                        turn.ending_summary ?? current.ending_summary,
                      // romance の好感度ゲージはターン確定と同時に動かす。
                      // 最終整合はストリーム後の run 全再取得が担う
                      sim: turn.sim ?? current.sim,
                      // 持ち物もターン確定と同時に更新する(OFF の run は undefined)
                      inventory: turn.inventory ?? current.inventory,
                      // 着替え(衣装差分の切替)は turn 到着と同時にモデルを差し替える。
                      // 未設定(null)は据え置き(解除は設定変更だけが行う)
                      ...(turn.companion_avatar_id &&
                      turn.companion_avatar_id !== current.companion_avatar_id
                        ? {
                            companion_avatar_id: turn.companion_avatar_id,
                            companion_avatar_url: avatarModelFileUrl(
                              turn.companion_avatar_id,
                            ),
                          }
                        : {}),
                    }
                  : current,
              );
            } else if (event.type === "image") {
              const imageUrl = normalizeAdventureImageUrl(event.data.image_url);
              if (imageUrl) {
                setActiveRun((current) =>
                  current
                    ? { ...current, current_image_url: imageUrl }
                    : current,
                );
              }
            } else if (event.type === "portrait_image") {
              const portraitUrl = normalizeAdventureImageUrl(
                event.data.image_url,
              );
              if (portraitUrl) {
                setActiveRun((current) =>
                  current
                    ? { ...current, portrait_image_url: portraitUrl }
                    : current,
                );
              }
            } else if (event.type === "partner_image") {
              // romance の攻略対象立ち絵(非合成モードのみ配信される)
              const partnerUrl = normalizeAdventureImageUrl(
                event.data.image_url,
              );
              if (partnerUrl) {
                setActiveRun((current) =>
                  current
                    ? { ...current, partner_portrait_url: partnerUrl }
                    : current,
                );
              }
            } else if (event.type === "images_pending") {
              // NovelAI: この手番の絵は描く操作を待っている(描く順)
              const steps = parsePendingImageSteps(event.data.steps);
              setActiveRun((current) =>
                current ? { ...current, pending_image_steps: steps } : current,
              );
            } else if (event.type === "background_image") {
              // romance は現在地・時間帯が変わると背景を作り直す
              const backgroundUrl = normalizeAdventureImageUrl(
                event.data.image_url,
              );
              if (backgroundUrl) {
                setActiveRun((current) =>
                  current
                    ? { ...current, background_image_url: backgroundUrl }
                    : current,
                );
              }
            } else if (event.type === "cost") {
              // OpenRouter利用時のみ配信される。累計はSettingsContextで共有
              const cost = Number(event.data.cost_usd);
              if (Number.isFinite(cost) && cost > 0) {
                addTotalCost(cost);
              }
            } else if (event.type === "error") {
              setError(
                String(event.data.message ?? "Adventure request failed"),
              );
            }
          },
        );
        setActiveRun(await fetchAdventureRun(runId));
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setStreaming(false);
        setPhase(null);
        setPhaseStep(null);
        setStreamingNarrative("");
        setPendingUserInput(null);
        setNarrativeSettled(false);
      }
    },
    [activeRun, streaming, addTotalCost, turnPortraitFlags],
  );

  // 送信経路(選択肢・自由入力・ギフト・属性付与)が分散しても漏れないよう、
  // run 単位のモデル上書きを含めた実効モデル。V5 判定と精密参照の可否に使う
  const activeRunImageModel =
    activeRun?.image_model_override ?? effectiveNovelaiImageModel;
  const activeRunPreciseReferenceAvailable =
    imageProvider === "novelai" &&
    preciseReferenceFormat(activeRunImageModel) !== null;

  const regenerateImage = useCallback(
    async (options?: AdventureImageRegenerateOptions) => {
      if (!activeRun || streaming) return;
      const drawsNext = options?.target === "next";
      // タグがまだ無い絵の 1 枚目は、場面の読み取りと描画が 1 つの工程として届く
      const readsScene = drawsNext && Boolean(activeRun.pending_images_unread);
      let drewImage = false;
      let failed = false;
      setStreaming(true);
      setPhase(readsScene ? "scene_read" : "image_generation");
      setPhaseStep(null);
      setError(null);
      try {
        await streamAdventureImage(activeRun.id, options ?? null, (event) => {
          if (
            event.type === "image" ||
            event.type === "portrait_image" ||
            event.type === "partner_image" ||
            event.type === "background_image"
          ) {
            drewImage = true;
          }
          if (event.type === "status") {
            if (!readsScene) {
              setPhase((event.data.phase as AdventurePhase) ?? null);
              setPhaseStep(parsePhaseStep(event.data));
            }
          } else if (event.type === "image") {
            const imageUrl = normalizeAdventureImageUrl(event.data.image_url);
            if (imageUrl) {
              setActiveRun((current) =>
                current
                  ? {
                      ...current,
                      current_image_url: imageUrl,
                      // タグを省略した再生成ではサーバが組み直すため、
                      // 手元のプロンプト表示は据え置く
                      current_image_prompt:
                        options?.scene_tags !== undefined &&
                        options.player_tags !== undefined
                          ? {
                              scene_tags: options.scene_tags,
                              player_tags: options.player_tags,
                              npc_tags: options.npc_tags ?? [],
                            }
                          : current.current_image_prompt,
                    }
                  : current,
              );
            }
          } else if (event.type === "portrait_image") {
            // target: "portrait" で立ち絵だけを作り直したとき。
            // 該当ターンの失敗表示も同時に解除する
            const portraitUrl = normalizeAdventureImageUrl(
              event.data.image_url,
            );
            const regeneratedTurnId = event.data.turn_id;
            if (portraitUrl) {
              setActiveRun((current) =>
                current
                  ? {
                      ...current,
                      portrait_image_url: portraitUrl,
                      turns: current.turns.map((turn) =>
                        turn.id === regeneratedTurnId
                          ? {
                              ...turn,
                              portrait_image_url: portraitUrl,
                              portrait_status: "completed",
                            }
                          : turn,
                      ),
                    }
                  : current,
              );
            }
          } else if (event.type === "partner_image") {
            // target: "partner" で攻略対象の立ち絵だけを作り直したとき(対面会話)
            const partnerUrl = normalizeAdventureImageUrl(event.data.image_url);
            const regeneratedTurnId = event.data.turn_id;
            if (partnerUrl) {
              setActiveRun((current) =>
                current
                  ? {
                      ...current,
                      partner_portrait_url: partnerUrl,
                      partner_portrait_status: "generated",
                      // 再取得しないため、据え置きの案内もここで消す
                      turns: current.turns.map((turn) =>
                        turn.id === regeneratedTurnId
                          ? {
                              ...turn,
                              partner_portrait_url: partnerUrl,
                              partner_portrait_status: "generated",
                            }
                          : turn,
                      ),
                    }
                  : current,
              );
            }
          } else if (event.type === "background_image") {
            // target: "next" で残した背景を描いたとき
            const backgroundUrl = normalizeAdventureImageUrl(
              event.data.image_url,
            );
            if (backgroundUrl) {
              setActiveRun((current) =>
                current
                  ? { ...current, background_image_url: backgroundUrl }
                  : current,
              );
            }
          } else if (event.type === "images_pending") {
            const steps = parsePendingImageSteps(event.data.steps);
            setActiveRun((current) =>
              current ? { ...current, pending_image_steps: steps } : current,
            );
          } else if (event.type === "cost") {
            const cost = Number(event.data.cost_usd);
            if (Number.isFinite(cost) && cost > 0) {
              addTotalCost(cost);
            }
          } else if (event.type === "error") {
            failed = true;
            setError(String(event.data.message ?? "Image generation failed"));
          }
        });
        if (drawsNext) {
          // 手番の記録(フレーム)と残りの段取りをサーバの値にそろえる
          setActiveRun(await fetchAdventureRun(activeRun.id));
          if (!drewImage && !failed) {
            // 場面を読み取った結果、描き直す絵が無かった
            showNotification("info", t("adventure.drawPending.nothingToDraw"));
          }
        }
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setStreaming(false);
        setPhase(null);
        setPhaseStep(null);
      }
    },
    [activeRun, streaming, addTotalCost, showNotification, t],
  );

  // Anlasを消費するのはNovelAIプロバイダーの精密参照だけ。
  // OpenRouter/セルフホストと、精密参照に非対応のモデル(V5 節約モード)では確認しない
  const needsPreciseReferenceConfirm = useCallback(
    () =>
      activeRunPreciseReferenceAvailable &&
      activeRun?.preset === "romance" &&
      activeRun.use_precise_reference &&
      !readStorageFlag("session", ANLAS_WARN_SUPPRESSED_KEY),
    [activeRun, activeRunPreciseReferenceAvailable],
  );

  // V5 利用上限を使い切った状態での生成はAnlasを消費するため警告する
  // (run 単位のモデル上書きを含めた実効モデルで V5 かを判定する)
  const needsUsageWarn = useCallback(
    () =>
      imageProvider === "novelai" &&
      isV5ImageModel(activeRunImageModel) &&
      anlasUsage != null &&
      (anlasUsage.percent <= 0 || anlasUsage.isNegative) &&
      !readStorageFlag("session", V5_USAGE_WARN_SUPPRESSED_KEY),
    [imageProvider, activeRunImageModel, anlasUsage],
  );

  // Anlas確認ガードもここで一元的に挟む
  const submitTurn = useCallback(
    async (
      input: string,
      inputKind: AdventureInputKind,
      options?: AdventureTurnOptions,
    ) => {
      if (!activeRun || streaming) return true;
      // 開幕がまだ無い間は手番を送らない(先に「物語を始める」)
      if (activeRun.opening_pending) return true;
      // NovelAI で 1 枚ずつ描くときは手番で絵を描かないので、確認は描く操作で出す
      if (!drawImagesOnClick) {
        if (needsUsageWarn()) {
          setPendingUsageWarnTurn({ input, inputKind, options });
          return true;
        }
        if (needsPreciseReferenceConfirm()) {
          setPendingAnlasTurn({ input, inputKind, options });
          return true;
        }
        // NanoGPT: 1 回の手番で絵を何枚も描くことがあるので、送る前に確かめる
        if (imageProvider === "nanogpt") {
          const flags = turnPortraitFlags(activeRun);
          const maxImages = estimateAdventureImageMax({
            kind: "turn",
            preset: activeRun.preset,
            enableCompositeScene: activeRun.enable_composite_scene,
            drawPortrait: flags.generatePortrait,
            drawPartner: flags.generatePartnerPortrait,
            companionMode: Boolean(activeRun.companion_mode),
          });
          if (!(await confirmImageBatch(maxImages, { upTo: true }))) {
            return false;
          }
        }
      }
      await performSubmitTurn(input, inputKind, options);
      return true;
    },
    [
      activeRun,
      streaming,
      performSubmitTurn,
      drawImagesOnClick,
      needsUsageWarn,
      needsPreciseReferenceConfirm,
      imageProvider,
      turnPortraitFlags,
      confirmImageBatch,
    ],
  );

  const drawNextImage = useCallback(() => {
    if (!activeRun || streaming) return;
    const step = activeRun.pending_image_steps?.[0];
    if (!step) return;
    const pending: AdventurePendingConfirm = {
      input: "",
      inputKind: "choice",
      drawStep: step,
      drawUnread: Boolean(activeRun.pending_images_unread),
    };
    if (needsUsageWarn()) {
      setPendingUsageWarnTurn(pending);
      return;
    }
    if (drawMayUseReference(pending) && needsPreciseReferenceConfirm()) {
      setPendingAnlasTurn(pending);
      return;
    }
    void regenerateImage({ redraw_from_reference: false, target: "next" });
  }, [
    activeRun,
    streaming,
    needsUsageWarn,
    needsPreciseReferenceConfirm,
    regenerateImage,
  ]);

  const confirmPendingAnlasTurn = useCallback(
    (suppressUntilBrowserClose: boolean) => {
      if (!pendingAnlasTurn) return;
      if (suppressUntilBrowserClose) {
        writeStorageFlag("session", ANLAS_WARN_SUPPRESSED_KEY, true);
      }
      const { input, inputKind, options, drawStep } = pendingAnlasTurn;
      setPendingAnlasTurn(null);
      if (drawStep) {
        void regenerateImage({ redraw_from_reference: false, target: "next" });
        return;
      }
      void performSubmitTurn(input, inputKind, options);
    },
    [pendingAnlasTurn, performSubmitTurn, regenerateImage],
  );

  const cancelPendingAnlasTurn = useCallback(() => {
    setPendingAnlasTurn(null);
  }, []);

  const confirmPendingUsageWarnTurn = useCallback(
    (suppressUntilBrowserClose: boolean) => {
      if (!pendingUsageWarnTurn) return;
      if (suppressUntilBrowserClose) {
        writeStorageFlag("session", V5_USAGE_WARN_SUPPRESSED_KEY, true);
      }
      const pending = pendingUsageWarnTurn;
      setPendingUsageWarnTurn(null);
      // 精密参照も使う手番(背景以外の絵)なら、続けて Anlas の確認へ進む
      if (drawMayUseReference(pending) && needsPreciseReferenceConfirm()) {
        setPendingAnlasTurn(pending);
        return;
      }
      if (pending.drawStep) {
        void regenerateImage({ redraw_from_reference: false, target: "next" });
        return;
      }
      void performSubmitTurn(pending.input, pending.inputKind, pending.options);
    },
    [
      pendingUsageWarnTurn,
      performSubmitTurn,
      needsPreciseReferenceConfirm,
      regenerateImage,
    ],
  );

  const cancelPendingUsageWarnTurn = useCallback(() => {
    setPendingUsageWarnTurn(null);
  }, []);

  const regenerateChoices = useCallback(async () => {
    if (!activeRun || streaming || !canActOnRun(activeRun)) return;
    const runId = activeRun.id;
    setStreaming(true);
    setPhase("clue_check");
    setError(null);
    try {
      const result = await regenerateAdventureChoices(runId);
      if (result.cost_usd) {
        addTotalCost(result.cost_usd);
      }
      setActiveRun((current) =>
        current && current.id === runId
          ? { ...current, choices: result.choices }
          : current,
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setStreaming(false);
      setPhase(null);
    }
  }, [activeRun, streaming, addTotalCost]);

  const updateSettings = useCallback(
    async (settings: AdventureSettingsUpdateRequest) => {
      if (!activeRun) return;
      const runId = activeRun.id;
      setError(null);
      try {
        const updated = await updateAdventureRunSettings(runId, settings);
        setActiveRun((current) =>
          current && current.id === runId
            ? { ...current, ...updated, turns: current.turns }
            : current,
        );
        setRuns((current) =>
          current.map((run) =>
            run.id === runId
              ? {
                  ...run,
                  use_precise_reference: updated.use_precise_reference,
                  enable_composite_scene: updated.enable_composite_scene,
                  respect_clothing_layers: updated.respect_clothing_layers,
                  companion_mode: updated.companion_mode,
                  companion_avatar_id: updated.companion_avatar_id,
                  companion_avatar_url: updated.companion_avatar_url,
                  image_model_override: updated.image_model_override,
                  player_speech_style: updated.player_speech_style,
                  player_speech_custom: updated.player_speech_custom,
                  sim: updated.sim,
                  inventory_enabled: updated.inventory_enabled,
                  reality_cost_enabled: updated.reality_cost_enabled,
                }
              : run,
          ),
        );
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      }
    },
    [activeRun],
  );

  const updateRealityRules = useCallback(
    async (rules: string[]) => {
      if (!activeRun) return;
      const runId = activeRun.id;
      setError(null);
      try {
        const updated = await updateAdventureRealityRules(runId, rules);
        // このエンドポイントが変えるのは reality_rules だけ。run 全体を
        // 差し込むと、ストリームで先に入った画像URL等を古い値へ巻き戻す
        setActiveRun((current) =>
          current && current.id === runId
            ? { ...current, reality_rules: updated.reality_rules ?? [] }
            : current,
        );
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      }
    },
    [activeRun],
  );

  const payRealityCost = useCallback(
    async (costId: string) => {
      if (!activeRun) return;
      const runId = activeRun.id;
      setError(null);
      try {
        const updated = await payAdventureRealityCost(runId, costId);
        // 支払いが変えるのは所持金と代償の一覧だけ。run 全体を差し込むと、
        // ストリームで先に入った画像URL等を古い値へ巻き戻す
        setActiveRun((current) =>
          current && current.id === runId
            ? {
                ...current,
                sim: updated.sim ?? current.sim,
                reality_costs: updated.reality_costs ?? null,
              }
            : current,
        );
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      }
    },
    [activeRun],
  );

  const rewindRun = useCallback(
    async (turnNumber: number) => {
      if (!activeRun || streaming) return;
      const runId = activeRun.id;
      setError(null);
      try {
        const updated = await rewindAdventureRun(runId, turnNumber);
        // turns 配列が縮むため部分マージせず丸ごと差し替える
        setActiveRun((current) =>
          current && current.id === runId ? updated : current,
        );
        setRuns((current) =>
          current.map((run) =>
            run.id === runId
              ? {
                  ...run,
                  status: updated.status,
                  turn_count: updated.turn_count,
                  remaining_turns: updated.remaining_turns,
                  updated_at: updated.updated_at,
                }
              : run,
          ),
        );
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        throw caught;
      }
    },
    [activeRun, streaming],
  );

  const startEpilogue = useCallback(async () => {
    if (!activeRun || streaming) return;
    const runId = activeRun.id;
    setError(null);
    try {
      const updated = await startAdventureEpilogue(runId);
      setActiveRun((current) =>
        current && current.id === runId ? updated : current,
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      throw caught;
    }
  }, [activeRun, streaming]);

  const startOpening = useCallback(async () => {
    if (!activeRun || streaming) return;
    const runId = activeRun.id;
    // NanoGPT: 開幕は背景と立ち絵をまとめて描くので、始める前に確かめる
    // (1 枚ずつ描く構成では開幕で描かない)
    if (imageProvider === "nanogpt" && !drawImagesOnClick) {
      const maxImages = estimateAdventureImageMax({
        kind: "opening",
        preset: activeRun.preset,
        enableCompositeScene: activeRun.enable_composite_scene,
        drawPortrait: true,
        drawPartner: true,
        companionMode: Boolean(activeRun.companion_mode),
      });
      if (!(await confirmImageBatch(maxImages, { upTo: true }))) return;
    }
    setStreaming(true);
    setPhase("narrative");
    setPhaseStep(null);
    setError(null);
    try {
      const started = await startAdventureOpening(runId);
      if (started.cost_usd) {
        addTotalCost(started.cost_usd);
      }
      setActiveRun((current) =>
        current && current.id === runId ? started : current,
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setStreaming(false);
      setPhase(null);
      setPhaseStep(null);
    }
  }, [
    activeRun,
    streaming,
    addTotalCost,
    imageProvider,
    drawImagesOnClick,
    confirmImageBatch,
  ]);

  const value = useMemo<AdventureContextValue>(
    () => ({
      runs,
      templates,
      activeRun,
      lastRunId,
      loading,
      setupGenerating,
      streaming,
      phase,
      phaseStep,
      pendingUserInput,
      narrativeSettled,
      error,
      loadRuns,
      loadTemplates,
      loadRun,
      generateSetup,
      createRun,
      removeRun,
      submitTurn,
      pendingAnlasTurn,
      confirmPendingAnlasTurn,
      cancelPendingAnlasTurn,
      pendingUsageWarnTurn,
      confirmPendingUsageWarnTurn,
      cancelPendingUsageWarnTurn,
      regenerateImage,
      drawNextImage,
      regenerateChoices,
      updateSettings,
      updateRealityRules,
      payRealityCost,
      rewindRun,
      startEpilogue,
      startOpening,
      clearError: () => setError(null),
      avatarModels,
      refreshAvatarModels,
      companionAvatarFailed,
      activeRunPreciseReferenceAvailable,
      setCompanionAvatarFailed,
    }),
    [
      runs,
      templates,
      activeRun,
      lastRunId,
      loading,
      setupGenerating,
      streaming,
      phase,
      phaseStep,
      pendingUserInput,
      narrativeSettled,
      error,
      loadRuns,
      loadTemplates,
      loadRun,
      generateSetup,
      createRun,
      removeRun,
      submitTurn,
      pendingAnlasTurn,
      confirmPendingAnlasTurn,
      cancelPendingAnlasTurn,
      pendingUsageWarnTurn,
      confirmPendingUsageWarnTurn,
      cancelPendingUsageWarnTurn,
      regenerateImage,
      drawNextImage,
      regenerateChoices,
      updateSettings,
      updateRealityRules,
      payRealityCost,
      rewindRun,
      startEpilogue,
      startOpening,
      avatarModels,
      refreshAvatarModels,
      companionAvatarFailed,
      activeRunPreciseReferenceAvailable,
    ],
  );

  return (
    <AdventureContext.Provider value={value}>
      <AdventureStreamingNarrativeContext.Provider value={streamingNarrative}>
        {children}
      </AdventureStreamingNarrativeContext.Provider>
    </AdventureContext.Provider>
  );
}

/**
 * ストリーミング中の本文。トークンごとに更新されるため本体の Context から分け、
 * 本文を表示しない消費者（モーダル・持ち物パネル等）が毎トークン再描画されないようにする
 */
export function useAdventureStreamingNarrative(): string {
  return useContext(AdventureStreamingNarrativeContext);
}

export function useAdventure(): AdventureContextValue {
  const context = useContext(AdventureContext);
  if (!context) {
    throw new Error("useAdventure must be used within AdventureProvider");
  }
  return context;
}
