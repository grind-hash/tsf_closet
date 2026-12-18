/**
 * 設定画面「NanoGPT」の項目。
 *
 * - NanoGptStatusItem: API キーの状態・キーの種類・利用状況と、準備の手順
 * - NanoGptTextModelItem / NanoGptImageModelItem: 生成に使うモデルの選択
 *
 * NanoGPT を使っていない構成でも隠さず、効かないことを項目の中で伝える。
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import type {
  NanogptModelKind,
  NanogptSettingsData,
} from "../../hooks/useNanogptSettings";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import { formatNanogptResetTime } from "../../utils/nanogptUsage";
import NanoGptCustomModels from "../nanogpt/NanoGptCustomModels";
import NanoGptModelPicker from "../nanogpt/NanoGptModelPickerModal";
import {
  NanoGptImageModelSelect,
  NanoGptModelAlerts,
  NanoGptModelsLoadError,
  NanoGptTextModelSelect,
  nanogptEditModelLabel,
  useNanogptImageModelNote,
  useNanogptTextModelNote,
} from "../nanogpt/NanoGptModelSelect";
import NanoGptResetCostConfirm from "../nanogpt/NanoGptResetCostConfirm";
import CommandLine from "./CommandLine";
import "./SpeechSynthesisSettings.css";
import "./SetupSection.css";
import "./NanoGptSettings.css";

const NANOGPT_KEY_PAGE_URL = "https://nano-gpt.com/api";

/** 文章をすべて NanoGPT で作る使い方(推奨)にするとき、設定ファイルに書き足す内容 */
const COMBINED_SETUP_LINES = [
  "FEELING_PROVIDER=nanogpt",
  "NANOGPT_API_KEY=",
].join("\n");

interface NanoGptItemProps {
  data: NanogptSettingsData;
}

type StatusText =
  | "statusNotUsed"
  | "statusNotUsedDesc"
  | "statusNotInUse"
  | "statusNotInUseDesc"
  | "statusNotInUseCombinedDesc"
  | "statusUnset"
  | "statusUnsetDesc"
  | "statusProblem"
  | "statusProblemDesc"
  | "statusInUse"
  | "statusInUseDesc";
type StatusKey = `settings.nanogpt.${StatusText}`;

/** 帯の色・見出し・説明。赤は「使う構成なのに生成できない」ときだけ */
function statusBanner(
  configured: boolean,
  inUse: boolean,
  hasError: boolean,
  showCombinedSetup: boolean,
): { variant: "error" | "ready" | "idle"; title: StatusKey; sub: StatusKey } {
  if (!inUse) {
    if (!configured) {
      return {
        variant: "idle",
        title: "settings.nanogpt.statusNotUsed",
        sub: "settings.nanogpt.statusNotUsedDesc",
      };
    }
    return {
      variant: "idle",
      title: "settings.nanogpt.statusNotInUse",
      // 切り替えの手順は、絵を NovelAI で描く構成のときだけ出す
      sub: showCombinedSetup
        ? "settings.nanogpt.statusNotInUseCombinedDesc"
        : "settings.nanogpt.statusNotInUseDesc",
    };
  }
  if (!configured) {
    return {
      variant: "error",
      title: "settings.nanogpt.statusUnset",
      sub: "settings.nanogpt.statusUnsetDesc",
    };
  }
  if (hasError) {
    return {
      variant: "error",
      title: "settings.nanogpt.statusProblem",
      sub: "settings.nanogpt.statusProblemDesc",
    };
  }
  return {
    variant: "ready",
    title: "settings.nanogpt.statusInUse",
    sub: "settings.nanogpt.statusInUseDesc",
  };
}

export function NanoGptStatusItem() {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const view = useNanogptUsageView();
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const configured = state.nanogptConfigured;
  const inUse = state.nanogptInUse;
  // 絵を NovelAI で描き、文章はまだ NanoGPT で作っていない構成。
  // 文章をすべて NanoGPT で作る使い方(推奨)への切り替え方を案内する
  const canSwitchToCombined =
    state.imageProvider === "novelai" && !state.nanogptTextInUse;
  // キーが設定済みなら、切り替えの行だけを別の枠で出す
  const showCombinedSetup = configured && canSwitchToCombined;
  // キーが未設定なら、キーの準備の手順に切り替えの行も含める(起動し直しを 1 回で済ませる)
  const setupIncludesCombined = !configured && canSwitchToCombined;
  const usage = nanogpt.usage;
  const hasError = view.notices.some((notice) => notice.kind === "error");
  const banner = statusBanner(configured, inUse, hasError, showCombinedSetup);
  const usageText = (value: string | null) =>
    value ??
    (view.loading
      ? t("settings.nanogpt.usageLoading")
      : t("settings.nanogpt.usageUnknown"));

  // 数字を読んだ時刻。読み直しに失敗しているときは、注意の文(notices)が失敗と時刻を
  // 伝える。手で読み直して失敗したときも同じ注意の文で伝え、自動の読み込みで読めたら消える
  const fetchedAt =
    usage && usage.fetched_at !== null && !usage.error && !nanogpt.fetchFailed
      ? formatNanogptResetTime(usage.fetched_at * 1000)
      : null;

  const refreshUsage = async () => {
    setRefreshing(true);
    try {
      await nanogpt.refresh(true);
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="settings-screen__item nanogpt-settings">
      <div className="settings-screen__item-header">
        <span className="settings-screen__item-label">
          {t("settings.nanogpt.status")}
        </span>
        <span className="settings-screen__item-desc">
          {t("settings.nanogpt.statusDesc")}
        </span>
      </div>

      <div
        className={`speech-settings__banner speech-settings__banner--${banner.variant}`}
        role="status"
        data-testid="nanogpt-settings-status"
      >
        <span className="speech-settings__banner-indicator" aria-hidden="true">
          <span className="speech-settings__banner-dot" />
        </span>
        <span className="speech-settings__banner-body">
          <span className="speech-settings__banner-title">
            {t(banner.title)}
          </span>
          <span className="speech-settings__banner-sub">{t(banner.sub)}</span>
        </span>
      </div>

      {configured && inUse && (
        <dl
          className="nanogpt-settings__usage"
          data-testid="nanogpt-settings-usage"
        >
          {/* 従量課金専用のキーでは、文章は入力トークンの枠を使わないので出さない */}
          {!view.paygOnly && (
            <div>
              <dt>{t("settings.nanogpt.usageTokens")}</dt>
              <dd>
                {usageText(
                  view.tokens &&
                    t("settings.nanogpt.usageTokensValue", {
                      used: view.tokens.used,
                      limit: view.tokens.limit ?? "-",
                      reset: view.tokens.reset ?? "-",
                    }),
                )}
              </dd>
            </div>
          )}
          {/*
            絵を NanoGPT で描かない構成では、画像の枠は生成に関わらないので出さない。
            従量課金専用のキーでは、サブスクリプションが有効で枠を読めたときだけ出す
          */}
          {view.imagesInUse && (!view.paygOnly || view.images) && (
            <div>
              <dt>{t("settings.nanogpt.usageImages")}</dt>
              <dd>
                {usageText(
                  view.images &&
                    t("settings.nanogpt.usageImagesValue", {
                      remaining: view.images.remaining ?? "-",
                      limit: view.images.limit ?? "-",
                      reset: view.images.reset ?? "-",
                    }),
                )}
              </dd>
            </div>
          )}
          <div>
            <dt>{t("settings.nanogpt.usageCost")}</dt>
            <dd>
              {view.paygOnly
                ? t("settings.nanogpt.usageCostPaygValue", {
                    charged: view.charged,
                  })
                : t("settings.nanogpt.usageCostValue", {
                    reference: view.reference,
                    charged: view.charged,
                  })}
            </dd>
          </div>
          <div>
            <dt>{t("settings.nanogpt.keyKind")}</dt>
            <dd>
              {usageText(
                view.paygOnly
                  ? t("settings.nanogpt.keyPayg")
                  : usage?.subscription_only === true
                    ? t("settings.nanogpt.keySubscriptionOnly")
                    : usage?.subscription_only === false
                      ? t("settings.nanogpt.keyOverflow")
                      : null,
              )}
            </dd>
          </div>
        </dl>
      )}

      {configured && inUse && view.paygOnly && (
        <p
          className="settings-screen__item-note"
          data-testid="nanogpt-settings-payg"
        >
          {t("settings.nanogpt.keyPaygNote")}
        </p>
      )}
      {configured &&
        inUse &&
        !view.paygOnly &&
        usage?.subscription_only === false && (
          <p
            className="settings-screen__item-note nanogpt-settings__warning"
            data-testid="nanogpt-settings-overflow"
          >
            {t("settings.nanogpt.keyOverflowWarning")}
          </p>
        )}
      {view.notices.map((notice) => (
        <p
          key={notice.text}
          className={`settings-screen__item-note nanogpt-settings__${notice.kind}`}
        >
          {notice.text}
        </p>
      ))}

      {configured && inUse && (
        <>
          <div className="speech-settings__button-group">
            <button
              type="button"
              className="speech-settings__button"
              onClick={() => void refreshUsage()}
              disabled={refreshing}
              aria-busy={refreshing}
              data-testid="nanogpt-settings-refresh"
            >
              {refreshing && (
                <span
                  className="speech-settings__spinner speech-settings__spinner--sm"
                  aria-hidden="true"
                />
              )}
              {t(
                refreshing
                  ? "settings.nanogpt.refreshing"
                  : "settings.nanogpt.refresh",
              )}
            </button>
            <button
              type="button"
              className="speech-settings__button"
              onClick={() => setResetConfirmOpen(true)}
            >
              {t("gameplay.nanogptResetCost")}
            </button>
          </div>
          {/* 読めているときは、いつの数字かを添える(読めていないときは注意の文が伝える) */}
          {fetchedAt && (
            <p
              className="settings-screen__choice-desc"
              role="status"
              data-testid="nanogpt-settings-refresh-result"
            >
              {t("settings.nanogpt.refreshDone", { time: fetchedAt })}
            </p>
          )}
          <NanoGptResetCostConfirm
            open={resetConfirmOpen}
            onClose={() => setResetConfirmOpen(false)}
          />
        </>
      )}

      {!configured && (
        <>
          {setupIncludesCombined && (
            <>
              <p
                className="settings-screen__choice-desc"
                data-testid="nanogpt-settings-setup-combined"
              >
                {t("settings.nanogpt.setupCombinedIntro")}
              </p>
              <p className="settings-screen__choice-desc">
                {t("settings.nanogpt.combinedIntro")}
              </p>
            </>
          )}
          <ol className="setup-section__steps">
            <li>
              {t("settings.configSetup.nanogpt.keyStep")}
              <div>
                <a
                  className="speech-settings__button setup-section__link"
                  href={NANOGPT_KEY_PAGE_URL}
                  target="_blank"
                  rel="noreferrer"
                >
                  {t("settings.configSetup.nanogpt.openKeyPage")}
                </a>
              </div>
            </li>
            <li>
              {t("settings.configSetup.fileStep")}
              <CommandLine
                command={
                  setupIncludesCombined
                    ? COMBINED_SETUP_LINES
                    : "NANOGPT_API_KEY="
                }
              />
            </li>
            <li>{t("settings.configSetup.nanogpt.editStep")}</li>
            <li>
              {t(
                setupIncludesCombined
                  ? "settings.nanogpt.setupCombinedRestartStep"
                  : "settings.nanogpt.restartStep",
              )}
            </li>
          </ol>
          {setupIncludesCombined && (
            <p className="settings-screen__choice-desc">
              {t("settings.nanogpt.setupCombinedNote")}
            </p>
          )}
        </>
      )}

      {showCombinedSetup && (
        <fieldset
          className="nanogpt-settings__combined"
          data-testid="nanogpt-settings-combined"
        >
          <legend className="nanogpt-settings__combined-title">
            {t("settings.nanogpt.combinedTitle")}
          </legend>
          <p className="settings-screen__choice-desc">
            {t("settings.nanogpt.combinedIntro")}
          </p>
          <ol className="setup-section__steps">
            <li>
              {t("settings.configSetup.fileStep")}
              <CommandLine command="FEELING_PROVIDER=nanogpt" />
            </li>
            <li>{t("settings.nanogpt.combinedRestartStep")}</li>
          </ol>
          <p className="settings-screen__choice-desc">
            {t("settings.nanogpt.combinedNote")}
          </p>
        </fieldset>
      )}

      <p className="settings-screen__choice-desc">
        {t("settings.configSetup.nanogpt.note")}
      </p>
    </div>
  );
}

/** モデルを選んだあと、保存が終わるまでの表示(保存の失敗は NanoGptModelAlerts が伝える) */
function ModelSaveState({
  data,
  kind,
}: NanoGptItemProps & { kind: NanogptModelKind }) {
  const { t } = useTranslation();
  if (data.saving !== kind) return null;
  return (
    <p
      className="settings-screen__item-note nanogpt-settings__saving"
      role="status"
    >
      <span
        className="speech-settings__spinner speech-settings__spinner--sm"
        aria-hidden="true"
      />
      {t("settings.nanogpt.saving")}
    </p>
  );
}

export function NanoGptTextModelItem({ data }: NanoGptItemProps) {
  const { t } = useTranslation();
  const { state } = useSettings();
  const note = useNanogptTextModelNote(data);

  return (
    <div className="settings-screen__item nanogpt-settings__model">
      <div className="settings-screen__toggle-info">
        <span className="settings-screen__item-label">
          {t("settings.nanogpt.textModel")}
        </span>
        <span className="settings-screen__item-desc">
          {t("settings.nanogpt.textModelDesc")}
        </span>
      </div>
      <div className="settings-screen__select-wrapper">
        <NanoGptTextModelSelect
          data={data}
          className="settings-screen__select"
          testId="nanogpt-text-model"
        />
        {/* 項目は 2 列の格子になるので、ボタンは選択欄と同じマスに入れる */}
        <NanoGptModelPicker
          kind="text"
          data={data}
          buttonClassName="speech-settings__button nanogpt-picker-open"
          testId="nanogpt-text-model-picker"
        />
        <NanoGptCustomModels
          kind="text"
          data={data}
          testId="nanogpt-text-model-custom"
        />
      </div>
      <NanoGptModelsLoadError
        data={data}
        className="settings-screen__item-note nanogpt-settings__error nanogpt-settings__models-error"
        buttonClassName="speech-settings__button"
        testId="nanogpt-text-model-load-error"
      />
      <NanoGptModelAlerts
        data={data}
        kind="text"
        warningClassName="settings-screen__item-note nanogpt-settings__warning"
        errorClassName="settings-screen__item-note nanogpt-settings__error"
        testId="nanogpt-text-model"
      />
      <p className="settings-screen__choice-desc">{note}</p>
      {!state.nanogptInUse && (
        <p className="settings-screen__item-note">
          {t("settings.nanogpt.notInUse")}
        </p>
      )}
      <ModelSaveState data={data} kind="text" />
    </div>
  );
}

export function NanoGptImageModelItem({ data }: NanoGptItemProps) {
  const { t } = useTranslation();
  const { state } = useSettings();
  const note = useNanogptImageModelNote(
    data,
    t("settings.nanogpt.imageModelNote", {
      model: nanogptEditModelLabel(data),
    }),
  );

  return (
    <div className="settings-screen__item nanogpt-settings__model">
      <div className="settings-screen__toggle-info">
        <span className="settings-screen__item-label">
          {t("settings.nanogpt.imageModel")}
        </span>
        <span className="settings-screen__item-desc">
          {t("settings.nanogpt.imageModelDesc")}
        </span>
      </div>
      <div className="settings-screen__select-wrapper">
        <NanoGptImageModelSelect
          data={data}
          className="settings-screen__select"
          testId="nanogpt-image-model"
        />
        <NanoGptModelPicker
          kind="image"
          data={data}
          buttonClassName="speech-settings__button nanogpt-picker-open"
          testId="nanogpt-image-model-picker"
        />
        <NanoGptCustomModels
          kind="image"
          data={data}
          testId="nanogpt-image-model-custom"
        />
      </div>
      <NanoGptModelsLoadError
        data={data}
        className="settings-screen__item-note nanogpt-settings__error nanogpt-settings__models-error"
        buttonClassName="speech-settings__button"
        testId="nanogpt-image-model-load-error"
      />
      <NanoGptModelAlerts
        data={data}
        kind="image"
        warningClassName="settings-screen__item-note nanogpt-settings__warning"
        errorClassName="settings-screen__item-note nanogpt-settings__error"
        testId="nanogpt-image-model"
      />
      <p className="settings-screen__choice-desc">{note}</p>
      {state.imageProvider !== "nanogpt" && (
        <p className="settings-screen__item-note">
          {t("settings.nanogpt.imageNotInUse")}
        </p>
      )}
      <ModelSaveState data={data} kind="image" />
    </div>
  );
}
