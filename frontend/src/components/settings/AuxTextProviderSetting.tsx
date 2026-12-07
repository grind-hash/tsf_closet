/**
 * 設定画面「補助の文章生成」。本文以外で NovelAI へ送っている文章生成
 * (計画・判定・画像用のタグへの変換・要約・JSON の修復など)の送り先を選ぶ。
 * 送り先は一覧から選ぶ。どの送り先も準備の前から選べ、準備が済むまでは補助の生成も
 * NovelAI で行う。準備の欄は送り先の行の中に置き、選んでいる送り先の欄だけを開く
 * (ほかは状態つきの 1 行に畳む)。値はバックエンドの users に保存する。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  type AuxTextProvider,
  type AuxTextProviderDetails,
  fetchUserSettings,
  updateUserSettings,
} from "../../apis/settings";
import { useSettings } from "../../contexts/SettingsContext";
import type { TranslationKey } from "../../i18n";
import ConfigFileSetup from "./ConfigFileSetup";
import LmStudioSetup from "./LmStudioSetup";
import SetupSection, { type SetupChoice } from "./SetupSection";

interface AuxTextProviderStatus {
  value: AuxTextProvider;
  /** 準備が済んでいて回せる送り先 */
  options: AuxTextProvider[];
  details: Record<string, AuxTextProviderDetails>;
  novelaiTextInUse: boolean;
}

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

function isAuxTextProvider(value: unknown): value is AuxTextProvider {
  return (
    value === "default" ||
    value === "openrouter" ||
    value === "lmstudio" ||
    value === "selfhost" ||
    value === "nanogpt"
  );
}

export default function AuxTextProviderSetting() {
  const { t } = useTranslation();
  const { setShowCost, refreshNovelaiTextPolicy } = useSettings();
  // 取得前・取得失敗では項目の説明だけを出す
  const [status, setStatus] = useState<AuxTextProviderStatus | null>(null);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const load = useCallback(async () => {
    try {
      const settings = await fetchUserSettings();
      if (!mountedRef.current) return;
      setStatus({
        value: isAuxTextProvider(settings.aux_text_provider)
          ? settings.aux_text_provider
          : "default",
        options: (settings.aux_text_provider_options ?? []).filter(
          isAuxTextProvider,
        ),
        details: settings.aux_text_provider_details ?? {},
        novelaiTextInUse: settings.novelai_text_in_use ?? false,
      });
    } catch {
      // 設定状況が分からないときは選択肢を出さない
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleChange = async (next: AuxTextProvider) => {
    if (!status) return;
    const previous = status.value;
    setStatus({ ...status, value: next });
    try {
      await updateUserSettings({ aux_text_provider: next });
      // OpenRouter は従量課金なので、料金の表示を出す
      if (next === "openrouter") setShowCost(true);
      // 送り先によって NovelAI の文章の方針で止めるモードが変わる
      // (NanoGPT にしたときの利用状況の表示も、この読み直しで切り替わる)
      void refreshNovelaiTextPolicy();
    } catch (error) {
      setStatus((current) =>
        current ? { ...current, value: previous } : current,
      );
      console.error("Failed to save aux_text_provider to backend:", error);
    }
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
    selected: status?.value === id,
    onSelect: () => void handleChange(id),
  });
  const notReadyKey =
    status !== null &&
    status.value !== "default" &&
    !status.options.includes(status.value)
      ? NOT_READY_KEYS[status.value]
      : null;

  return (
    <div className="settings-screen__item">
      <div className="settings-screen__item-header">
        <span className="settings-screen__item-label">
          {t("settings.auxTextProvider")}
        </span>
        <span className="settings-screen__item-desc">
          {t("settings.auxTextProviderDesc")}
        </span>
      </div>
      {notReadyKey && (
        <p className="settings-screen__item-note">{t(notReadyKey)}</p>
      )}
      {status && !status.novelaiTextInUse && (
        <p className="settings-screen__item-note">
          {t("settings.auxTextProviderNotInUse")}
        </p>
      )}
      {status && (
        <div
          className="setup-sections"
          role="radiogroup"
          aria-label={t("settings.auxTextProvider")}
        >
          <SetupSection choice={choiceFor("default")} />
          <ConfigFileSetup
            provider="openrouter"
            choice={choiceFor("openrouter")}
            configured={status.options.includes("openrouter")}
            details={status.details.openrouter}
          />
          <LmStudioSetup
            choice={choiceFor("lmstudio")}
            onChanged={() => void load()}
          />
          <ConfigFileSetup
            provider="nanogpt"
            choice={choiceFor("nanogpt")}
            configured={status.options.includes("nanogpt")}
            details={status.details.nanogpt}
          />
          <ConfigFileSetup
            provider="selfhost"
            choice={choiceFor("selfhost")}
            configured={status.options.includes("selfhost")}
            details={status.details.selfhost}
          />
        </div>
      )}
    </div>
  );
}
