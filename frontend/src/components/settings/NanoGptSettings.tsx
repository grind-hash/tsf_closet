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
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import {
  NanoGptImageModelSelect,
  NanoGptTextModelSelect,
  nanogptEditModelLabel,
  useNanogptTextModelNote,
} from "../nanogpt/NanoGptModelSelect";
import NanoGptResetCostConfirm from "../nanogpt/NanoGptResetCostConfirm";
import CommandLine from "./CommandLine";
import "./SpeechSynthesisSettings.css";
import "./SetupSection.css";
import "./NanoGptSettings.css";

const NANOGPT_KEY_PAGE_URL = "https://nano-gpt.com/api";

interface NanoGptItemProps {
  data: NanogptSettingsData;
}

export function NanoGptStatusItem() {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const view = useNanogptUsageView();
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);
  const configured = state.nanogptConfigured;
  const inUse = state.nanogptInUse;
  // 絵を NovelAI で描き、文章はまだ NanoGPT で作っていない構成。
  // 文章をすべて NanoGPT で作る使い方(推奨)への切り替え方を案内する
  const showCombinedSetup =
    configured && state.imageProvider === "novelai" && !state.nanogptTextInUse;
  const usage = nanogpt.usage;
  const hasError = view.notices.some((notice) => notice.kind === "error");
  const variant = !configured || hasError ? "error" : inUse ? "ready" : "idle";
  const title = !configured
    ? t("settings.nanogpt.statusUnset")
    : inUse
      ? t("settings.nanogpt.statusInUse")
      : t("settings.nanogpt.statusNotInUse");
  const sub = !configured
    ? t("settings.nanogpt.statusUnsetDesc")
    : inUse
      ? t("settings.nanogpt.statusInUseDesc")
      : t("settings.nanogpt.statusNotInUseDesc");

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
        className={`speech-settings__banner speech-settings__banner--${variant}`}
        role="status"
        data-testid="nanogpt-settings-status"
      >
        <span className="speech-settings__banner-indicator" aria-hidden="true">
          <span className="speech-settings__banner-dot" />
        </span>
        <span className="speech-settings__banner-body">
          <span className="speech-settings__banner-title">{title}</span>
          <span className="speech-settings__banner-sub">{sub}</span>
        </span>
      </div>

      {configured && inUse && (
        <dl
          className="nanogpt-settings__usage"
          data-testid="nanogpt-settings-usage"
        >
          <div>
            <dt>{t("settings.nanogpt.usageTokens")}</dt>
            <dd>
              {view.tokens
                ? t("settings.nanogpt.usageTokensValue", {
                    used: view.tokens.used,
                    limit: view.tokens.limit ?? "-",
                    reset: view.tokens.reset ?? "-",
                  })
                : t("settings.nanogpt.usageUnknown")}
            </dd>
          </div>
          {/* 絵を NanoGPT で描かない構成では、画像の枠は生成に関わらないので出さない */}
          {view.imagesInUse && (
            <div>
              <dt>{t("settings.nanogpt.usageImages")}</dt>
              <dd>
                {view.images
                  ? t("settings.nanogpt.usageImagesValue", {
                      remaining: view.images.remaining ?? "-",
                      limit: view.images.limit ?? "-",
                      reset: view.images.reset ?? "-",
                    })
                  : t("settings.nanogpt.usageUnknown")}
              </dd>
            </div>
          )}
          <div>
            <dt>{t("settings.nanogpt.usageCost")}</dt>
            <dd>
              {t("settings.nanogpt.usageCostValue", {
                reference: view.reference,
                charged: view.charged,
              })}
            </dd>
          </div>
          <div>
            <dt>{t("settings.nanogpt.keyKind")}</dt>
            <dd>
              {usage?.subscription_only === true
                ? t("settings.nanogpt.keySubscriptionOnly")
                : usage?.subscription_only === false
                  ? t("settings.nanogpt.keyOverflow")
                  : t("settings.nanogpt.usageUnknown")}
            </dd>
          </div>
        </dl>
      )}

      {configured && inUse && usage?.subscription_only === false && (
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
              onClick={() => void nanogpt.refresh(true)}
            >
              {t("settings.nanogpt.refresh")}
            </button>
            <button
              type="button"
              className="speech-settings__button"
              onClick={() => setResetConfirmOpen(true)}
            >
              {t("gameplay.nanogptResetCost")}
            </button>
          </div>
          <NanoGptResetCostConfirm
            open={resetConfirmOpen}
            onClose={() => setResetConfirmOpen(false)}
          />
        </>
      )}

      {!configured && (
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
            <CommandLine command="NANOGPT_API_KEY=" />
          </li>
          <li>{t("settings.configSetup.nanogpt.editStep")}</li>
          <li>{t("settings.nanogpt.restartStep")}</li>
        </ol>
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
      </div>
      <p className="settings-screen__choice-desc">{note}</p>
      {!state.nanogptInUse && (
        <p className="settings-screen__item-note">
          {t("settings.nanogpt.notInUse")}
        </p>
      )}
      {data.saveFailed && (
        <p className="settings-screen__item-note nanogpt-settings__error">
          {t("settings.nanogpt.saveFailed")}
        </p>
      )}
    </div>
  );
}

export function NanoGptImageModelItem({ data }: NanoGptItemProps) {
  const { t } = useTranslation();
  const { state } = useSettings();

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
      </div>
      <p className="settings-screen__choice-desc">
        {t("settings.nanogpt.imageModelNote", {
          model: nanogptEditModelLabel(data),
        })}
      </p>
      {state.imageProvider !== "nanogpt" && (
        <p className="settings-screen__item-note">
          {t("settings.nanogpt.imageNotInUse")}
        </p>
      )}
      {data.saveFailed && (
        <p className="settings-screen__item-note nanogpt-settings__error">
          {t("settings.nanogpt.saveFailed")}
        </p>
      )}
    </div>
  );
}
