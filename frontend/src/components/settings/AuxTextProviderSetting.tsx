/**
 * 設定画面「補助の文章生成」。本文以外で NovelAI へ送っている文章生成
 * (計画・判定・画像用のタグへの変換・要約・JSON の修復など)の送り先を選ぶ。
 * OpenRouter と自分のサーバーは、サーバーに設定のあるときだけ選べる。LM Studio は
 * いつでも選べ、下の「LM Studio の準備」が済むと使われる。値はバックエンドの users に保存する。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  type AuxTextProvider,
  fetchUserSettings,
  updateUserSettings,
} from "../../apis/settings";
import { useSettings } from "../../contexts/SettingsContext";
import LmStudioSetup from "./LmStudioSetup";
import SettingsChoice from "./SettingsChoice";

interface AuxTextProviderStatus {
  value: AuxTextProvider;
  options: AuxTextProvider[];
  novelaiTextInUse: boolean;
}

function isAuxTextProvider(value: unknown): value is AuxTextProvider {
  return (
    value === "default" ||
    value === "openrouter" ||
    value === "lmstudio" ||
    value === "selfhost"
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
      void refreshNovelaiTextPolicy();
    } catch (error) {
      setStatus((current) =>
        current ? { ...current, value: previous } : current,
      );
      console.error("Failed to save aux_text_provider to backend:", error);
    }
  };

  // LM Studio は準備の前でも選べる。ほかは設定のあるもの(と、いま選んでいるもの)だけ
  const choiceIds: AuxTextProvider[] = status
    ? [
        "default",
        ...(["openrouter", "lmstudio", "selfhost"] as const).filter(
          (id) =>
            id === "lmstudio" ||
            status.options.includes(id) ||
            status.value === id,
        ),
      ]
    : [];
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
  };
  const chosenUnavailable =
    status !== null &&
    status.value !== "default" &&
    !status.options.includes(status.value);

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
      {status && (
        <SettingsChoice
          name="auxTextProvider"
          label={t("settings.auxTextProvider")}
          value={status.value}
          options={choiceIds.map((id) => ({ id, ...labels[id] }))}
          onChange={(next) => void handleChange(next)}
        />
      )}
      {chosenUnavailable && (
        <p className="settings-screen__item-note">
          {t(
            status?.value === "lmstudio"
              ? "settings.auxTextProviderLmstudioNotReady"
              : "settings.auxTextProviderUnavailable",
          )}
        </p>
      )}
      {status && !status.novelaiTextInUse && (
        <p className="settings-screen__item-note">
          {t("settings.auxTextProviderNotInUse")}
        </p>
      )}
      {status && (
        <LmStudioSetup
          selected={status.value === "lmstudio"}
          onChanged={() => void load()}
        />
      )}
    </div>
  );
}
