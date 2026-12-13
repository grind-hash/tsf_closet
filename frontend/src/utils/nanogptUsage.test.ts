import { describe, expect, it } from "vitest";
import type { NanogptLedger, NanogptUsage } from "../apis/nanogpt";
import {
  accumulateNanogptCost,
  clearNanogptCost,
  EMPTY_NANOGPT_COST_TOTALS,
  formatNanogptResetTime,
  formatNanogptUnitUsd,
  formatNanogptUsd,
  formatTokenCount,
  nanogptImageQuotaExhausted,
  nanogptImagesRemaining,
  nanogptTextQuotaExhausted,
  parseNanogptCostTotals,
} from "./nanogptUsage";

function ledger(bootId: string, reference: number, charged = 0): NanogptLedger {
  return {
    boot_id: bootId,
    reference_usd: reference,
    charged_usd: charged,
    text_requests: 0,
    images: 0,
  };
}

function usage(overrides: Partial<NanogptUsage>): NanogptUsage {
  return {
    in_use: true,
    configured: true,
    active: true,
    state: "active",
    weekly_input_tokens: null,
    daily_images: null,
    billing_mode: "subscription_only",
    subscription_only: true,
    degraded: false,
    fetched_at: 1,
    error: null,
    ledger: ledger("boot", 0),
    ...overrides,
  };
}

describe("accumulateNanogptCost", () => {
  it("同じ起動のあいだは、前に見た値からの増分だけを足す", () => {
    let totals = accumulateNanogptCost(
      EMPTY_NANOGPT_COST_TOTALS,
      ledger("a", 0.1, 0.01),
    );
    expect(totals.referenceUsd).toBeCloseTo(0.1);
    expect(totals.chargedUsd).toBeCloseTo(0.01);
    totals = accumulateNanogptCost(totals, ledger("a", 0.25, 0.01));
    expect(totals.referenceUsd).toBeCloseTo(0.25);
    expect(totals.chargedUsd).toBeCloseTo(0.01);
  });

  it("値が変わらなければ同じ参照を返す(描き直さない)", () => {
    const totals = accumulateNanogptCost(
      EMPTY_NANOGPT_COST_TOTALS,
      ledger("a", 0.1),
    );
    expect(accumulateNanogptCost(totals, ledger("a", 0.1))).toBe(totals);
  });

  it("サーバーを起動し直しても、合計を続ける", () => {
    let totals = accumulateNanogptCost(
      EMPTY_NANOGPT_COST_TOTALS,
      ledger("a", 0.3),
    );
    // 起動し直すと台帳は 0 に戻る
    totals = accumulateNanogptCost(totals, ledger("b", 0));
    expect(totals.referenceUsd).toBeCloseTo(0.3);
    totals = accumulateNanogptCost(totals, ledger("b", 0.05));
    expect(totals.referenceUsd).toBeCloseTo(0.35);
  });

  it("同じ起動で古い値が遅れて届いても、同じ分を二度足さない", () => {
    let totals = EMPTY_NANOGPT_COST_TOTALS;
    for (const value of [1, 2, 1, 2]) {
      totals = accumulateNanogptCost(totals, ledger("a", value, value));
    }
    expect(totals.referenceUsd).toBeCloseTo(2);
    expect(totals.chargedUsd).toBeCloseTo(2);
    expect(totals.seenReferenceUsd).toBeCloseTo(2);
    // 参考額と請求額は、それぞれの最大を基準にする
    totals = accumulateNanogptCost(totals, ledger("a", 3, 1));
    expect(totals.referenceUsd).toBeCloseTo(3);
    expect(totals.chargedUsd).toBeCloseTo(2);
    totals = accumulateNanogptCost(totals, ledger("a", 3, 2.5));
    expect(totals.chargedUsd).toBeCloseTo(2.5);
  });

  it("0 に戻したあとは、それより後の生成だけを数える", () => {
    let totals = accumulateNanogptCost(
      EMPTY_NANOGPT_COST_TOTALS,
      ledger("a", 0.3, 0.02),
    );
    totals = clearNanogptCost(totals);
    expect(totals.referenceUsd).toBe(0);
    expect(totals.chargedUsd).toBe(0);
    // 同じ台帳をもう一度見ても、戻した分は数え直さない
    expect(accumulateNanogptCost(totals, ledger("a", 0.3, 0.02))).toBe(totals);
    totals = accumulateNanogptCost(totals, ledger("a", 0.4, 0.02));
    expect(totals.referenceUsd).toBeCloseTo(0.1);
  });
});

describe("parseNanogptCostTotals", () => {
  it("壊れた値・欠けた値は 0 として読む", () => {
    expect(parseNanogptCostTotals(null)).toEqual(EMPTY_NANOGPT_COST_TOTALS);
    expect(parseNanogptCostTotals("{broken")).toEqual(
      EMPTY_NANOGPT_COST_TOTALS,
    );
    expect(
      parseNanogptCostTotals(
        JSON.stringify({ bootId: "a", referenceUsd: "x", chargedUsd: 0.5 }),
      ),
    ).toEqual({
      bootId: "a",
      referenceUsd: 0,
      chargedUsd: 0.5,
      seenReferenceUsd: 0,
      seenChargedUsd: 0,
    });
  });
});

describe("formatTokenCount", () => {
  it("桁に合わせて短く書く", () => {
    expect(formatTokenCount(0)).toBe("0");
    expect(formatTokenCount(950)).toBe("950");
    expect(formatTokenCount(10_500)).toBe("10.5K");
    expect(formatTokenCount(23_267)).toBe("23.3K");
    expect(formatTokenCount(1_250_000)).toBe("1.25M");
    expect(formatTokenCount(60_000_000)).toBe("60M");
    expect(formatTokenCount(125_400_000)).toBe("125M");
  });
});

describe("枠の残り", () => {
  it("残りの枚数は remaining を優先し、無ければ上限と使用量から出す", () => {
    expect(nanogptImagesRemaining(null)).toBeNull();
    expect(nanogptImagesRemaining(usage({}))).toBeNull();
    expect(
      nanogptImagesRemaining(
        usage({
          daily_images: { used: 8, limit: 100, remaining: 92, reset_at: 1 },
        }),
      ),
    ).toBe(92);
    expect(
      nanogptImagesRemaining(
        usage({
          daily_images: { used: 8, limit: 100, remaining: null, reset_at: 1 },
        }),
      ),
    ).toBe(92);
  });

  it("使い切りは残り 0 で判定し、読めないときは使い切りにしない", () => {
    expect(nanogptImageQuotaExhausted(usage({}))).toBe(false);
    expect(
      nanogptImageQuotaExhausted(
        usage({
          daily_images: { used: 100, limit: 100, remaining: 0, reset_at: 1 },
        }),
      ),
    ).toBe(true);
    expect(
      nanogptTextQuotaExhausted(
        usage({
          weekly_input_tokens: {
            used: 10,
            limit: 60_000_000,
            remaining: 59_999_990,
            reset_at: 1,
          },
        }),
      ),
    ).toBe(false);
  });
});

describe("formatNanogptResetTime", () => {
  it("今日のうちは時刻だけ、別の日は日付も書く", () => {
    const now = new Date(2026, 11, 7, 8, 0);
    expect(
      formatNanogptResetTime(new Date(2026, 11, 7, 9, 0).getTime(), now),
    ).toBe("09:00");
    expect(
      formatNanogptResetTime(new Date(2026, 11, 14, 9, 5).getTime(), now),
    ).toBe("12/14 09:05");
  });
});

describe("formatNanogptUsd", () => {
  it("小さい額が 0 に丸まらないよう桁を増やす", () => {
    expect(formatNanogptUsd(0)).toBe("$0.00");
    expect(formatNanogptUsd(0.0028)).toBe("$0.0028");
    expect(formatNanogptUsd(0.12)).toBe("$0.12");
    expect(formatNanogptUsd(3.456)).toBe("$3.46");
  });
});

describe("formatNanogptUnitUsd", () => {
  it("1 枚あたりの単価は有効数字 2 桁の目安にする", () => {
    expect(formatNanogptUnitUsd(0.0255)).toBe("$0.025");
    expect(formatNanogptUnitUsd(0.0153)).toBe("$0.015");
    expect(formatNanogptUnitUsd(0.0119)).toBe("$0.012");
    expect(formatNanogptUnitUsd(0.02)).toBe("$0.020");
    expect(formatNanogptUnitUsd(0.125)).toBe("$0.13");
    expect(formatNanogptUnitUsd(0)).toBe("$0.00");
    expect(formatNanogptUnitUsd(Number.NaN)).toBe("$0.00");
  });
});
