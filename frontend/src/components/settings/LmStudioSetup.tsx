/**
 * 設定画面「補助の文章生成」の中の「LM Studio の準備」。送り先に LM Studio を
 * 送り先の一覧の 1 行として出し、選んでいるあいだだけ準備の欄を開く(SetupSection)。
 *
 * LM Studio を動かす場所(この PC / LAN 内の別の PC)ごとに手順を出し、「準備する」が
 * ここからできる段(サーバーの起動・モデルのダウンロード・読み込み・確認の生成)を
 * 順に行う。ここからできない段は、実行するコマンドか LM Studio での操作を文章で示す。
 * 確認の生成が通るとサーバー側でモデルが保存され、送り先として使える状態になる。
 */
import {
  type ReactNode,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import {
  downloadLmStudioModel,
  getLmStudioStatus,
  type LmStudioDownload,
  type LmStudioLoadResult,
  type LmStudioServerState,
  type LmStudioStatus,
  loadLmStudioModel,
  startLmStudioServer,
  testLmStudioGeneration,
} from "../../apis/lmstudio";
import {
  type LmStudioMode,
  type UserSettingsUpdate,
  updateUserSettings,
} from "../../apis/settings";
import { useSettings } from "../../contexts/SettingsContext";
import type { TranslationKey } from "../../i18n";
import { ApiError } from "../../utils/http";
import CommandLine from "./CommandLine";
import SettingsChoice from "./SettingsChoice";
import SetupSection, { type SetupChoice } from "./SetupSection";
import "./SpeechSynthesisSettings.css";
import "./LmStudioSetup.css";

interface LmStudioSetupProps {
  /** 一覧の行としての送り先(選んでいるかは、欄を開くかどうかと「利用できます」の補足に使う) */
  choice: SetupChoice;
  /** 送り先として使えるかどうかが変わりうる保存のあとに呼ぶ */
  onChanged: () => void;
  /** ダウンロード中に状態を読み直す間隔(ミリ秒) */
  pollIntervalMs?: number;
}

type SetupAction =
  | "saving"
  | "checking"
  | "starting"
  | "downloading"
  | "loading"
  | "testing";

type StepState = "done" | "active" | "todo";

interface SetupStep {
  id: string;
  title: string;
  state: StepState;
  body?: ReactNode;
}

interface SetupFailure {
  code: string;
  message: string;
}

/** 準備を途中で止める理由(API の失敗以外)。code は errors.* の文言を選ぶ */
class SetupStop extends Error {
  readonly code: string;

  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

const ACTION_KEYS: Record<SetupAction, TranslationKey> = {
  saving: "settings.lmstudio.actionSaving",
  checking: "settings.lmstudio.actionChecking",
  starting: "settings.lmstudio.actionStarting",
  downloading: "settings.lmstudio.actionDownloading",
  loading: "settings.lmstudio.actionLoading",
  testing: "settings.lmstudio.actionTesting",
};

/** サーバーに届かない状態で準備を止めるときの理由 */
const SERVER_STOP_CODES: Record<Exclude<LmStudioServerState, "ok">, string> = {
  unreachable: "lmstudio_unreachable",
  timeout: "lmstudio_timeout",
  unauthorized: "lmstudio_unauthorized",
  not_configured: "lmstudio_not_configured",
  error: "lmstudio_unexpected",
};

/** 速さの目安として載せる実測(通常プレイで指示を送ってから絵が出るまで。参考値) */
const SPEED_GUIDE: {
  id: string;
  model: string;
  time: TranslationKey;
  spec: TranslationKey;
  note?: TranslationKey;
}[] = [
  {
    id: "roomy",
    model: "google/gemma-4-e4b",
    time: "settings.lmstudio.speedGuideRoomyTime",
    spec: "settings.lmstudio.speedGuideRoomySpec",
  },
  {
    id: "gpu",
    model: "google/gemma-4-e4b",
    time: "settings.lmstudio.speedGuideGpuTime",
    spec: "settings.lmstudio.speedGuideGpuSpec",
  },
  {
    id: "cpu",
    model: "google/gemma-4-e4b",
    time: "settings.lmstudio.speedGuideCpuTime",
    spec: "settings.lmstudio.speedGuideCpuSpec",
  },
  {
    id: "igpu",
    model: "google/gemma-4-e4b",
    time: "settings.lmstudio.speedGuideIgpuTime",
    spec: "settings.lmstudio.speedGuideIgpuSpec",
  },
  {
    id: "small",
    model: "google/gemma-3-1b",
    time: "settings.lmstudio.speedGuideSmallTime",
    spec: "settings.lmstudio.speedGuideSmallSpec",
    note: "settings.lmstudio.speedGuideSmallNote",
  },
];

/** コマンドに埋め込んでよいモデル名(カタログの識別子の形) */
const SAFE_MODEL_ID = /^[\w.\-/:@]+$/;

function failureFrom(error: unknown): SetupFailure {
  if (error instanceof SetupStop) {
    return { code: error.code, message: "" };
  }
  if (error instanceof ApiError && error.code) {
    return { code: error.code, message: error.message };
  }
  return {
    code: "unknown",
    message: error instanceof Error ? error.message : String(error),
  };
}

function gigabytes(bytes: number): string {
  return (bytes / 1_000_000_000).toFixed(1);
}

export default function LmStudioSetup({
  choice,
  onChanged,
  pollIntervalMs = 2000,
}: LmStudioSetupProps) {
  const { t, i18n } = useTranslation();
  const { refreshNovelaiTextPolicy } = useSettings();
  const [status, setStatus] = useState<LmStudioStatus | null>(null);
  const [statusFailed, setStatusFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [action, setAction] = useState<SetupAction | null>(null);
  const [failure, setFailure] = useState<SetupFailure | null>(null);
  // null のあいだは、保存済みのモデル(無ければおすすめ)を選んでいる扱い
  const [modelChoice, setModelChoice] = useState<string | null>(null);
  // null のあいだは、保存済みの URL を表示する
  const [urlDraft, setUrlDraft] = useState<string | null>(null);
  const [savedUrl, setSavedUrl] = useState("");
  const [tokenDraft, setTokenDraft] = useState("");
  const [loadResult, setLoadResult] = useState<LmStudioLoadResult | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const refresh = useCallback(async () => {
    const next = await getLmStudioStatus();
    if (mountedRef.current) {
      setStatus(next);
      setStatusFailed(false);
      if (next.mode === "remote") setSavedUrl(next.base_url);
    }
    return next;
  }, []);

  useEffect(() => {
    void refresh().catch(() => {
      if (mountedRef.current) setStatusFailed(true);
    });
  }, [refresh]);

  // 送り先として使えるかどうかが変わったことを、項目と NovelAI の方針の判定へ伝える
  const notifyChanged = useCallback(() => {
    onChanged();
    void refreshNovelaiTextPolicy();
  }, [onChanged, refreshNovelaiTextPolicy]);

  const mode: LmStudioMode = status?.mode ?? "local";
  const isLocal = mode === "local";
  const target = status?.context_length_target ?? 16384;
  const recommended = status?.recommended_model ?? "";
  const chosenModel = modelChoice ?? (status?.model || recommended);
  const modelInfo = status?.models.find((item) => item.id === chosenModel);
  const download: LmStudioDownload | null =
    status?.download && status.download.model === chosenModel
      ? status.download
      : null;
  const downloadActive = download?.status === "downloading";

  // 準備の外(画面を開き直したときなど)でも、ダウンロード中は進み具合を読み直す
  // biome-ignore lint/correctness/useExhaustiveDependencies: status が変わるたびに次の読み直しを予約する
  useEffect(() => {
    if (busy || !downloadActive) return;
    const id = window.setTimeout(() => {
      void refresh().catch(() => undefined);
    }, pollIntervalMs);
    return () => window.clearTimeout(id);
  }, [busy, downloadActive, status, refresh, pollIntervalMs]);

  // LM Studio を入れに別のウィンドウへ移って戻ったとき、押さなくても表示が追いつくよう読み直す
  useEffect(() => {
    if (busy) return;
    const recheck = () => {
      void refresh()
        .then((next) => {
          if (!mountedRef.current || !status) return;
          // 状態が変わったら、前の失敗の表示は古いので消す
          if (
            next.cli_found !== status.cli_found ||
            next.server !== status.server
          ) {
            setFailure(null);
          }
        })
        .catch(() => undefined);
    };
    window.addEventListener("focus", recheck);
    return () => window.removeEventListener("focus", recheck);
  }, [busy, status, refresh]);

  const errorText = (item: SetupFailure): string => {
    const key = `settings.lmstudio.errors.${item.code}`;
    return i18n.exists(key)
      ? t(key as TranslationKey, { message: item.message })
      : t("settings.lmstudio.errors.unknown", {
          message: item.message || item.code,
        });
  };

  /** 入力中の URL とトークンを保存する。変わっていなければ何もしない */
  const commitDrafts = async () => {
    const update: UserSettingsUpdate = {};
    const url = urlDraft?.trim();
    if (!isLocal && url !== undefined && url !== savedUrl) {
      update.lmstudio_base_url = url;
    }
    const token = tokenDraft.trim();
    if (token) update.lmstudio_api_key = token;
    if (Object.keys(update).length === 0) return;
    const saved = await updateUserSettings(update);
    if (!mountedRef.current) return;
    setSavedUrl(saved.lmstudio_base_url ?? "");
    setUrlDraft(null);
    setTokenDraft("");
    notifyChanged();
  };

  /** 処理中の表示にして operation を行う。失敗は理由を表示する */
  const run = async (
    first: SetupAction,
    operation: () => Promise<void>,
  ): Promise<void> => {
    if (busy) return;
    setBusy(true);
    setAction(first);
    setFailure(null);
    try {
      await operation();
    } catch (error) {
      if (mountedRef.current) setFailure(failureFrom(error));
      // 途中まで進んだ分を表示へ反映する
      await refresh().catch(() => undefined);
    } finally {
      if (mountedRef.current) {
        setBusy(false);
        setAction(null);
      }
    }
  };

  const handleModeChange = (next: LmStudioMode) => {
    if (!status || next === status.mode) return;
    void run("saving", async () => {
      const saved = await updateUserSettings({ lmstudio_mode: next });
      setSavedUrl(saved.lmstudio_base_url ?? "");
      setUrlDraft(null);
      setModelChoice(null);
      setLoadResult(null);
      setAction("checking");
      await refresh();
      // 場所を変えると準備し直しになる(保存済みのモデルが消える)
      notifyChanged();
    });
  };

  const handleRefresh = () => {
    void run("saving", async () => {
      await commitDrafts();
      setAction("checking");
      await refresh();
    });
  };

  const handleClearToken = () => {
    void run("saving", async () => {
      await updateUserSettings({ lmstudio_api_key: "" });
      setTokenDraft("");
      setAction("checking");
      await refresh();
    });
  };

  /** ダウンロードが済むまで待つ。進み具合は refresh が表示へ反映する */
  const waitForDownload = async (model: string) => {
    while (mountedRef.current) {
      await new Promise((resolve) =>
        window.setTimeout(resolve, pollIntervalMs),
      );
      const current = await refresh();
      const job = current.download?.model === model ? current.download : null;
      if (job?.status === "completed") return;
      if (job?.status === "paused") {
        throw new SetupStop("lmstudio_download_paused");
      }
      if (job?.status === "failed") {
        throw new SetupStop("lmstudio_download_failed");
      }
      if (!job) {
        // ジョブが見えなくなった(LM Studio の再起動など)。モデルがあれば済んでいる
        if (current.models.some((item) => item.id === model)) return;
        throw new SetupStop("lmstudio_download_failed");
      }
    }
  };

  const handlePrepare = () => {
    void run("saving", async () => {
      setLoadResult(null);
      await commitDrafts();
      setAction("checking");
      let current = await refresh();
      if (
        current.mode === "local" &&
        (current.server === "unreachable" || current.server === "timeout")
      ) {
        setAction("starting");
        await startLmStudioServer();
        current = await refresh();
      }
      if (current.server !== "ok") {
        throw new SetupStop(SERVER_STOP_CODES[current.server]);
      }

      const model = modelChoice ?? (current.model || current.recommended_model);
      if (!current.models.some((item) => item.id === model)) {
        if (!current.manageable) {
          throw new SetupStop("lmstudio_download_unsupported");
        }
        setAction("downloading");
        const started = await downloadLmStudioModel(model);
        if (started.status !== "already_downloaded") {
          await refresh();
          await waitForDownload(model);
        }
      }
      if (!mountedRef.current) return;

      setAction("loading");
      const loaded = await loadLmStudioModel(model);
      if (mountedRef.current) setLoadResult(loaded);

      setAction("testing");
      await testLmStudioGeneration(model);
      await refresh();
      // 確認の生成が通るとモデルが保存され、送り先として使えるようになる
      notifyChanged();
    });
  };

  // ── 表示 ──────────────────────────────────────────────

  const server = status?.server ?? null;
  const reachable = server === "ok" || server === "unauthorized";
  const ready = Boolean(status?.ready) && status?.model === chosenModel;
  const downloaded = Boolean(modelInfo);
  const expectedLength = Math.min(
    target,
    modelInfo?.max_context_length ?? target,
  );
  const loadedLength = modelInfo?.loaded
    ? (modelInfo.context_length ?? null)
    : null;
  const loadedEnough =
    Boolean(modelInfo?.loaded) && (loadedLength ?? 0) >= expectedLength;
  const loadDone = ready || loadedEnough;
  const reducedLength =
    loadedLength !== null && loadedLength < target ? loadedLength : null;

  const stepState = (done: boolean, ...actions: SetupAction[]): StepState => {
    if (busy && action && actions.includes(action)) return "active";
    return done ? "done" : "todo";
  };

  const progressText = (job: LmStudioDownload): string | null => {
    if (job.status === "paused")
      return t("settings.lmstudio.stepDownloadPaused");
    if (
      job.status !== "downloading" ||
      job.downloaded_bytes === null ||
      !job.total_size_bytes
    ) {
      return null;
    }
    return t("settings.lmstudio.stepDownloadProgress", {
      percent: Math.floor((job.downloaded_bytes / job.total_size_bytes) * 100),
      done: gigabytes(job.downloaded_bytes),
      total: gigabytes(job.total_size_bytes),
    });
  };
  const downloadProgress = download ? progressText(download) : null;

  const downloadPageLink = status && (
    <a
      className="speech-settings__button lmstudio-setup__link"
      href={status.download_page_url}
      target="_blank"
      rel="noreferrer"
    >
      {t("settings.lmstudio.openDownloadPage")}
    </a>
  );

  const tokenStateKey: TranslationKey =
    status?.api_key_source === "settings"
      ? "settings.lmstudio.tokenSet"
      : status?.api_key_source === "env"
        ? "settings.lmstudio.tokenFromEnv"
        : "settings.lmstudio.tokenUnset";
  const tokenField = (
    <div className="lmstudio-setup__field">
      <label className="lmstudio-setup__label" htmlFor="lmstudio-token">
        {t("settings.lmstudio.token")}
        <span className="lmstudio-setup__state">{t(tokenStateKey)}</span>
      </label>
      <div className="lmstudio-setup__inline">
        <input
          id="lmstudio-token"
          className="speech-settings__input"
          type="password"
          autoComplete="off"
          spellCheck={false}
          maxLength={255}
          disabled={busy}
          value={tokenDraft}
          placeholder={t(
            status?.api_key_source === "settings"
              ? "settings.lmstudio.tokenPlaceholderSet"
              : "settings.lmstudio.tokenPlaceholder",
          )}
          onChange={(event) => setTokenDraft(event.target.value)}
        />
        <button
          type="button"
          className="speech-settings__button"
          disabled={busy || !tokenDraft.trim()}
          onClick={handleRefresh}
        >
          {t("settings.lmstudio.tokenSave")}
        </button>
        {status?.api_key_source === "settings" && (
          <button
            type="button"
            className="speech-settings__button"
            disabled={busy}
            onClick={handleClearToken}
          >
            {t("settings.lmstudio.tokenClear")}
          </button>
        )}
      </div>
      <p className="lmstudio-setup__text">{t("settings.lmstudio.tokenHint")}</p>
    </div>
  );

  const commonSteps: SetupStep[] = [
    {
      id: "download",
      title: t("settings.lmstudio.stepDownload"),
      state: stepState(downloaded, "downloading"),
      body: (
        <>
          {!downloaded && (
            <p className="lmstudio-setup__text">
              {t("settings.lmstudio.stepDownloadDesc")}
            </p>
          )}
          {downloadProgress && (
            <p className="lmstudio-setup__progress">{downloadProgress}</p>
          )}
        </>
      ),
    },
    {
      id: "load",
      title: t("settings.lmstudio.stepLoad"),
      state: stepState(loadDone, "loading"),
      body: (
        <p className="lmstudio-setup__text">
          {reducedLength !== null
            ? t("settings.lmstudio.stepLoadReduced", { length: reducedLength })
            : t("settings.lmstudio.stepLoadDesc", { length: target })}
        </p>
      ),
    },
    {
      id: "test",
      title: t("settings.lmstudio.stepTest"),
      state: stepState(ready, "testing"),
      body: !ready && (
        <p className="lmstudio-setup__text">
          {t("settings.lmstudio.stepTestDesc")}
        </p>
      ),
    },
  ];

  const steps: SetupStep[] = isLocal
    ? [
        {
          id: "install",
          title: t("settings.lmstudio.stepInstallLocal"),
          state: stepState(Boolean(status?.cli_found) || reachable),
          body: !(status?.cli_found || reachable) && (
            <>
              <p className="lmstudio-setup__text">
                {t("settings.lmstudio.stepInstallLocalDesc")}
              </p>
              {downloadPageLink}
            </>
          ),
        },
        {
          id: "server",
          title: t("settings.lmstudio.stepServerLocal"),
          state: stepState(reachable, "starting"),
          body: !reachable && (
            <p className="lmstudio-setup__text">
              {t("settings.lmstudio.stepServerLocalDesc")}
            </p>
          ),
        },
        ...commonSteps,
      ]
    : [
        {
          id: "install",
          title: t("settings.lmstudio.stepInstallRemote"),
          state: stepState(reachable),
          body: !reachable && downloadPageLink,
        },
        {
          id: "server",
          title: t("settings.lmstudio.stepServerRemote"),
          state: stepState(reachable),
          body: (
            <>
              <p className="lmstudio-setup__text">
                {t("settings.lmstudio.stepServerRemoteDesc")}
              </p>
              <CommandLine command="lms server start --bind 0.0.0.0 --port 1234" />
            </>
          ),
        },
        {
          id: "auth",
          title: t("settings.lmstudio.stepAuthRemote"),
          state: stepState(
            server === "ok" && status?.api_key_source !== "none",
          ),
          body: (
            <>
              <p className="lmstudio-setup__text">
                {t("settings.lmstudio.stepAuthRemoteDesc")}
              </p>
              <p className="lmstudio-setup__text">
                {t("settings.lmstudio.stepAuthRemoteNote")}
              </p>
            </>
          ),
        },
        {
          id: "connect",
          title: t("settings.lmstudio.stepConnectRemote"),
          state: stepState(server === "ok"),
          body: (
            <>
              <div className="lmstudio-setup__field">
                <label className="lmstudio-setup__label" htmlFor="lmstudio-url">
                  {t("settings.lmstudio.url")}
                </label>
                <input
                  id="lmstudio-url"
                  className="speech-settings__input"
                  type="text"
                  inputMode="url"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={255}
                  disabled={busy}
                  value={urlDraft ?? savedUrl}
                  placeholder={t("settings.lmstudio.urlPlaceholder")}
                  onChange={(event) => setUrlDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") handleRefresh();
                  }}
                />
                <p className="lmstudio-setup__text">
                  {t("settings.lmstudio.urlHint")}
                </p>
              </div>
              {tokenField}
            </>
          ),
        },
        ...commonSteps,
      ];

  let bannerVariant: "busy" | "error" | "ready" | "idle" = "idle";
  let bannerTitle = t("settings.lmstudio.bannerChecking");
  let bannerSub = "";
  // 失敗したときに、やり直し方を添える
  let bannerHint = "";
  if (busy) {
    bannerVariant = "busy";
    bannerTitle = t("settings.lmstudio.bannerBusy");
    bannerSub = [
      action ? t(ACTION_KEYS[action]) : "",
      action === "downloading" ? downloadProgress : null,
    ]
      .filter(Boolean)
      .join(" ");
  } else if (failure) {
    bannerVariant = "error";
    bannerTitle = t("settings.lmstudio.bannerFailed");
    bannerSub = errorText(failure);
    bannerHint = t("settings.lmstudio.bannerFailedHint");
  } else if (!status) {
    if (statusFailed) {
      bannerVariant = "error";
      bannerTitle = t("settings.lmstudio.bannerFailed");
      bannerHint = t("settings.lmstudio.bannerFailedHint");
    }
  } else if (server === "not_configured") {
    bannerTitle = t("settings.lmstudio.bannerNeedsUrl");
    bannerSub = t("settings.lmstudio.bannerNeedsUrlDesc");
  } else if (server === "unreachable" || server === "timeout") {
    if (!isLocal) {
      bannerTitle = t("settings.lmstudio.bannerUnreachable");
      bannerSub = t("settings.lmstudio.bannerUnreachableDesc");
    } else if (status.cli_found === false) {
      bannerTitle = t("settings.lmstudio.bannerNotInstalled");
      bannerSub = t("settings.lmstudio.bannerNotInstalledDesc");
    } else {
      bannerTitle = t("settings.lmstudio.bannerStopped");
      bannerSub = t("settings.lmstudio.bannerStoppedDesc");
    }
  } else if (server === "unauthorized") {
    bannerVariant = "error";
    bannerTitle = t("settings.lmstudio.bannerUnauthorized");
    bannerSub = t(
      status.api_key_source === "none"
        ? "settings.lmstudio.bannerUnauthorizedNoToken"
        : "settings.lmstudio.bannerUnauthorizedWrongToken",
    );
  } else if (server === "error") {
    bannerVariant = "error";
    bannerTitle = t("settings.lmstudio.bannerUnexpected");
    bannerSub = t("settings.lmstudio.bannerUnexpectedDesc");
  } else if (ready) {
    bannerVariant = "ready";
    bannerTitle = t("settings.lmstudio.bannerReady");
    bannerSub = [
      loadedLength !== null
        ? t("settings.lmstudio.bannerReadyDesc", {
            model: chosenModel,
            length: loadedLength,
          })
        : t("settings.lmstudio.bannerReadyDescNoLength", {
            model: chosenModel,
          }),
      choice.selected ? "" : t("settings.lmstudio.bannerReadyNotSelected"),
    ]
      .filter(Boolean)
      .join(" ");
  } else if (downloadActive) {
    bannerVariant = "busy";
    bannerTitle = t("settings.lmstudio.bannerDownloading");
    bannerSub = downloadProgress ?? "";
  } else {
    bannerTitle = t("settings.lmstudio.bannerIncomplete");
    bannerSub = t("settings.lmstudio.bannerIncompleteDesc");
  }

  // 選択欄: おすすめ・保存済み・サーバーにあるモデル(重複は除く)
  const modelIds = Array.from(
    new Set(
      [
        recommended,
        status?.model ?? "",
        ...(status?.models.map((item) => item.id) ?? []),
      ].filter(Boolean),
    ),
  );
  const commandModel = SAFE_MODEL_ID.test(chosenModel)
    ? chosenModel
    : recommended;
  const manualCommands = [
    ...(isLocal ? ["lms server start --port 1234"] : []),
    `lms get ${commandModel} -y`,
    `lms load ${commandModel} -c ${target} -y`,
  ];
  const stateLabels: Record<StepState, TranslationKey> = {
    done: "settings.lmstudio.stepStateDone",
    active: "settings.lmstudio.stepStateActive",
    todo: "settings.lmstudio.stepStateTodo",
  };

  return (
    <SetupSection
      className="lmstudio-setup"
      choice={choice}
      setupTitle={t("settings.lmstudio.title")}
      status={bannerTitle}
      variant={bannerVariant}
    >
      <p className="lmstudio-setup__text">{t("settings.lmstudio.intro")}</p>

      <details className="speech-settings__details">
        <summary className="speech-settings__details-summary">
          {t("settings.lmstudio.speedGuideSummary")}
        </summary>
        <p className="lmstudio-setup__text">
          {t("settings.lmstudio.speedGuideDesc")}
        </p>
        <ul className="lmstudio-setup__speed-list">
          {SPEED_GUIDE.map((item) => (
            <li key={item.id} className="lmstudio-setup__speed-item">
              <span className="lmstudio-setup__speed-time">{t(item.time)}</span>
              <span className="lmstudio-setup__speed-body">
                <span className="lmstudio-setup__speed-model">
                  {t(
                    item.model === recommended
                      ? "settings.lmstudio.speedGuideModelDefault"
                      : "settings.lmstudio.speedGuideModel",
                    { model: item.model },
                  )}
                </span>
                <span className="lmstudio-setup__text">{t(item.spec)}</span>
                {item.note && (
                  <span className="lmstudio-setup__text">{t(item.note)}</span>
                )}
              </span>
            </li>
          ))}
        </ul>
        <p className="lmstudio-setup__text">
          {t("settings.lmstudio.speedGuideOtherModel")}
        </p>
      </details>

      <div className="lmstudio-setup__field">
        <span className="lmstudio-setup__label">
          {t("settings.lmstudio.location")}
        </span>
        <SettingsChoice
          name="lmstudioMode"
          label={t("settings.lmstudio.location")}
          value={mode}
          disabled={busy || !status}
          options={[
            {
              id: "local",
              label: t("settings.lmstudio.locationLocal"),
              description: t("settings.lmstudio.locationLocalDesc"),
            },
            {
              id: "remote",
              label: t("settings.lmstudio.locationRemote"),
              description: t("settings.lmstudio.locationRemoteDesc"),
            },
          ]}
          onChange={handleModeChange}
        />
      </div>

      <div
        className={`speech-settings__banner speech-settings__banner--${bannerVariant}`}
        role="status"
        aria-live="polite"
      >
        <span className="speech-settings__banner-indicator" aria-hidden="true">
          {bannerVariant === "busy" ? (
            <span className="speech-settings__spinner" />
          ) : (
            <span className="speech-settings__banner-dot" />
          )}
        </span>
        <span className="speech-settings__banner-body">
          <span className="speech-settings__banner-title">{bannerTitle}</span>
          {bannerSub && (
            <span className="speech-settings__banner-sub">{bannerSub}</span>
          )}
          {bannerHint && (
            <span className="speech-settings__banner-sub">{bannerHint}</span>
          )}
        </span>
      </div>

      <div className="lmstudio-setup__field">
        <label className="lmstudio-setup__label" htmlFor="lmstudio-model">
          {t("settings.lmstudio.model")}
        </label>
        <div className="settings-screen__select-wrapper">
          <select
            id="lmstudio-model"
            className="settings-screen__select"
            disabled={busy || !status}
            value={chosenModel}
            onChange={(event) => {
              setModelChoice(event.target.value);
              setLoadResult(null);
              setFailure(null);
            }}
          >
            {modelIds.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </div>
        {/* 選択欄は狭い画面で文字が切れるので、おすすめかどうかは欄の外に書く */}
        {recommended && (
          <p className="lmstudio-setup__text">
            {chosenModel === recommended
              ? t("settings.lmstudio.modelIsRecommended")
              : t("settings.lmstudio.modelRecommendedIs", {
                  name: recommended,
                })}
          </p>
        )}
      </div>

      <p className="lmstudio-setup__steps-title">
        {t("settings.lmstudio.stepsTitle")}
      </p>
      <ol className="lmstudio-setup__steps">
        {steps.map((step, index) => (
          <li
            key={step.id}
            className={`lmstudio-setup__step lmstudio-setup__step--${step.state}`}
          >
            <span className="lmstudio-setup__step-mark" aria-hidden="true">
              {step.state === "active" ? (
                <span className="speech-settings__spinner speech-settings__spinner--sm" />
              ) : step.state === "done" ? (
                <span className="lmstudio-setup__check" />
              ) : (
                index + 1
              )}
            </span>
            <div className="lmstudio-setup__step-body">
              <p className="lmstudio-setup__step-title">
                {step.title}
                <span className="lmstudio-setup__sr-only">
                  {` (${t(stateLabels[step.state])})`}
                </span>
              </p>
              {step.body}
            </div>
          </li>
        ))}
      </ol>
      {loadResult?.reduced && loadResult.context_length !== null && (
        <p className="settings-screen__item-note">
          {t("settings.lmstudio.stepLoadReduced", {
            length: loadResult.context_length,
          })}
        </p>
      )}

      {isLocal && (
        // 認証で止まっているときは、開いた状態で出す
        <details
          className="speech-settings__details"
          open={server === "unauthorized" ? true : undefined}
        >
          <summary className="speech-settings__details-summary">
            {t("settings.lmstudio.localAuthSummary")}
          </summary>
          <p className="lmstudio-setup__text">
            {t("settings.lmstudio.localAuthHint")}
          </p>
          {tokenField}
        </details>
      )}

      <div className="lmstudio-setup__actions">
        <button
          type="button"
          className="speech-settings__button speech-settings__button--primary speech-settings__button--block"
          disabled={busy || !status}
          onClick={handlePrepare}
        >
          {busy ? (
            <span className="speech-settings__button-loading">
              <span
                className="speech-settings__spinner speech-settings__spinner--sm"
                aria-hidden="true"
              />
              {t("settings.lmstudio.processing")}
            </span>
          ) : (
            t("settings.lmstudio.prepare")
          )}
        </button>
        <button
          type="button"
          className="speech-settings__button"
          disabled={busy}
          onClick={handleRefresh}
        >
          {t("settings.lmstudio.refresh")}
        </button>
      </div>

      <details className="speech-settings__details">
        <summary className="speech-settings__details-summary">
          {t("settings.lmstudio.manualSummary")}
        </summary>
        <p className="lmstudio-setup__text">
          {t(
            isLocal
              ? "settings.lmstudio.manualLocalDesc"
              : "settings.lmstudio.manualRemoteDesc",
          )}
        </p>
        {manualCommands.map((command) => (
          <CommandLine key={command} command={command} />
        ))}
      </details>
    </SetupSection>
  );
}
