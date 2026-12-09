import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { NanogptUsage } from "../apis/nanogpt";
import { IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY } from "../utils/nanogptUsage";
import { useNanogptStatus } from "./useNanogptStatus";

const api = vi.hoisted(() => ({ fetchNanogptUsage: vi.fn() }));

vi.mock("../apis/nanogpt", () => ({
  fetchNanogptUsage: api.fetchNanogptUsage,
}));

function usage(
  remaining: number,
  ledger: { bootId?: string; reference?: number; charged?: number } = {},
): NanogptUsage {
  return {
    in_use: true,
    configured: true,
    active: true,
    state: "active",
    weekly_input_tokens: {
      used: 100,
      limit: 60_000_000,
      remaining: 59_999_900,
      reset_at: 1,
    },
    daily_images: {
      used: 100 - remaining,
      limit: 100,
      remaining,
      reset_at: 1,
    },
    billing_mode: "subscription_only",
    subscription_only: true,
    degraded: false,
    fetched_at: 1,
    error: null,
    ledger: {
      boot_id: ledger.bootId ?? "boot",
      reference_usd: ledger.reference ?? 0,
      charged_usd: ledger.charged ?? 0,
      text_requests: 0,
      images: 0,
    },
  };
}

beforeEach(() => {
  api.fetchNanogptUsage.mockReset();
  api.fetchNanogptUsage.mockResolvedValue(usage(92));
  window.localStorage.clear();
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("useNanogptStatus", () => {
  it("NanoGPT を使わない構成では利用状況を読まない", async () => {
    const { result } = renderHook(() => useNanogptStatus(false, "novelai"));
    await act(async () => {});
    expect(api.fetchNanogptUsage).not.toHaveBeenCalled();
    expect(result.current.usage).toBeNull();
  });

  it("使う構成では読み込み時に読み、料金を積み上げて保存する", async () => {
    api.fetchNanogptUsage.mockResolvedValue(
      usage(92, { reference: 0.2, charged: 0.01 }),
    );
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    await waitFor(() => expect(result.current.usage).not.toBeNull());
    expect(result.current.referenceUsd).toBeCloseTo(0.2);
    expect(result.current.chargedUsd).toBeCloseTo(0.01);

    // サーバーを起動し直しても合計を続ける
    api.fetchNanogptUsage.mockResolvedValue(
      usage(90, { bootId: "next", reference: 0.05 }),
    );
    await act(async () => {
      await result.current.refresh();
    });
    expect(result.current.referenceUsd).toBeCloseTo(0.25);

    act(() => result.current.resetCost());
    expect(result.current.referenceUsd).toBe(0);
    expect(result.current.chargedUsd).toBe(0);
  });

  it("画像が NanoGPT 以外・1 枚のときは確かめずに続ける", async () => {
    const other = renderHook(() => useNanogptStatus(true, "novelai"));
    await expect(other.result.current.confirmImageBatch(5)).resolves.toBe(true);
    const single = renderHook(() => useNanogptStatus(true, "nanogpt"));
    await expect(single.result.current.confirmImageBatch(1)).resolves.toBe(
      true,
    );
    expect(single.result.current.pendingImageBatch).toBeNull();
  });

  it("2 枚以上のときは確認を出し、答えで続けるかが決まる", async () => {
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    let answer: Promise<boolean> | null = null;
    await act(async () => {
      answer = result.current.confirmImageBatch(4, { upTo: true });
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch).toEqual({
        count: 4,
        upTo: true,
        remaining: 92,
      }),
    );
    act(() => result.current.resolveImageBatch(false, false));
    await expect(answer).resolves.toBe(false);
    expect(result.current.pendingImageBatch).toBeNull();
    // やめたときは「表示しない」を保存しない
    expect(
      window.sessionStorage.getItem(IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY),
    ).toBeNull();
  });

  it("表示しない設定にしたあとは出さないが、残りを超えるときは出す", async () => {
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    let first: Promise<boolean> | null = null;
    await act(async () => {
      first = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch).not.toBeNull(),
    );
    act(() => result.current.resolveImageBatch(true, true));
    await expect(first).resolves.toBe(true);

    // 残りの中に収まる枚数は、もう確かめない
    await expect(result.current.confirmImageBatch(3)).resolves.toBe(true);
    expect(result.current.pendingImageBatch).toBeNull();

    // 残りを超えるときは、表示しない設定でも出す
    api.fetchNanogptUsage.mockResolvedValue(usage(2));
    let exceeding: Promise<boolean> | null = null;
    await act(async () => {
      exceeding = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch).toEqual({
        count: 3,
        upTo: false,
        remaining: 2,
      }),
    );
    act(() => result.current.resolveImageBatch(true, false));
    await expect(exceeding).resolves.toBe(true);
  });

  it("NanoGPT 版では、API キー利用に同意するまで利用状況を読まない", async () => {
    const { result } = renderHook(() =>
      useNanogptStatus(true, "nanogpt", true),
    );
    await act(async () => {});
    expect(result.current.consentRequired).toBe(true);
    expect(api.fetchNanogptUsage).not.toHaveBeenCalled();
    // ほかの画面が読み直しを頼んでも、同意の前は読まない
    await act(async () => {
      await result.current.refresh(true);
    });
    expect(api.fetchNanogptUsage).not.toHaveBeenCalled();

    expect(result.current.consentGiven).toBe(false);

    act(() => result.current.acceptConsent());
    await waitFor(() => expect(result.current.usage).not.toBeNull());
    expect(result.current.consentRequired).toBe(false);
    expect(result.current.consentGiven).toBe(true);
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe("true");
  });

  it("同意済みなら確かめ直さず、NovelAI への同意は NanoGPT の同意に数えない", async () => {
    window.localStorage.setItem("novelai_api_key_consent", "true");
    const first = renderHook(() => useNanogptStatus(true, "nanogpt", true));
    expect(first.result.current.consentRequired).toBe(true);
    first.unmount();

    window.localStorage.setItem("nanogpt_api_key_consent", "true");
    const second = renderHook(() => useNanogptStatus(true, "nanogpt", true));
    expect(second.result.current.consentRequired).toBe(false);
    await waitFor(() => expect(second.result.current.usage).not.toBeNull());
  });

  it("補助の送り先だけ NanoGPT の構成でも、同意するまで利用状況を読まない", async () => {
    // 画像は NovelAI。同意を確かめる構成かは SettingsProvider が決めて渡す
    const { result } = renderHook(() =>
      useNanogptStatus(true, "novelai", true),
    );
    await act(async () => {});
    expect(result.current.consentRequired).toBe(true);
    expect(api.fetchNanogptUsage).not.toHaveBeenCalled();

    act(() => result.current.acceptConsent());
    await waitFor(() => expect(result.current.usage).not.toBeNull());
    expect(result.current.consentRequired).toBe(false);
  });

  it("同意を確かめる構成でなければ確かめず、同意済みかは構成によらず返す", async () => {
    const { result } = renderHook(() =>
      useNanogptStatus(true, "novelai", false),
    );
    expect(result.current.consentRequired).toBe(false);
    // 設定で NanoGPT を選ぶ前に確かめるかは、この値で決める
    expect(result.current.consentGiven).toBe(false);
    await waitFor(() => expect(result.current.usage).not.toBeNull());
  });
});
