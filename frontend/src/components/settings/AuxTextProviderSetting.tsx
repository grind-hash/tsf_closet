/**
 * 設定画面「補助の文章生成」。本文以外で NovelAI へ送っている文章生成
 * (計画・判定・画像用のタグへの変換・要約・JSON の修復など)の送り先を選ぶ。
 * 送り先は一覧から選ぶ。どの送り先も準備の前から選べ、準備が済むまでは補助の生成も
 * NovelAI で行う。準備の欄は送り先の行の中に置き、選んでいる送り先の欄だけを開く
 * (ほかは状態つきの 1 行に畳む)。
 *
 * NovelAI へ向かう文章生成が無い構成(文章を NanoGPT で作る構成など)では、何を選んでも
 * 回らないので選択肢を出さず、何のための設定かと、いまは使わない理由だけを出す。
 *
 * 選んでいる送り先は SettingsContext が持ち(バックエンドの users に保存した値)、
 * 保存も Context の setAuxTextProvider で行う。NanoGPT を選ぶときは、保存の前に
 * このブラウザで API キー利用の同意を確かめる。
 */
import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  type AuxTextProvider,
  type AuxTextProviderDetails,
  fetchUserSettings,
} from "../../apis/settings";
import { useSettings } from "../../contexts/SettingsContext";
import type { TranslationKey } from "../../i18n";
import ApiKeyConsentModal from "../ApiKeyConsentModal";
import ConfigFileSetup from "./ConfigFileSetup";
import LmStudioSetup from "./LmStudioSetup";
import { SettingsViewContext } from "./SettingsView";
import SetupSection, { type SetupChoice } from "./SetupSection";

/** 選んだ送り先の準備が済んでいないときの注記 */
const NOT_READY_KEYS: Record<
  Exclude<AuxTextProvider, "default">,
  TranslationKey
> = {
  openrouter: "settings.auxTextProviderOpenrouterNotReady",
  lmstudio: "settings.auxTextProviderLmstudioNotReady",
  selfhost: "settings.auxTextProviderSelfhostNotReady",
  nanogpt: "settings.auxTextProviderNanogptNotReady",
};

export default function AuxTextProviderSetting() {
  const { t } = useTranslation();
  const { state, nanogpt, setAuxTextProvider, refreshNovelaiTextPolicy } =
    useSettings();
  const view = useContext(SettingsViewContext);
  // 設定ファイルで準備する送り先の、いまの設定(表示用)。取得前・取得失敗では null
  const [details, setDetails] = useState<Record<
    string,
    AuxTextProviderDetails
  > | null>(null);
  // NanoGPT を選ぶ前の、API キー利用の同意の確認を出しているか
  const [consentOpen, setConsentOpen] = useState(false);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadDetails = useCallback(async () => {
    try {
      const settings = await fetchUserSettings();
      if (!mountedRef.current) return;
      setDetails(settings.aux_text_provider_details ?? {});
    } catch {
      // 設定状況が分からないときは選択肢を出さない
    }
  }, []);

  useEffect(() => {
    void loadDetails();
  }, [loadDetails]);

  // 取得前・取得失敗では項目の説明だけを出す
  const ready = state.userSettingsLoaded && details !== null;
  // NovelAI へ向かう文章生成が無い構成。構成は設定ファイルで決まり、画面からは変えられない
  const unused = state.userSettingsLoaded && !state.novelaiTextInUse;
  const value = state.auxTextProvider;
  const options = state.auxTextProviderOptions;

  const handleChange = (next: AuxTextProvider) => {
    // NanoGPT へ送る設定にする前に、このブラウザで API キー利用の同意を確かめる
    if (next === "nanogpt" && !nanogpt.consentGiven) {
      setConsentOpen(true);
      return;
    }
    void setAuxTextProvider(next);
  };

  // LM Studio の準備が済むと、回せる送り先と止めるモードの判定が変わる
  const handleLmStudioChanged = () => {
    void loadDetails();
    void refreshNovelaiTextPolicy();
  };

  const labels: Record<
    AuxTextProvider,
    { label: string; description: string }
  > = {
    default: {
      label: t("settings.auxTextProviderDefault"),
      description: t("settings.auxTextProviderDefaultDesc"),
    },
    openrouter: {
      label: t("settings.auxTextProviderOpenrouter"),
      description: t("settings.auxTextProviderOpenrouterDesc"),
    },
    lmstudio: {
      label: t("settings.auxTextProviderLmstudio"),
      description: t("settings.auxTextProviderLmstudioDesc"),
    },
    selfhost: {
      label: t("settings.auxTextProviderSelfhost"),
      description: t("settings.auxTextProviderSelfhostDesc"),
    },
    nanogpt: {
      label: t("settings.auxTextProviderNanogpt"),
      description: t("settings.auxTextProviderNanogptDesc"),
    },
  };
  const choiceFor = (id: AuxTextProvider): SetupChoice => ({
    name: "auxTextProvider",
    value: id,
    ...labels[id],
    selected: value === id,
    onSelect: () => handleChange(id),
  });
  const notReadyKey =
    ready && value !== "default" && !options.includes(value)
      ? NOT_READY_KEYS[value]
      : null;
  // 検索しているあいだは、折りたたみの中の文言も読めるように開く
  const searching = view.matchedIds !== null;

  if (unused) {
    return (
      <div
        className="settings-screen__item"
        data-testid="aux-text-provider-unused"
      >
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.auxTextProvider")}
            <span className="settings-screen__item-state">
              {t("settings.auxTextProviderUnusedChip")}
            </span>
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.auxTextProviderPurpose")}
          </span>
        </div>
        {/* 文章を NanoGPT で作る構成では、補助も NanoGPT で行うことまで伝える */}
        <p className="settings-screen__item-note">
          {t(
            state.nanogptTextInUse
              ? "settings.auxTextProviderUnusedNanogpt"
              : "settings.auxTextProviderUnused",
          )}
        </p>
      </div>
    );
  }

  return (
    <div className="settings-screen__item">
      <div className="settings-screen__item-header">
        <span className="settings-screen__item-label">
          {t("settings.auxTextProvider")}
        </span>
        <span className="settings-screen__item-desc">
          {t("settings.auxTextProviderDesc")}
        </span>
        <details
          className="speech-settings__details"
          open={searching || undefined}
        >
          <summary className="speech-settings__details-summary">
            {t("settings.auxTextProviderDetailsSummary")}
          </summary>
          <p className="settings-screen__item-desc">
            {t("settings.auxTextProviderDetailsPolicy")}
          </p>
          <p className="settings-screen__item-desc">
            {t("settings.auxTextProviderDetailsFlow")}
          </p>
        </details>
      </div>
      {notReadyKey && (
        <p className="settings-screen__item-note">{t(notReadyKey)}</p>
      )}
      {ready && (
        <div
          className="setup-sections"
          role="radiogroup"
          aria-label={t("settings.auxTextProvider")}
        >
          <SetupSection choice={choiceFor("default")} />
          <ConfigFileSetup
            provider="openrouter"
            choice={choiceFor("openrouter")}
            configured={options.includes("openrouter")}
            details={details.openrouter}
          />
          <LmStudioSetup
            choice={choiceFor("lmstudio")}
            onChanged={handleLmStudioChanged}
          />
          <ConfigFileSetup
            provider="nanogpt"
            choice={choiceFor("nanogpt")}
            configured={options.includes("nanogpt")}
            details={details.nanogpt}
          />
          <ConfigFileSetup
            provider="selfhost"
            choice={choiceFor("selfhost")}
            configured={options.includes("selfhost")}
            details={details.selfhost}
          />
        </div>
      )}
      {consentOpen && (
        <ApiKeyConsentModal
          provider="nanogpt"
          scope="auxOnly"
          onConsent={() => {
            setConsentOpen(false);
            nanogpt.acceptConsent();
            void setAuxTextProvider("nanogpt");
          }}
          onDecline={() => setConsentOpen(false)}
        />
      )}
    </div>
  );
}
