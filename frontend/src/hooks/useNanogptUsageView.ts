/**
 * NanoGPT の利用状況を、画面に出す形にまとめる。
 * 画面の上端の帯(ProviderStatusBar)と設定画面(NanoGptSettings)で同じ値を使う。
 */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { NanogptQuota } from "../apis/nanogpt";
import { useSettings } from "../contexts/SettingsContext";
import {
  formatNanogptResetTime,
  formatNanogptUsd,
  formatTokenCount,
  nanogptHasNoAllowance,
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
  /** 画像を NanoGPT で描く構成か。そうでなければ、画像の枠は生成に関わらない */
  imagesInUse: boolean;
  /**
   * 従量課金専用のキーか。文章は毎回残高から支払うので、入力トークンの枠(tokens)と
   * 参考額は出さず、請求額を出す。画像の枠(images)は、サブスクリプションが有効なら出す
   */
  paygOnly: boolean;
  /** 従量課金に換算した参考額 */
  reference: string;
  /** 実際に請求された額 */
  charged: string;
  notices: NanogptNotice[];
  resetCost: () => void;
}

export function useNanogptUsageView(): NanogptUsageView {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const { usage, fetchFailed, referenceUsd, chargedUsd, resetCost } = nanogpt;
  const visible = state.nanogptInUse;
  const imagesInUse = state.nanogptImageInUse;

  return useMemo(() => {
    const paygOnly = usage?.payg_only === true;
    // 従量課金専用のキーでは、文章は入力トークンの枠を使わない。画像の枠は、
    // サブスクリプションが有効なら対象のモデルで使う
    const weekly = paygOnly ? null : (usage?.weekly_input_tokens ?? null);
    const daily = nanogptHasNoAllowance(usage ?? null)
      ? null
      : (usage?.daily_images ?? null);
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
          reset: reset(daily),
          exhausted: nanogptImageQuotaExhausted(usage),
        }
      : null;

    const notices: NanogptNotice[] = [];
    if (usage && !usage.configured) {
      notices.push({ kind: "error", text: t("gameplay.nanogptNotConfigured") });
    } else if (usage?.error === "unauthorized") {
      notices.push({ kind: "error", text: t("gameplay.nanogptUnauthorized") });
    } else if (
      usage &&
      usage.fetched_at !== null &&
      !usage.active &&
      // 従量課金専用のキーは残高で支払うので、契約が有効でなくても生成できる
      !paygOnly
    ) {
      notices.push({ kind: "error", text: t("gameplay.nanogptInactive") });
    } else if (
      (usage === null && fetchFailed) ||
      (usage && usage.fetched_at === null && (usage.error || fetchFailed))
    ) {
      notices.push({ kind: "warning", text: t("gameplay.nanogptUnavailable") });
    } else if (
      usage &&
      usage.fetched_at !== null &&
      (usage.error || fetchFailed)
    ) {
      // 読み直しに失敗し(NanoGPT から、またはこのアプリのバックエンドから読めない)、
      // 前に読めた数字を出している
      notices.push({
        kind: "warning",
        text: t("gameplay.nanogptStale", {
          time: formatNanogptResetTime(usage.fetched_at * 1000),
        }),
      });
    }
    // 残高からも支払えるキーでは、枠を使い切ったあとも生成が続き、料金がかかる
    const overflow = usage?.subscription_only === false;
    // 絵を NanoGPT で描かない構成(絵だけ NovelAI など)では、画像の枠が尽きても生成は止まらない
    if (imagesInUse && images?.exhausted) {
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
      loading: visible && usage === null && !fetchFailed,
      tokens,
      images,
      imagesInUse,
      paygOnly,
      reference: formatNanogptUsd(referenceUsd),
      charged: formatNanogptUsd(chargedUsd),
      notices,
      resetCost,
    };
  }, [
    chargedUsd,
    fetchFailed,
    imagesInUse,
    referenceUsd,
    resetCost,
    t,
    usage,
    visible,
  ]);
}
