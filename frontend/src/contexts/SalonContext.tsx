/**
 * SalonContext - サロン経営モードの状態(サロン一覧・開いているサロン・操作中の表示)。
 *
 * 接客中のお客様はふつうのゲームセッションなので、画像・心境・依頼の状態は
 * GameContext が持つ。ここでは来店と経営(予約・会計・週の締め)だけを扱う。
 */

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";
import {
  buySalonExtraTurn,
  checkoutSalonVisit,
  closeSalonWeek,
  createSalonRun,
  declineSalonVisit,
  deleteSalonRun,
  fetchSalonRun,
  fetchSalonRuns,
  requestSalonVisit,
  type SalonAchievementUnlocked,
  type SalonCloseWeek,
  type SalonCustomerType,
  type SalonDifficulty,
  SalonRequestError,
  type SalonRequestStage,
  type SalonRun,
  type SalonRunSettings,
  type SalonSeasonLength,
  type SalonVisit,
  type SalonVisitStart,
  startNextSalonSeason,
  startSalonVisit,
  updateSalonRunSettings,
} from "../apis/salon";
import {
  type SalonSoundEffects,
  useSalonSoundEffects,
} from "../hooks/useSalonSoundEffects";
import type { SessionRequestView } from "../types";
import { useChat } from "./ChatContext";
import { useGame } from "./GameContext";
import { useNotification } from "./NotificationContext";
import { useSettings } from "./SettingsContext";

/** 処理中の操作。ボタンの無効化とスピナーの表示に使う */
export type SalonBusy =
  | "load"
  | "create"
  | "delete"
  | "decline"
  | "close"
  | "start"
  | "request"
  | "checkout"
  | "settings"
  | "extra"
  | "nextSeason"
  | null;

/** 依頼を聞けなかった来店。stage は次に試す段階(同じ段階を試すだけなら null) */
export interface SalonRequestRetry {
  visitId: string;
  stage: SalonRequestStage | null;
}

interface SalonContextValue {
  runs: SalonRun[];
  activeRun: SalonRun | null;
  busy: SalonBusy;
  error: string | null;
  clearError: () => void;
  loadRuns: () => Promise<void>;
  openRun: (runId: string) => Promise<SalonRun | null>;
  /**
   * 開店する。sensitive は過激施術の初期値(開店後もオーナー室で切り替えられる)、
   * seasonLength は 1 期の長さ、customerType は来客の種類
   */
  createRun: (
    name: string,
    difficulty: SalonDifficulty,
    sensitive: boolean,
    seasonLength: SalonSeasonLength,
    customerType: SalonCustomerType,
  ) => Promise<SalonRun | null>;
  deleteRun: (runId: string) => Promise<void>;
  /** 開いているサロンの設定(過激施術・来客の種類)を変える */
  updateRunSettings: (settings: SalonRunSettings) => Promise<void>;
  declineVisit: (visitId: string) => Promise<void>;
  /** 接客を始めてまだ施術していないお客様にお帰りいただく。成功したら true */
  sendHomeVisit: (visitId: string) => Promise<boolean>;
  /** 決算を終えたサロンで次の期を始める */
  startNextSeason: () => Promise<SalonRun | null>;
  /**
   * 週を締める。announce が false なら解除された実績の通知を出さない
   * (週の締めのカットシーンで見せる。見せる前に閉じたら announceAchievements で補う)
   */
  closeWeek: (options?: {
    announce?: boolean;
  }) => Promise<SalonCloseWeek | null>;
  /** 決算で解除された実績を通知で知らせる */
  announceAchievements: (achievements: SalonAchievementUnlocked[]) => void;
  /**
   * 接客を始める(接客中なら戻る)。ゲームのセッションを差し替え、開始の応答を返す。
   * 依頼は作らない(依頼をまだ聞いていなければ、応答の request は null)
   */
  startVisit: (
    runId: string,
    visitId: string,
  ) => Promise<SalonVisitStart | null>;
  /**
   * 接客中のお客様の依頼を聞く(1回の呼び出しで、依頼の生成を1回だけ試す)。
   * 成功したら依頼をゲームの状態へ入れて返す。失敗したら null で、次に試す段階を
   * requestRetry に残す(次の呼び出しがその段階で聞き直す)
   */
  requestVisit: (
    runId: string,
    visitId: string,
  ) => Promise<SessionRequestView | null>;
  /** 依頼を聞けなかった来店と、聞き直すときの段階(段階が変わらなければ stage は null) */
  requestRetry: SalonRequestRetry | null;
  /** 資金を払って施術を1手足す。依頼の手数を差し替え、成功したら true */
  buyExtraTurn: (visitId: string) => Promise<boolean>;
  /** 会計する。ゲームのセッションを手放し、会計後の来店を返す */
  checkoutVisit: (visitId: string) => Promise<SalonVisit | null>;
  /** 効果音。オーナー室・接客・カットシーンで共有する(♪ パネルで ON/OFF と音量) */
  soundEffects: SalonSoundEffects;
}

const SalonContext = createContext<SalonContextValue | null>(null);

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function SalonProvider({ children }: { children: ReactNode }) {
  const { state: settingsState, addTotalCost } = useSettings();
  const { restoreSessionById, clearSession, applyRequestView } = useGame();
  const { clearMessages, setInputText } = useChat();
  const { showAchievementNotification } = useNotification();
  const [runs, setRuns] = useState<SalonRun[]>([]);
  const [activeRun, setActiveRun] = useState<SalonRun | null>(null);
  const [busy, setBusy] = useState<SalonBusy>(null);
  const [error, setError] = useState<string | null>(null);
  const [requestRetry, setRequestRetry] = useState<SalonRequestRetry | null>(
    null,
  );
  const language = settingsState.language;
  const soundEffects = useSalonSoundEffects(
    settingsState.experimentalSalonEnabled,
  );

  /** 操作を1つずつ実行し、失敗はメッセージにして null を返す */
  const run = useCallback(
    async <T,>(kind: SalonBusy, task: () => Promise<T>): Promise<T | null> => {
      setBusy(kind);
      setError(null);
      try {
        return await task();
      } catch (caught) {
        setError(errorMessage(caught));
        return null;
      } finally {
        setBusy(null);
      }
    },
    [],
  );

  const loadRuns = useCallback(async () => {
    const loaded = await run("load", fetchSalonRuns);
    if (loaded) setRuns(loaded);
  }, [run]);

  const openRun = useCallback(
    (runId: string) =>
      run("load", async () => {
        const loaded = await fetchSalonRun(runId);
        setActiveRun(loaded);
        return loaded;
      }),
    [run],
  );

  const createRun = useCallback(
    (
      name: string,
      difficulty: SalonDifficulty,
      sensitive: boolean,
      seasonLength: SalonSeasonLength,
      customerType: SalonCustomerType,
    ) =>
      run("create", async () => {
        const created = await createSalonRun(
          name,
          difficulty,
          sensitive,
          seasonLength,
          customerType,
        );
        setRuns((current) => [created, ...current]);
        setActiveRun(created);
        return created;
      }),
    [run],
  );

  const deleteRun = useCallback(
    async (runId: string) => {
      await run("delete", async () => {
        await deleteSalonRun(runId);
        setRuns((current) => current.filter((item) => item.id !== runId));
        setActiveRun((current) => (current?.id === runId ? null : current));
      });
    },
    [run],
  );

  const updateRunSettings = useCallback(
    async (settings: SalonRunSettings) => {
      if (!activeRun) return;
      const updated = await run("settings", () =>
        updateSalonRunSettings(activeRun.id, settings),
      );
      if (!updated) return;
      setActiveRun(updated);
      setRuns((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
    },
    [activeRun, run],
  );

  const declineVisit = useCallback(
    async (visitId: string) => {
      if (!activeRun) return;
      const updated = await run("decline", () =>
        declineSalonVisit(activeRun.id, visitId),
      );
      if (updated) setActiveRun(updated);
    },
    [activeRun, run],
  );

  const sendHomeVisit = useCallback(
    async (visitId: string) => {
      if (!activeRun) return false;
      const updated = await run("decline", () =>
        declineSalonVisit(activeRun.id, visitId),
      );
      if (!updated) return false;
      setActiveRun(updated);
      // バックエンドもお帰りでセッションのアクティブを外す
      clearSession();
      clearMessages();
      return true;
    },
    [activeRun, clearMessages, clearSession, run],
  );

  const startNextSeason = useCallback(async () => {
    if (!activeRun) return null;
    const updated = await run("nextSeason", () =>
      startNextSalonSeason(activeRun.id),
    );
    if (!updated) return null;
    setActiveRun(updated);
    setRuns((current) =>
      current.map((item) => (item.id === updated.id ? updated : item)),
    );
    return updated;
  }, [activeRun, run]);

  const announceAchievements = useCallback(
    (achievements: SalonAchievementUnlocked[]) => {
      for (const item of achievements) {
        showAchievementNotification({
          id: item.achievement_id,
          name: item.name,
          description: item.description,
          icon: item.icon,
          category: item.category,
          condition_type: "",
          condition_target: "",
          condition_value: 0,
          is_hidden: false,
        });
      }
    },
    [showAchievementNotification],
  );

  const closeWeek = useCallback(
    async ({ announce = true }: { announce?: boolean } = {}) => {
      if (!activeRun) return null;
      const hadServing = activeRun.visits.some(
        (item) => item.week === activeRun.week && item.status === "serving",
      );
      const result = await run("close", () =>
        closeSalonWeek(activeRun.id, language),
      );
      if (!result) return null;
      setActiveRun(result.run);
      if (hadServing) {
        // 接客中のお客様は締めで会計・お帰りになり、セッションも手放している
        clearSession();
        clearMessages();
      }
      if (announce) announceAchievements(result.achievements);
      return result;
    },
    [
      activeRun,
      run,
      announceAchievements,
      clearMessages,
      clearSession,
      language,
    ],
  );

  const startVisit = useCallback(
    (runId: string, visitId: string) =>
      run("start", async () => {
        const result = await startSalonVisit(runId, visitId, language);
        if (result.cost_usd) addTotalCost(result.cost_usd);
        // 通常のプレイ画面の会話や下書きを、お客様の接客に持ち込まない
        clearMessages();
        setInputText("");
        if (!(await restoreSessionById(result.session_id))) {
          throw new Error("お客様のセッションを開けませんでした");
        }
        setActiveRun(result.run);
        return result;
      }),
    [
      addTotalCost,
      clearMessages,
      language,
      restoreSessionById,
      run,
      setInputText,
    ],
  );

  const requestVisit = useCallback(
    (runId: string, visitId: string) =>
      run("request", async () => {
        // 前の失敗で返った段階から聞き直す(別の来店の失敗は持ち込まない)
        const stage =
          requestRetry?.visitId === visitId ? requestRetry.stage : null;
        try {
          const result = await requestSalonVisit(
            runId,
            visitId,
            language,
            stage,
          );
          if (result.cost_usd) addTotalCost(result.cost_usd);
          setRequestRetry(null);
          setActiveRun(result.run);
          applyRequestView(result.request);
          return result.request;
        } catch (caught) {
          if (caught instanceof SalonRequestError) {
            setRequestRetry({ visitId, stage: caught.nextStage ?? stage });
          }
          throw caught;
        }
      }),
    [addTotalCost, applyRequestView, language, requestRetry, run],
  );

  const buyExtraTurn = useCallback(
    async (visitId: string) => {
      if (!activeRun) return false;
      const result = await run("extra", () =>
        buySalonExtraTurn(activeRun.id, visitId),
      );
      if (!result) return false;
      setActiveRun(result.run);
      if (result.request) applyRequestView(result.request);
      return true;
    },
    [activeRun, applyRequestView, run],
  );

  const checkoutVisit = useCallback(
    (visitId: string) => {
      const current = activeRun;
      if (!current) return Promise.resolve(null);
      return run("checkout", async () => {
        const result = await checkoutSalonVisit(current.id, visitId, language);
        if (result.cost_usd) addTotalCost(result.cost_usd);
        setActiveRun(result.run);
        // バックエンドも会計でセッションのアクティブを外す
        clearSession();
        clearMessages();
        return result.visit;
      });
    },
    [activeRun, addTotalCost, clearMessages, clearSession, language, run],
  );

  const clearError = useCallback(() => setError(null), []);

  const value = useMemo<SalonContextValue>(
    () => ({
      runs,
      activeRun,
      busy,
      error,
      clearError,
      loadRuns,
      openRun,
      createRun,
      deleteRun,
      updateRunSettings,
      declineVisit,
      sendHomeVisit,
      startNextSeason,
      closeWeek,
      announceAchievements,
      startVisit,
      requestVisit,
      requestRetry,
      buyExtraTurn,
      checkoutVisit,
      soundEffects,
    }),
    [
      runs,
      activeRun,
      busy,
      error,
      clearError,
      loadRuns,
      openRun,
      createRun,
      deleteRun,
      updateRunSettings,
      declineVisit,
      sendHomeVisit,
      startNextSeason,
      closeWeek,
      announceAchievements,
      startVisit,
      requestVisit,
      requestRetry,
      buyExtraTurn,
      checkoutVisit,
      soundEffects,
    ],
  );

  return (
    <SalonContext.Provider value={value}>{children}</SalonContext.Provider>
  );
}

export function useSalon(): SalonContextValue {
  const context = useContext(SalonContext);
  if (!context) {
    throw new Error("useSalon must be used within SalonProvider");
  }
  return context;
}
