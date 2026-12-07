/**
 * キャラチャットの共有状態。/talk 配下だけで提供する(App.tsx で包む)。
 *
 * スレッド一覧・表示中スレッド・送信中の下書き(ストリーム)・立ち絵の描き直しを持ち、
 * SSE の各イベントをここで state へ反映する(AdventureContext.submitTalk と同じ流れ)。
 * 通常ゲームの GameContext / useGameSSE には統合しない。
 */

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import {
  type CharacterChatAdventureAppearanceMode,
  type CharacterChatAvatarMode,
  type CharacterChatKind,
  type CharacterChatMessage,
  type CharacterChatMessageRequest,
  type CharacterChatPhase,
  type CharacterChatPlayProposal,
  type CharacterChatPortraitOptions,
  type CharacterChatSourceRequest,
  type CharacterChatThread,
  createCharacterChatThread,
  deleteCharacterChatThread,
  fetchCharacterChatThread,
  fetchCharacterChatThreads,
  linkCharacterChatCharacter,
  openAdventureCharacterChatThread,
  openBaseCharacterChatThread,
  resetCharacterChatAppearance,
  setCharacterChatAdventureAppearance,
  setCharacterChatAppearance,
  setCharacterChatAvatar,
  streamCharacterChatExpressions,
  streamCharacterChatMessage,
  streamCharacterChatPortrait,
  summarizeCharacterChatThread,
  unlinkCharacterChatCharacter,
} from "../apis/characterChat";
import type { AdventureSourceSelection } from "../components/adventure/AdventureSessionPickerModal";
import { buildSerenaAppGuide } from "../components/guide/guideFeatures";
import type { AvatarExpressionKey } from "../constants/companionAvatar";
import {
  type UseAdventureVoiceResult,
  useAdventureVoice,
} from "../hooks/useAdventureVoice";
import type { CharacterPreset } from "../types";
import { stripStageDirections } from "../utils/adventureDialogue";
import { textToVoiceSegments } from "../utils/adventureVoiceSegments";
import { useChat } from "./ChatContext";
import { useGame } from "./GameContext";
import { useNotification } from "./NotificationContext";
import { useSettings } from "./SettingsContext";

interface CharacterChatContextValue {
  voice: UseAdventureVoiceResult;
  speakMessage: (message: CharacterChatMessage) => void;
  threads: CharacterChatThread[];
  threadsLoading: boolean;
  activeThread: CharacterChatThread | null;
  threadLoading: boolean;
  /** 発言の送信中(判定〜complete まで) */
  sending: boolean;
  phase: CharacterChatPhase | "idle";
  /** ストリーミング中の返答 */
  draft: string;
  /** 送信済みでまだ messages に載っていない自分の発言 */
  pendingInput: string | null;
  /** 表示中スレッドの姿の差し替え・立ち絵の描き直し中 */
  portraitBusy: boolean;
  /**
   * portraitBusy の内訳(portrait = 画像生成中、appearance = 差し替え/リセット中、
   * tags = 描く前に、会話で頼まれた着替えを外見タグにしている)
   */
  portraitBusyKind: CharacterChatPortraitBusyKind | null;
  /** 表示中スレッドの会話の要約を作っている最中 */
  summaryBusy: boolean;
  error: string | null;
  refreshThreads: () => Promise<void>;
  openBase: () => Promise<string | null>;
  /** TSF シナリオの攻略対象と話すスレッドを開く(run ごとに 1 件) */
  openAdventure: (runId: string) => Promise<string | null>;
  createFromSource: (
    selection: AdventureSourceSelection,
    options?: { generatePortrait?: boolean },
  ) => Promise<string | null>;
  /** キャラクターメイクで作ったキャラと話すスレッドを作る */
  createFromCharacter: (presetId: string) => Promise<string | null>;
  /** createFromSource で立ち絵生成を予約したスレッドなら true を 1 回だけ返す */
  takePendingPortrait: (threadId: string) => boolean;
  /**
   * 立ち絵を描き待ちにする(ステージに「新しい姿を描く」を出す)。NovelAI は生成ごとに
   * 人の操作が要るため、自動で描く代わりにこれを使う。画面上だけの印で、描けば外れる
   */
  markPortraitPending: (threadId: string) => void;
  loadThread: (threadId: string) => Promise<CharacterChatThread | null>;
  leaveThread: () => void;
  deleteThread: (threadId: string) => Promise<boolean>;
  /** 発言を送る。requestPlayProposal なら案内役におすすめの通常プレイを添えさせる */
  submitMessage: (
    text: string,
    options?: { requestPlayProposal?: boolean },
  ) => Promise<CharacterChatMessage | null>;
  /** 案内役に定型の依頼文でおすすめのプレイを求める(提案の要求付きで送る) */
  requestPlayProposal: () => Promise<CharacterChatMessage | null>;
  /**
   * 提案のキャラクターで新規セッションを開始し、最初の指示をプレイ画面の入力欄と
   * 指示タイプへ入れる(送信はしない)。session_id を返す。失敗時は投げる
   */
  startProposedPlay: (proposal: CharacterChatPlayProposal) => Promise<string>;
  setAppearanceFromSource: (
    selection: AdventureSourceSelection,
  ) => Promise<boolean>;
  /**
   * 立ち絵を描き直す。threadId 省略時は表示中スレッド。スレッドごとに並行できる。
   * 会話で頼まれたまま外見タグへ写していない着替えがあれば、先に外見タグを作ってから描く
   */
  regeneratePortrait: (
    threadId?: string,
    options?: CharacterChatPortraitOptions,
  ) => Promise<boolean>;
  /**
   * 表示中スレッドの、ここまでの会話の要約を 1 回作る。要約を自動で作らない構成
   * (補助の文章生成も NovelAI へ向かう)で、ボタンから呼ぶ
   */
  summarizeThread: () => Promise<boolean>;
  resetAppearance: () => Promise<boolean>;
  /** adventure 種: 姿を run の画像に切り替える */
  setAdventureAppearance: (
    mode: Exclude<CharacterChatAdventureAppearanceMode, "custom">,
  ) => Promise<boolean>;
  /** 表示を切り替える(自動 / 2D 立ち絵 / 登録済みモデル / Live2D の衣装) */
  setAvatar: (
    mode: CharacterChatAvatarMode,
    avatarId?: string | null,
    live2dCostume?: string | null,
  ) => Promise<boolean>;
  /**
   * セッション由来の会話にキャラクターを紐づける。presetId を省くと、いまの
   * 名前・一人称・姿から新しくキャラクターを作る
   */
  linkCharacter: (presetId?: string) => Promise<boolean>;
  /** セッション由来の会話からキャラクターの紐づけを外す */
  unlinkCharacter: () => Promise<boolean>;
  /**
   * 右パネルでキャラクター本体を直したとき、表示中の会話の名前・一人称・声を
   * 合わせる(サーバー側もスレッドの名前と一人称を書き写している)
   */
  applyCharacterUpdate: (preset: CharacterPreset) => void;
  /**
   * 2D 立ち絵の表情差分を描く。描けた表情から順に表示へ反映する。
   * usePrecise は NovelAI の精密参照(Anlas 消費。呼び出し側で確認済みの前提)
   */
  generateExpressions: (
    expressions: string[],
    options?: { usePrecise?: boolean },
  ) => Promise<boolean>;
  /** 表示中スレッドで表情差分を描いている最中なら、その進み具合 */
  expressionProgress: {
    expression: string;
    done: number;
    total: number;
  } | null;
  /** 3D モデルの読込に失敗したら立ち絵へ戻す(スレッド切替でリセット) */
  avatarFailed: boolean;
  setAvatarFailed: (failed: boolean) => void;
  /**
   * 「表情」メニューで選んだ表情。返答の表情より優先する。次のキャラ発言が
   * 届くと無効になる(null = 上書きなし)
   */
  expressionPreview: AvatarExpressionKey | null;
  setExpressionPreview: (expression: AvatarExpressionKey | null) => void;
  /** ENABLE_PROMPT_PREVIEW。開発者向けの案内を出し分ける */
  promptPreviewEnabled: boolean;
  /** 一覧をまだ取っていなければ取る(会話画面へ直接来たとき用) */
  ensureThreadsLoaded: () => void;
  clearError: () => void;
}

export type CharacterChatPortraitBusyKind = "portrait" | "appearance" | "tags";

const CharacterChatContext = createContext<CharacterChatContextValue | null>(
  null,
);

function selectionToRequest(
  selection: AdventureSourceSelection,
): CharacterChatSourceRequest {
  if (selection.origin === "prompt_expander") {
    return { source_prompt_expander_entry_id: selection.promptExpanderEntryId };
  }
  return {
    source_session_id: selection.sessionId,
    source_history_id: selection.historyId,
  };
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

export function CharacterChatProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const { addTotalCost, state: settingsState, nanogpt } = useSettings();
  const confirmImageBatch = nanogpt.confirmImageBatch;
  const refreshNanogptUsage = nanogpt.refresh;
  const [activeThread, setActiveThread] = useState<CharacterChatThread | null>(
    null,
  );
  // キャラクターに声が決めてあればその声、無ければ設定画面の声で読み上げる
  const characterVoice = activeThread?.character?.voice ?? null;
  const voice = useAdventureVoice({
    available: settingsState.ttsEnabled,
    speakerId:
      characterVoice?.style_id.trim() ||
      characterVoice?.speaker_id.trim() ||
      settingsState.ttsStyleId?.trim() ||
      settingsState.ttsSpeakerId?.trim() ||
      null,
    engineDir: settingsState.ttsEngineDir,
    useGpu: settingsState.ttsUseGpu,
  });
  const speakMessage = useCallback(
    (message: CharacterChatMessage) => {
      const key = `chat:${message.id}`;
      voice.speakSegments(
        textToVoiceSegments(stripStageDirections(message.content), key),
        key,
      );
    },
    [voice.speakSegments],
  );
  const voiceRef = useRef(voice);
  voiceRef.current = voice;
  const { showNotification } = useNotification();
  // 提案からのプレイ開始用。CharacterChatProvider は main.tsx の GameProvider / ChatProvider の内側にある
  const { startNewSession } = useGame();
  const { clearMessages, setInputText, setInstructionType } = useChat();
  const [threads, setThreads] = useState<CharacterChatThread[]>([]);
  const [threadsLoading, setThreadsLoading] = useState(false);
  const [threadLoading, setThreadLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [phase, setPhase] = useState<CharacterChatPhase | "idle">("idle");
  const [draft, setDraft] = useState("");
  const [pendingInput, setPendingInput] = useState<string | null>(null);
  // 姿の処理はスレッド単位で追う。画像生成は 1 分近くかかるため、別スレッドへ
  // 移動しても続行し、戻ったときに反映する(表示中スレッドの分だけ busy を出す)
  const [busyPortraits, setBusyPortraits] = useState<
    Record<string, CharacterChatPortraitBusyKind>
  >({});
  const busyPortraitsRef = useRef(busyPortraits);
  busyPortraitsRef.current = busyPortraits;
  const [error, setError] = useState<string | null>(null);
  const [avatarFailed, setAvatarFailed] = useState(false);
  // 会話の要約を作っている最中のスレッド(同時に 1 件だけ)
  const [summaryBusyId, setSummaryBusyId] = useState<string | null>(null);
  const summaryBusyIdRef = useRef<string | null>(null);
  // 表情差分の生成はスレッド単位で追う(1 枚ずつ時間がかかるため、他の会話へ
  // 移っても続け、戻ったときに進み具合を出す)
  const [expressionJobs, setExpressionJobs] = useState<
    Record<string, { expression: string; done: number; total: number }>
  >({});
  const expressionJobsRef = useRef(expressionJobs);
  expressionJobsRef.current = expressionJobs;
  // 選んだ時点の最新のキャラ発言を覚え、それより新しい発言が届いたら上書きをやめる
  const [expressionPreviewState, setExpressionPreviewState] = useState<{
    threadId: string;
    messageId: string | null;
    expression: AvatarExpressionKey;
  } | null>(null);
  const [promptPreviewEnabled, setPromptPreviewEnabled] = useState(false);
  // 送信中に別スレッドへ移動しても古いストリームの結果を混ぜない
  const activeThreadIdRef = useRef<string | null>(null);
  activeThreadIdRef.current = activeThread?.id ?? null;
  const activeThreadKindRef = useRef<CharacterChatKind | null>(null);
  activeThreadKindRef.current = activeThread?.kind ?? null;
  const activeThreadRef = useRef(activeThread);
  activeThreadRef.current = activeThread;
  const threadEpochRef = useRef(0);
  // Hub で「立ち絵を生成する」を ON にして作ったスレッド。Room が開いた時点で 1 回だけ描く
  const pendingPortraitRef = useRef<string | null>(null);

  const clearError = useCallback(() => setError(null), []);
  const markPortraitBusy = useCallback(
    (threadId: string, kind: CharacterChatPortraitBusyKind | null) => {
      setBusyPortraits((prev) => {
        const next = { ...prev };
        if (kind) next[threadId] = kind;
        else delete next[threadId];
        busyPortraitsRef.current = next;
        return next;
      });
    },
    [],
  );
  const applyThreadUpdate = useCallback(
    (threadId: string, patch: Partial<CharacterChatThread>) => {
      setActiveThread((prev) =>
        prev && prev.id === threadId ? { ...prev, ...patch } : prev,
      );
      setThreads((prev) =>
        prev.map((thread) =>
          thread.id === threadId ? { ...thread, ...patch } : thread,
        ),
      );
    },
    [],
  );

  // 一覧を一度でも取りにいったか。会話画面へ直接来たときの取りこぼしを防ぐ
  const threadsRequestedRef = useRef(false);

  const refreshThreads = useCallback(async () => {
    threadsRequestedRef.current = true;
    setThreadsLoading(true);
    try {
      const list = await fetchCharacterChatThreads();
      setThreads(list.threads);
      setPromptPreviewEnabled(list.enablePromptPreview);
    } catch (err) {
      setError(errorMessage(err, t("characterChat.errors.loadFailed")));
    } finally {
      setThreadsLoading(false);
    }
  }, [t]);

  /**
   * 一覧をまだ取っていなければ取る。
   *
   * 一覧のペイロードには ENABLE_PROMPT_PREVIEW が乗っており、入口(ハブ)を通らず
   * /talk/:threadId へ直接来たときは取りこぼす。ハブは毎回 refreshThreads で
   * 取り直すため、こちらは初回だけでよい。
   */
  const ensureThreadsLoaded = useCallback(() => {
    if (threadsRequestedRef.current) return;
    void refreshThreads();
  }, [refreshThreads]);

  const openAdventure = useCallback(
    async (runId: string) => {
      setThreadLoading(true);
      try {
        const thread = await openAdventureCharacterChatThread(runId);
        setThreads((prev) =>
          prev.some((item) => item.id === thread.id)
            ? prev.map((item) => (item.id === thread.id ? thread : item))
            : [thread, ...prev],
        );
        return thread.id;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.createFailed")));
        return null;
      } finally {
        setThreadLoading(false);
      }
    },
    [t],
  );

  const openBase = useCallback(async () => {
    setThreadLoading(true);
    try {
      const thread = await openBaseCharacterChatThread();
      return thread.id;
    } catch (err) {
      setError(errorMessage(err, t("characterChat.errors.createFailed")));
      return null;
    } finally {
      setThreadLoading(false);
    }
  }, [t]);

  const createFromSource = useCallback(
    async (
      selection: AdventureSourceSelection,
      options?: { generatePortrait?: boolean },
    ) => {
      setThreadLoading(true);
      try {
        const thread = await createCharacterChatThread(
          selectionToRequest(selection),
        );
        setThreads((prev) => [thread, ...prev]);
        pendingPortraitRef.current = options?.generatePortrait
          ? thread.id
          : null;
        return thread.id;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.createFailed")));
        return null;
      } finally {
        setThreadLoading(false);
      }
    },
    [t],
  );

  const createFromCharacter = useCallback(
    async (presetId: string) => {
      setThreadLoading(true);
      try {
        const thread = await createCharacterChatThread({
          source_character_preset_id: presetId,
        });
        setThreads((prev) => [thread, ...prev]);
        return thread.id;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.createFailed")));
        return null;
      } finally {
        setThreadLoading(false);
      }
    },
    [t],
  );

  const takePendingPortrait = useCallback((threadId: string) => {
    if (pendingPortraitRef.current !== threadId) return false;
    pendingPortraitRef.current = null;
    return true;
  }, []);

  const markPortraitPending = useCallback((threadId: string) => {
    const mark = (thread: CharacterChatThread) =>
      thread.id === threadId
        ? {
            ...thread,
            appearance: { ...thread.appearance, portrait_pending: true },
          }
        : thread;
    setActiveThread((prev) => (prev ? mark(prev) : prev));
    setThreads((prev) => prev.map(mark));
  }, []);

  const loadThread = useCallback(
    async (threadId: string) => {
      const epoch = ++threadEpochRef.current;
      setThreadLoading(true);
      setSending(false);
      setError(null);
      setDraft("");
      setPendingInput(null);
      setPhase("idle");
      setAvatarFailed(false);
      try {
        const thread = await fetchCharacterChatThread(threadId);
        if (epoch !== threadEpochRef.current) return null;
        setActiveThread(thread);
        return thread;
      } catch (err) {
        if (epoch !== threadEpochRef.current) return null;
        setActiveThread(null);
        setError(errorMessage(err, t("characterChat.errors.loadFailed")));
        return null;
      } finally {
        if (epoch === threadEpochRef.current) setThreadLoading(false);
      }
    },
    [t],
  );

  const leaveThread = useCallback(() => {
    threadEpochRef.current++;
    activeThreadIdRef.current = null;
    voiceRef.current.stop();
    setActiveThread(null);
    setSending(false);
    setPendingInput(null);
    setDraft("");
    setPhase("idle");
  }, []);

  const deleteThread = useCallback(
    async (threadId: string) => {
      try {
        await deleteCharacterChatThread(threadId);
        setThreads((prev) => prev.filter((thread) => thread.id !== threadId));
        setActiveThread((prev) => (prev?.id === threadId ? null : prev));
        return true;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.deleteFailed")));
        return false;
      }
    },
    [t],
  );

  const submitMessage = useCallback(
    async (text: string, options?: { requestPlayProposal?: boolean }) => {
      const content = text.trim();
      const threadId = activeThreadIdRef.current;
      if (!content || !threadId || sending) return null;
      const requestPlayProposal = options?.requestPlayProposal === true;
      const epoch = threadEpochRef.current;
      voiceRef.current.stop();
      setSending(true);
      setError(null);
      setDraft("");
      setPendingInput(content);
      // 提案を求めたときは、最初の status を待たずに提案の生成中として見せる
      setPhase(requestPlayProposal ? "propose" : "plan");
      let characterMessage: CharacterChatMessage | null = null;
      try {
        const request: CharacterChatMessageRequest = {
          content,
          use_web_search: settingsState.characterChatWebSearchEnabled,
          use_weather: settingsState.characterChatWeatherEnabled,
          ...(requestPlayProposal ? { request_play_proposal: true } : {}),
          read_aloud: voiceRef.current.canSpeak,
          // セレナの機能知識は遊び方ガイドの文面から作る
          ...(activeThreadKindRef.current === "base"
            ? { app_guide: buildSerenaAppGuide(t, settingsState) }
            : {}),
        };
        await streamCharacterChatMessage(threadId, request, (event) => {
          if (
            activeThreadIdRef.current !== threadId ||
            epoch !== threadEpochRef.current
          )
            return;
          if (event.type === "status") {
            // tags は立ち絵の描き直しだけが出す
            if (event.data.phase !== "tags") setPhase(event.data.phase);
          } else if (event.type === "chat_chunk") {
            setDraft((prev) =>
              prev ? prev + event.data.chunk : event.data.chunk.trimStart(),
            );
          } else if (event.type === "chat_done") {
            characterMessage = event.data.character_message;
            const { user_message, character_message, thread } = event.data;
            setActiveThread((prev) =>
              prev && prev.id === threadId
                ? {
                    ...prev,
                    message_count: thread.message_count,
                    updated_at: thread.updated_at,
                    summary_due: thread.summary_due ?? false,
                    last_message: {
                      role: character_message.role,
                      content: character_message.content,
                      created_at: character_message.created_at,
                    },
                    messages: [
                      ...(prev.messages ?? []),
                      user_message,
                      character_message,
                    ],
                  }
                : prev,
            );
            setPendingInput(null);
            setDraft("");
            if (voiceRef.current.canSpeak) speakMessage(character_message);
          } else if (event.type === "portrait_image") {
            const { image_url, appearance } = event.data;
            setActiveThread((prev) =>
              prev && prev.id === threadId
                ? {
                    ...prev,
                    portrait_url: image_url,
                    portrait_missing: false,
                    appearance,
                    // 表情差分は前の立ち絵から作ったものなので使わない
                    expression_portraits: {},
                  }
                : prev,
            );
          } else if (event.type === "appearance_updated") {
            // 着替え: 立ち絵は描いていない(3D モデル表示中・NovelAI)
            const { appearance, portrait_url, reason } = event.data;
            setActiveThread((prev) =>
              prev && prev.id === threadId
                ? { ...prev, appearance, portrait_url }
                : prev,
            );
            if (reason === "change_requested") {
              // 依頼を受け取っただけで、外見タグも立ち絵もまだ変わっていない
              const avatarInfo = activeThreadRef.current?.avatar;
              const modelShown =
                !avatarFailed &&
                (avatarInfo?.mode === "live2d" || Boolean(avatarInfo?.url));
              showNotification(
                "info",
                t("characterChat.thread.appearanceChangeQueued"),
                t(
                  modelShown
                    ? "characterChat.room.changeQueuedModelNotice"
                    : "characterChat.room.changeQueuedNotice",
                ),
              );
            } else {
              showNotification(
                "info",
                t("characterChat.thread.appearanceChanged"),
                t(
                  reason === "manual_draw"
                    ? "characterChat.room.portraitPendingNotice"
                    : "characterChat.room.appearanceTagsOnly",
                ),
              );
            }
          } else if (event.type === "portrait_error") {
            showNotification(
              "warning",
              t("characterChat.errors.portraitFailed"),
              event.data.message,
            );
          } else if (event.type === "cost") {
            const cost = Number(event.data.cost_usd);
            if (Number.isFinite(cost) && cost > 0) addTotalCost(cost);
          } else if (event.type === "error") {
            setError(event.data.message);
          }
        });
      } catch (err) {
        if (epoch === threadEpochRef.current)
          setError(errorMessage(err, t("characterChat.errors.sendFailed")));
      } finally {
        if (
          activeThreadIdRef.current === threadId &&
          epoch === threadEpochRef.current
        ) {
          setSending(false);
          setPhase("idle");
          setDraft("");
          setPendingInput(null);
        }
      }
      return characterMessage;
    },
    [
      sending,
      settingsState,
      avatarFailed,
      addTotalCost,
      showNotification,
      speakMessage,
      t,
    ],
  );

  const summarizeThread = useCallback(async () => {
    const threadId = activeThreadIdRef.current;
    if (!threadId || summaryBusyIdRef.current) return false;
    summaryBusyIdRef.current = threadId;
    setSummaryBusyId(threadId);
    setError(null);
    try {
      const result = await summarizeCharacterChatThread(threadId);
      applyThreadUpdate(threadId, {
        summary_text: result.summary_text,
        summary_due: result.summary_due,
      });
      const cost = Number(result.cost_usd);
      if (Number.isFinite(cost) && cost > 0) addTotalCost(cost);
      if (!result.updated) {
        showNotification(
          "warning",
          t("characterChat.errors.summaryFailed"),
          t("characterChat.room.summaryEmptyResult"),
        );
        return false;
      }
      showNotification(
        "success",
        t("characterChat.room.summaryDone"),
        t(
          result.summary_due
            ? "characterChat.room.summaryDoneMore"
            : "characterChat.room.summaryDoneHint",
        ),
      );
      return true;
    } catch (err) {
      const message = errorMessage(
        err,
        t("characterChat.errors.summaryFailed"),
      );
      setError(message);
      return false;
    } finally {
      summaryBusyIdRef.current = null;
      setSummaryBusyId(null);
    }
  }, [addTotalCost, applyThreadUpdate, showNotification, t]);

  const requestPlayProposal = useCallback(
    () =>
      submitMessage(t("characterChat.proposal.requestMessage"), {
        requestPlayProposal: true,
      }),
    [submitMessage, t],
  );

  const startProposedPlay = useCallback(
    async (proposal: CharacterChatPlayProposal) => {
      const { source } = proposal.character;
      // v0.11.0 以前の提案(保存済みカスタムキャラ)は始められない。カード側で押せなくしている
      if (source === "custom") {
        throw new Error("legacy custom character proposal");
      }
      // 読み上げ中の返答はプレイ画面へ持ち込まない
      voiceRef.current.stop();
      const sessionId = await startNewSession({
        source,
        characterId: proposal.character.id,
        selfMode: proposal.self_mode,
      });
      // 前のセッションのチャット表示を消し(ギャラリーの分岐開始と同じ)、最初の指示を
      // 送信せずに下書きとして入れる。ChatContext はルート切替の外側にあるため、
      // /play/{id} へ移っても入力欄と指示タイプは残る(消えるのは送信時の CLEAR_INPUT だけ)
      clearMessages();
      setInstructionType(proposal.first_instruction.instruction_type);
      setInputText(proposal.first_instruction.text);
      return sessionId;
    },
    [startNewSession, clearMessages, setInstructionType, setInputText],
  );

  const setAppearanceFromSource = useCallback(
    async (selection: AdventureSourceSelection) => {
      const threadId = activeThreadIdRef.current;
      if (!threadId || busyPortraitsRef.current[threadId]) return false;
      markPortraitBusy(threadId, "appearance");
      try {
        const { messages: _ignored, ...thread } =
          await setCharacterChatAppearance(
            threadId,
            selectionToRequest(selection),
          );
        applyThreadUpdate(threadId, thread);
        return true;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.appearanceFailed")));
        return false;
      } finally {
        markPortraitBusy(threadId, null);
      }
    },
    [t, markPortraitBusy, applyThreadUpdate],
  );

  const regeneratePortrait = useCallback(
    async (targetThreadId?: string, options?: CharacterChatPortraitOptions) => {
      const threadId = targetThreadId ?? activeThreadIdRef.current;
      if (!threadId || busyPortraitsRef.current[threadId]) return false;
      markPortraitBusy(threadId, "portrait");
      let ok = false;
      let failed: string | null = null;
      try {
        await streamCharacterChatPortrait(
          threadId,
          (event) => {
            if (event.type === "status") {
              // 貯めた着替えの依頼があると、描く前に外見タグを作る段階が入る
              if (event.data.phase === "tags")
                markPortraitBusy(threadId, "tags");
              else if (event.data.phase === "portrait")
                markPortraitBusy(threadId, "portrait");
            } else if (event.type === "appearance_updated") {
              // 作った外見タグを先に反映する(このあとの画像が失敗しても残る)
              const { appearance, portrait_url } = event.data;
              applyThreadUpdate(threadId, { appearance, portrait_url });
            } else if (event.type === "portrait_image") {
              ok = true;
              const { image_url, appearance } = event.data;
              // 別スレッドを見ていても、そのスレッドの表示と一覧のサムネイルを更新する
              applyThreadUpdate(threadId, {
                portrait_url: image_url,
                portrait_missing: false,
                appearance,
                can_reset_appearance: true,
                expression_portraits: {},
              });
            } else if (event.type === "cost") {
              const cost = Number(event.data.cost_usd);
              if (Number.isFinite(cost) && cost > 0) addTotalCost(cost);
            } else if (
              event.type === "portrait_error" ||
              event.type === "error"
            ) {
              failed = event.data.message;
            }
          },
          options,
        );
      } catch (err) {
        failed = errorMessage(err, t("characterChat.errors.portraitFailed"));
      } finally {
        markPortraitBusy(threadId, null);
      }
      if (!ok) {
        const message = failed ?? t("characterChat.errors.portraitFailed");
        setError(message);
        showNotification(
          "warning",
          t("characterChat.errors.portraitFailed"),
          message,
        );
      }
      return ok;
    },
    [addTotalCost, t, markPortraitBusy, applyThreadUpdate, showNotification],
  );

  const generateExpressions = useCallback(
    async (expressions: string[], options?: { usePrecise?: boolean }) => {
      const thread = activeThreadRef.current;
      if (!thread || expressionJobsRef.current[thread.id]) return false;
      // NanoGPT: 表情を何枚もまとめて描く前に確かめる
      if (
        settingsState.imageProvider === "nanogpt" &&
        !(await confirmImageBatch(expressions.length))
      ) {
        return false;
      }
      const threadId = thread.id;
      const total = expressions.length;
      let done = 0;
      let collected = { ...(thread.expression_portraits ?? {}) };
      let failed: string | null = null;
      const setJob = (
        job: { expression: string; done: number; total: number } | null,
      ) =>
        setExpressionJobs((prev) => {
          const next = { ...prev };
          if (job) next[threadId] = job;
          else delete next[threadId];
          expressionJobsRef.current = next;
          return next;
        });
      setJob({ expression: expressions[0] ?? "", done, total });
      try {
        await streamCharacterChatExpressions(
          threadId,
          expressions,
          (event) => {
            if (event.type === "status") {
              setJob({ expression: event.data.expression, done, total });
            } else if (event.type === "expression_image") {
              done += 1;
              collected = {
                ...collected,
                [event.data.expression]: event.data.image_url,
              };
              applyThreadUpdate(threadId, { expression_portraits: collected });
            } else if (event.type === "cost") {
              const cost = Number(event.data.cost_usd);
              if (Number.isFinite(cost) && cost > 0) addTotalCost(cost);
            } else if (event.type === "error") {
              failed = event.data.message;
            }
          },
          { use_precise_reference: Boolean(options?.usePrecise) },
        );
      } catch (err) {
        failed = errorMessage(err, t("characterChat.errors.expressionFailed"));
      } finally {
        setJob(null);
        // NanoGPT: 次の定期の読み込みを待たずに、残りと料金の表示を追いつかせる
        if (settingsState.nanogptInUse) void refreshNanogptUsage();
      }
      if (failed) {
        setError(failed);
        showNotification(
          "warning",
          t("characterChat.errors.expressionFailed"),
          failed,
        );
        return false;
      }
      return true;
    },
    [
      addTotalCost,
      t,
      applyThreadUpdate,
      showNotification,
      confirmImageBatch,
      refreshNanogptUsage,
      settingsState.imageProvider,
      settingsState.nanogptInUse,
    ],
  );
  const expressionProgress = activeThread
    ? (expressionJobs[activeThread.id] ?? null)
    : null;

  const resetAppearance = useCallback(async () => {
    const threadId = activeThreadIdRef.current;
    if (!threadId || busyPortraitsRef.current[threadId]) return false;
    markPortraitBusy(threadId, "appearance");
    try {
      const { messages: _ignored, ...thread } =
        await resetCharacterChatAppearance(threadId);
      applyThreadUpdate(threadId, thread);
      return true;
    } catch (err) {
      setError(errorMessage(err, t("characterChat.errors.appearanceFailed")));
      return false;
    } finally {
      markPortraitBusy(threadId, null);
    }
  }, [t, markPortraitBusy, applyThreadUpdate]);

  const setAdventureAppearance = useCallback(
    async (mode: Exclude<CharacterChatAdventureAppearanceMode, "custom">) => {
      const threadId = activeThreadIdRef.current;
      if (!threadId || busyPortraitsRef.current[threadId]) return false;
      markPortraitBusy(threadId, "appearance");
      try {
        const { messages: _ignored, ...thread } =
          await setCharacterChatAdventureAppearance(threadId, mode);
        applyThreadUpdate(threadId, thread);
        return true;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.appearanceFailed")));
        return false;
      } finally {
        markPortraitBusy(threadId, null);
      }
    },
    [t, markPortraitBusy, applyThreadUpdate],
  );

  const linkCharacter = useCallback(
    async (presetId?: string) => {
      const threadId = activeThreadIdRef.current;
      if (!threadId) return false;
      try {
        const { messages: _ignored, ...thread } =
          await linkCharacterChatCharacter(threadId, presetId);
        applyThreadUpdate(threadId, thread);
        return true;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.linkFailed")));
        return false;
      }
    },
    [t, applyThreadUpdate],
  );

  const unlinkCharacter = useCallback(async () => {
    const threadId = activeThreadIdRef.current;
    if (!threadId) return false;
    try {
      const { messages: _ignored, ...thread } =
        await unlinkCharacterChatCharacter(threadId);
      applyThreadUpdate(threadId, thread);
      return true;
    } catch (err) {
      setError(errorMessage(err, t("characterChat.errors.linkFailed")));
      return false;
    }
  }, [t, applyThreadUpdate]);

  const applyCharacterUpdate = useCallback(
    (preset: CharacterPreset) => {
      const threadId = activeThreadIdRef.current;
      if (!threadId) return;
      const pronoun = preset.profile?.pronoun?.trim();
      const patch: Partial<CharacterChatThread> = {
        name: preset.name.slice(0, 80),
        character: {
          id: preset.id,
          name: preset.name,
          voice: preset.voice,
          missing: false,
        },
      };
      if (pronoun) patch.pronoun = pronoun.slice(0, 16);
      applyThreadUpdate(threadId, patch);
    },
    [applyThreadUpdate],
  );

  const setAvatar = useCallback(
    async (
      mode: CharacterChatAvatarMode,
      avatarId?: string | null,
      live2dCostume?: string | null,
    ) => {
      const threadId = activeThreadIdRef.current;
      if (!threadId || busyPortraitsRef.current[threadId]) return false;
      markPortraitBusy(threadId, "appearance");
      try {
        const { messages: _ignored, ...thread } = await setCharacterChatAvatar(
          threadId,
          {
            mode,
            avatar_id: avatarId ?? null,
            live2d_costume: live2dCostume ?? null,
          },
        );
        applyThreadUpdate(threadId, thread);
        // 別のモデルに切り替えたら、前のモデルの読込失敗は引きずらない
        setAvatarFailed(false);
        return true;
      } catch (err) {
        setError(errorMessage(err, t("characterChat.errors.avatarFailed")));
        return false;
      } finally {
        markPortraitBusy(threadId, null);
      }
    },
    [t, markPortraitBusy, applyThreadUpdate],
  );

  const activeBusyKind = activeThread
    ? (busyPortraits[activeThread.id] ?? null)
    : null;
  const portraitBusy = activeBusyKind !== null;
  const summaryBusy =
    summaryBusyId !== null && summaryBusyId === activeThread?.id;

  const latestCharacterMessageId = useMemo(() => {
    const messages = activeThread?.messages ?? [];
    for (let index = messages.length - 1; index >= 0; index--) {
      if (messages[index].role === "character") return messages[index].id;
    }
    return null;
  }, [activeThread]);
  const expressionPreview =
    expressionPreviewState &&
    expressionPreviewState.threadId === activeThread?.id &&
    expressionPreviewState.messageId === latestCharacterMessageId
      ? expressionPreviewState.expression
      : null;
  const setExpressionPreview = useCallback(
    (expression: AvatarExpressionKey | null) => {
      setExpressionPreviewState(
        expression && activeThread
          ? {
              threadId: activeThread.id,
              messageId: latestCharacterMessageId,
              expression,
            }
          : null,
      );
    },
    [activeThread, latestCharacterMessageId],
  );

  const value = useMemo<CharacterChatContextValue>(
    () => ({
      voice,
      speakMessage,
      threads,
      threadsLoading,
      activeThread,
      threadLoading,
      sending,
      phase,
      draft,
      pendingInput,
      portraitBusy,
      portraitBusyKind: activeBusyKind,
      summaryBusy,
      error,
      refreshThreads,
      openBase,
      openAdventure,
      createFromSource,
      createFromCharacter,
      takePendingPortrait,
      markPortraitPending,
      loadThread,
      leaveThread,
      deleteThread,
      submitMessage,
      requestPlayProposal,
      startProposedPlay,
      setAppearanceFromSource,
      regeneratePortrait,
      summarizeThread,
      resetAppearance,
      setAdventureAppearance,
      setAvatar,
      linkCharacter,
      unlinkCharacter,
      applyCharacterUpdate,
      generateExpressions,
      expressionProgress,
      avatarFailed,
      setAvatarFailed,
      expressionPreview,
      setExpressionPreview,
      promptPreviewEnabled,
      ensureThreadsLoaded,
      clearError,
    }),
    [
      voice,
      speakMessage,
      threads,
      threadsLoading,
      activeThread,
      threadLoading,
      sending,
      phase,
      draft,
      pendingInput,
      portraitBusy,
      activeBusyKind,
      summaryBusy,
      error,
      refreshThreads,
      openBase,
      openAdventure,
      createFromSource,
      createFromCharacter,
      takePendingPortrait,
      markPortraitPending,
      loadThread,
      leaveThread,
      deleteThread,
      submitMessage,
      requestPlayProposal,
      startProposedPlay,
      setAppearanceFromSource,
      regeneratePortrait,
      summarizeThread,
      resetAppearance,
      setAdventureAppearance,
      setAvatar,
      linkCharacter,
      unlinkCharacter,
      applyCharacterUpdate,
      generateExpressions,
      expressionProgress,
      avatarFailed,
      expressionPreview,
      setExpressionPreview,
      promptPreviewEnabled,
      ensureThreadsLoaded,
      clearError,
    ],
  );

  return (
    <CharacterChatContext.Provider value={value}>
      {children}
    </CharacterChatContext.Provider>
  );
}

export function useCharacterChat(): CharacterChatContextValue {
  const context = useContext(CharacterChatContext);
  if (!context) {
    throw new Error(
      "useCharacterChat must be used within CharacterChatProvider",
    );
  }
  return context;
}
