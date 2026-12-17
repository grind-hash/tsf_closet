/**
 * NanoGPT の利用状況の表示に使う計算。
 *
 * 料金はサーバーの台帳(起動してからの合計)の差分を積み上げて持つ。台帳は
 * サーバーを起動し直すと 0 に戻るので、起動 ID(boot_id)が変わったら 0 からの
 * 増分として足す。積み上げた値はブラウザに保存し、複数のタブで二重に数えないよう
 * 「最後に見た台帳の値」も一緒に持つ。
 */
import type {
  NanogptLedger,
  NanogptTextModel,
  NanogptUsage,
} from "../apis/nanogpt";
import { readStorage, writeStorage } from "./storage";

export interface NanogptCostTotals {
  /** 最後に見た台帳の起動 ID */
  bootId: string | null;
  /** 積み上げた、従量課金に換算した参考額(USD) */
  referenceUsd: number;
  /** 積み上げた、実際に請求された額(USD) */
  chargedUsd: number;
  /** 最後に見た台帳の値(次の差分の基準) */
  seenReferenceUsd: number;
  seenChargedUsd: number;
}

export const EMPTY_NANOGPT_COST_TOTALS: NanogptCostTotals = {
  bootId: null,
  referenceUsd: 0,
  chargedUsd: 0,
  seenReferenceUsd: 0,
  seenChargedUsd: 0,
};

const COST_TOTALS_KEY = "nanogpt_cost_totals";

/** まとめて生成する前の確認を、ブラウザを閉じるまで出さないか(sessionStorage) */
export const IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY =
  "nanogpt_image_batch_confirm_suppressed";

function finiteOrZero(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

/** 台帳の値を足した合計を返す。変わらないときは同じ参照を返す */
export function accumulateNanogptCost(
  totals: NanogptCostTotals,
  ledger: NanogptLedger,
): NanogptCostTotals {
  const sameBoot = totals.bootId === ledger.boot_id;
  // 起動し直したあとは 0 から数え直しているので、台帳の値がそのまま増分になる
  const baseReference = sameBoot ? totals.seenReferenceUsd : 0;
  const baseCharged = sameBoot ? totals.seenChargedUsd : 0;
  // 同じ起動の台帳は増えるだけなので、遅れて届いた古い値(別のタブの応答など)で基準を下げない
  const seenReference = Math.max(
    baseReference,
    finiteOrZero(ledger.reference_usd),
  );
  const seenCharged = Math.max(baseCharged, finiteOrZero(ledger.charged_usd));
  if (
    sameBoot &&
    seenReference === totals.seenReferenceUsd &&
    seenCharged === totals.seenChargedUsd
  ) {
    return totals;
  }
  return {
    bootId: ledger.boot_id,
    referenceUsd: totals.referenceUsd + (seenReference - baseReference),
    chargedUsd: totals.chargedUsd + (seenCharged - baseCharged),
    seenReferenceUsd: seenReference,
    seenChargedUsd: seenCharged,
  };
}

/** 合計を 0 に戻す(差分の基準は保つので、これまでの分は数え直さない) */
export function clearNanogptCost(totals: NanogptCostTotals): NanogptCostTotals {
  return { ...totals, referenceUsd: 0, chargedUsd: 0 };
}

export function parseNanogptCostTotals(raw: string | null): NanogptCostTotals {
  if (!raw) return EMPTY_NANOGPT_COST_TOTALS;
  try {
    const parsed = JSON.parse(raw) as Partial<NanogptCostTotals> | null;
    if (!parsed || typeof parsed !== "object") {
      return EMPTY_NANOGPT_COST_TOTALS;
    }
    return {
      bootId: typeof parsed.bootId === "string" ? parsed.bootId : null,
      referenceUsd: finiteOrZero(parsed.referenceUsd),
      chargedUsd: finiteOrZero(parsed.chargedUsd),
      seenReferenceUsd: finiteOrZero(parsed.seenReferenceUsd),
      seenChargedUsd: finiteOrZero(parsed.seenChargedUsd),
    };
  } catch {
    return EMPTY_NANOGPT_COST_TOTALS;
  }
}

export function loadNanogptCostTotals(): NanogptCostTotals {
  return parseNanogptCostTotals(readStorage("local", COST_TOTALS_KEY));
}

export function saveNanogptCostTotals(totals: NanogptCostTotals): void {
  writeStorage("local", COST_TOTALS_KEY, JSON.stringify(totals));
}

/** トークン数を短く書く(10500 → 10.5K、60000000 → 60M) */
export function formatTokenCount(value: number): string {
  const units: [number, string][] = [
    [1_000_000_000, "B"],
    [1_000_000, "M"],
    [1_000, "K"],
  ];
  for (const [size, suffix] of units) {
    if (value >= size) {
      const scaled = value / size;
      // 3 桁に収める(1.25M・12.5M・125M)
      const digits = scaled >= 100 ? 0 : scaled >= 10 ? 1 : 2;
      return `${Number(scaled.toFixed(digits))}${suffix}`;
    }
  }
  return String(Math.max(0, Math.round(value)));
}

/** 今日の画像の残り枚数。読めていないときは null */
export function nanogptImagesRemaining(
  usage: NanogptUsage | null,
): number | null {
  const quota = usage?.daily_images;
  if (!quota) return null;
  if (quota.remaining !== null) return Math.max(0, quota.remaining);
  if (quota.limit !== null && quota.used !== null) {
    return Math.max(0, quota.limit - quota.used);
  }
  return null;
}

/** 枠を使い切っているか(残りが読めないときは false) */
function quotaExhausted(
  quota: NanogptUsage["daily_images"] | undefined,
): boolean {
  if (!quota) return false;
  if (quota.remaining !== null) return quota.remaining <= 0;
  if (quota.limit !== null && quota.used !== null) {
    return quota.used >= quota.limit;
  }
  return false;
}

export function nanogptImageQuotaExhausted(
  usage: NanogptUsage | null,
): boolean {
  return quotaExhausted(usage?.daily_images);
}

export function nanogptTextQuotaExhausted(usage: NanogptUsage | null): boolean {
  return quotaExhausted(usage?.weekly_input_tokens);
}

/**
 * リセットの時刻を、見ている人の時刻で書く。今日のうちなら「09:00」、
 * 別の日なら「12/14 09:00」。
 */
export function formatNanogptResetTime(
  resetAtMs: number,
  now: Date = new Date(),
): string {
  const reset = new Date(resetAtMs);
  const pad = (value: number) => String(value).padStart(2, "0");
  const time = `${pad(reset.getHours())}:${pad(reset.getMinutes())}`;
  const sameDay =
    reset.getFullYear() === now.getFullYear() &&
    reset.getMonth() === now.getMonth() &&
    reset.getDate() === now.getDate();
  return sameDay ? time : `${reset.getMonth() + 1}/${reset.getDate()} ${time}`;
}

/** 料金(USD)を書く。小さい額が 0 に丸まらないよう、0.1 ドル未満は 4 桁まで出す */
export function formatNanogptUsd(value: number): string {
  const amount = Number.isFinite(value) ? Math.max(0, value) : 0;
  const digits = amount === 0 || amount >= 0.1 ? 2 : 4;
  return `$${amount.toFixed(digits)}`;
}

/** 1 枚あたりなどの単価(USD)を書く。目安なので 0.1 ドル未満は有効数字 2 桁にする */
export function formatNanogptUnitUsd(value: number): string {
  const amount = Number.isFinite(value) ? Math.max(0, value) : 0;
  if (amount === 0 || amount >= 0.1) return `$${amount.toFixed(2)}`;
  return `$${amount.toPrecision(2)}`;
}

/**
 * サブスクリプションの枠が無く、すべて残高から支払うか
 * (従量課金専用のキーで、サブスクリプションが有効でない)。
 */
export function nanogptHasNoAllowance(usage: NanogptUsage | null): boolean {
  return usage?.payg_only === true && !usage.active;
}

/**
 * サブスクリプションの対象外なので、いまのキー(Subscription only)では使えないモデルか。
 * 対象かどうかやキーの種類が分からないあいだは、使えるものとして扱う。
 */
export function nanogptModelBlocked(
  model: Pick<NanogptTextModel, "verified" | "included">,
  usage: NanogptUsage | null | undefined,
): boolean {
  return (
    usage?.subscription_only === true &&
    model.verified === false &&
    model.included === false
  );
}

/**
 * 選んでいる画像モデルの絵が、1 枚ごとに残高から支払われるか。
 * サブスクリプションの対象外のモデルは、今日の画像の枠を使わない。
 */
export function nanogptImagesPaidFromBalance(
  usage: NanogptUsage | null,
): boolean {
  if (!usage || usage.subscription_only === true) return false;
  return usage.image_model_included === false || nanogptHasNoAllowance(usage);
}
