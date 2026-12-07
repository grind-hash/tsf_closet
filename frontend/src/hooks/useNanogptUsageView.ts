/**
 * NanoGPT の利用状況を、画面に出す形にまとめる。
 * 帯(NanoGptUsageBar)と、Adventure・サロンの HUD のタイルで同じ値を使う。
 */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { NanogptQuota } from "../apis/nanogpt";
import { useSettings } from "../contexts/SettingsContext";
import {
  formatNanogptResetTime,
  formatNanogptUsd,
  formatTokenCount,
  nanogptImageQuotaExhausted,
  nanogptImagesRemaining,
  nanogptTextQuotaExhausted,
} from "../utils/nanogptUsage";

export interface NanogptQuotaView {
  /** 使った量(トークンは短い表記) */
  used: string;
  /** 上限。読めていないときは null */
  limit: string | null;
  /** 残り。読めていないときは null */
  remaining: string | null;
  /** 使った割合(0〜100)。読めていないときは null */
  usedPercent: number | null;
  /** リセットの時刻(見ている人の時刻)。読めていないときは null */
  reset: string | null;
  exhausted: boolean;
}

export interface NanogptNotice {
  kind: "error" | "warning";
  text: string;
}

export interface NanogptUsageView {
  /** 表示を出すか(NanoGPT へ生成を送る構成か) */
  visible: boolean;
  /** 利用状況をまだ読めていない */
  loading: boolean;
  tokens: NanogptQuotaView | null;
  images: NanogptQuotaView | null;
  /** 従量課金に換算した参考額 */
  reference: string;
  /** 実際に請求された額 */
  charged: string;
  notices: NanogptNotice[];
  resetCost: () => void;
}

function percentUsed(quota: NanogptQuota): number | null {
  if (quota.limit === null || quota.limit <= 0) return null;
  const used =
    quota.used ??
    (quota.remaining !== null ? quota.limit - quota.remaining : null);
  if (used === null) return null;
  return Math.max(0, Math.min(100, (used / quota.limit) * 100));
}

export function useNanogptUsageView(): NanogptUsageView {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const { usage, referenceUsd, chargedUsd, resetCost } = nanogpt;
  const visible = state.nanogptInUse;

  return useMemo(() => {
    const weekly = usage?.weekly_input_tokens ?? null;
    const daily = usage?.daily_images ?? null;
    const reset = (quota: NanogptQuota | null) =>
      quota?.reset_at ? formatNanogptResetTime(quota.reset_at) : null;
    const tokens: NanogptQuotaView | null = weekly
      ? {
          used: formatTokenCount(weekly.used ?? 0),
          limit: weekly.limit !== null ? formatTokenCount(weekly.limit) : null,
          remaining:
            weekly.remaining !== null
              ? formatTokenCount(weekly.remaining)
              : null,
          usedPercent: percentUsed(weekly),
          reset: reset(weekly),
          exhausted: nanogptTextQuotaExhausted(usage),
        }
      : null;
    const imagesLeft = nanogptImagesRemaining(usage);
    const images: NanogptQuotaView | null = daily
      ? {
          used: String(daily.used ?? 0),
          limit: daily.limit !== null ? String(daily.limit) : null,
          remaining: imagesLeft !== null ? String(imagesLeft) : null,
          usedPercent: percentUsed(daily),
          reset: reset(daily),
          exhausted: nanogptImageQuotaExhausted(usage),
        }
      : null;

    const notices: NanogptNotice[] = [];
    if (usage && !usage.configured) {
      notices.push({ kind: "error", text: t("gameplay.nanogptNotConfigured") });
    } else if (usage?.error === "unauthorized") {
      notices.push({ kind: "error", text: t("gameplay.nanogptUnauthorized") });
    } else if (usage && usage.fetched_at !== null && !usage.active) {
      notices.push({ kind: "error", text: t("gameplay.nanogptInactive") });
    } else if (usage && usage.fetched_at === null && usage.error) {
      notices.push({ kind: "warning", text: t("gameplay.nanogptUnavailable") });
    }
    // 残高からも支払えるキーでは、枠を使い切ったあとも生成が続き、料金がかかる
    const overflow = usage?.subscription_only === false;
    if (images?.exhausted) {
      notices.push({
        kind: overflow ? "warning" : "error",
        text: t(
          overflow
            ? "gameplay.nanogptImagesExhaustedOverflow"
            : "gameplay.nanogptImagesExhausted",
          { reset: images.reset ?? "-" },
        ),
      });
    }
    if (tokens?.exhausted) {
      notices.push({
        kind: overflow ? "warning" : "error",
        text: t(
          overflow
            ? "gameplay.nanogptTokensExhaustedOverflow"
            : "gameplay.nanogptTokensExhausted",
          { reset: tokens.reset ?? "-" },
        ),
      });
    }

    return {
      visible,
      loading: visible && usage === null,
      tokens,
      images,
      reference: formatNanogptUsd(referenceUsd),
      charged: formatNanogptUsd(chargedUsd),
      notices,
      resetCost,
    };
  }, [chargedUsd, referenceUsd, resetCost, t, usage, visible]);
}
