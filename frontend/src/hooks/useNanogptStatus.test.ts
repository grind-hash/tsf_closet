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
      useNanogptStatus(true, "nanogpt", "all"),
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
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe("all");
  });

  it("同意済みなら確かめ直さず、NovelAI への同意は NanoGPT の同意に数えない", async () => {
    window.localStorage.setItem("novelai_api_key_consent", "true");
    const first = renderHook(() => useNanogptStatus(true, "nanogpt", "all"));
    expect(first.result.current.consentRequired).toBe(true);
    first.unmount();

    window.localStorage.setItem("nanogpt_api_key_consent", "all");
    const second = renderHook(() => useNanogptStatus(true, "nanogpt", "all"));
    expect(second.result.current.consentRequired).toBe(false);
    await waitFor(() => expect(second.result.current.usage).not.toBeNull());
  });

  it("補助だけに同意したあと、文章も NanoGPT で生成する構成では同意を取り直す", async () => {
    window.localStorage.setItem("nanogpt_api_key_consent", "auxOnly");
    const { result, rerender } = renderHook(
      ({ scope }: { scope: "auxOnly" | "textOnly" | "all" }) =>
        useNanogptStatus(true, "novelai", scope),
      { initialProps: { scope: "auxOnly" } },
    );
    expect(result.current.consentRequired).toBe(false);

    rerender({ scope: "textOnly" });
    expect(result.current.consentRequired).toBe(true);
    expect(result.current.consentReconfirm).toBe(true);
    expect(result.current.consentGiven).toBe(true);

    act(() => result.current.acceptConsent());
    expect(result.current.consentRequired).toBe(false);
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe(
      "textOnly",
    );
    // 絵も NanoGPT で描く構成では、もう一度確かめる
    rerender({ scope: "all" });
    expect(result.current.consentRequired).toBe(true);
    // 狭い構成へ戻しても、広い範囲の同意は残す
    act(() => result.current.acceptConsent());
    rerender({ scope: "auxOnly" });
    expect(result.current.consentRequired).toBe(false);
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe("all");
  });

  it("範囲を覚える前の同意は、補助だけの同意として読む", () => {
    window.localStorage.setItem("nanogpt_api_key_consent", "true");
    const aux = renderHook(() => useNanogptStatus(true, "novelai", "auxOnly"));
    expect(aux.result.current.consentRequired).toBe(false);
    const text = renderHook(() =>
      useNanogptStatus(true, "novelai", "textOnly"),
    );
    expect(text.result.current.consentRequired).toBe(true);
    expect(text.result.current.consentReconfirm).toBe(true);
  });

  it("補助の送り先だけ NanoGPT の構成でも、同意するまで利用状況を読まない", async () => {
    // 画像は NovelAI。同意を確かめる構成かは SettingsProvider が決めて渡す
    const { result } = renderHook(() =>
      useNanogptStatus(true, "novelai", "auxOnly"),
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
      useNanogptStatus(true, "novelai", null),
    );
    expect(result.current.consentRequired).toBe(false);
    // 設定で NanoGPT を選ぶ前に確かめるかは、この値で決める
    expect(result.current.consentGiven).toBe(false);
    await waitFor(() => expect(result.current.usage).not.toBeNull());
  });
  it("バックエンドから読めなかったときは、前の数字を残して失敗を伝える", async () => {
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    await waitFor(() => expect(result.current.usage).not.toBeNull());
    expect(result.current.fetchFailed).toBe(false);

    api.fetchNanogptUsage.mockRejectedValue(new Error("503"));
    let outcome: Awaited<ReturnType<typeof result.current.refresh>> | null =
      null;
    await act(async () => {
      outcome = await result.current.refresh(true);
    });
    expect(outcome).toEqual({ usage: usage(92), fresh: false });
    expect(result.current.fetchFailed).toBe(true);
    expect(result.current.usage?.daily_images?.remaining).toBe(92);

    api.fetchNanogptUsage.mockResolvedValue(usage(90));
    await act(async () => {
      outcome = await result.current.refresh(true);
    });
    expect(outcome).toEqual({ usage: usage(90), fresh: true });
    expect(result.current.fetchFailed).toBe(false);
  });

  it("前後して届いた古い応答で、表示と料金を戻さない", async () => {
    api.fetchNanogptUsage.mockResolvedValue(
      usage(92, { reference: 1, charged: 1 }),
    );
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    await waitFor(() => expect(result.current.chargedUsd).toBeCloseTo(1));

    let finishOld: (value: NanogptUsage) => void = () => {};
    api.fetchNanogptUsage.mockReturnValueOnce(
      new Promise<NanogptUsage>((resolve) => {
        finishOld = resolve;
      }),
    );
    api.fetchNanogptUsage.mockResolvedValueOnce(
      usage(80, { reference: 2, charged: 2 }),
    );
    let older: Promise<unknown> | null = null;
    await act(async () => {
      older = result.current.refresh();
      await result.current.refresh();
    });
    expect(result.current.chargedUsd).toBeCloseTo(2);
    await act(async () => {
      finishOld(usage(90, { reference: 1, charged: 1 }));
      await older;
    });
    expect(result.current.usage?.daily_images?.remaining).toBe(80);
    expect(result.current.chargedUsd).toBeCloseTo(2);

    api.fetchNanogptUsage.mockResolvedValue(
      usage(80, { reference: 2, charged: 2 }),
    );
    await act(async () => {
      await result.current.refresh();
    });
    expect(result.current.referenceUsd).toBeCloseTo(2);
    expect(result.current.chargedUsd).toBeCloseTo(2);
  });

  it("表示しない設定でも、残りを読み直せなかったときは確認を出す", async () => {
    window.sessionStorage.setItem(IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY, "true");
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    await waitFor(() => expect(result.current.usage).not.toBeNull());

    // このアプリのバックエンドに届かない
    api.fetchNanogptUsage.mockRejectedValue(new Error("503"));
    let answer: Promise<boolean> | null = null;
    await act(async () => {
      answer = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch).toEqual({
        count: 3,
        upTo: false,
        remaining: null,
      }),
    );
    act(() => result.current.resolveImageBatch(false, false));
    await expect(answer).resolves.toBe(false);

    // NanoGPT から読み直せず、前に読めた数字に error が付いて返る
    api.fetchNanogptUsage.mockResolvedValue({
      ...usage(92),
      error: "unreachable",
    });
    await act(async () => {
      answer = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch?.remaining).toBeNull(),
    );
    act(() => result.current.resolveImageBatch(true, false));
    await expect(answer).resolves.toBe(true);

    // 読めて残りに収まれば、表示しない設定どおり出さない
    api.fetchNanogptUsage.mockResolvedValue(usage(92));
    await expect(result.current.confirmImageBatch(3)).resolves.toBe(true);
    expect(result.current.pendingImageBatch).toBeNull();
  });
  it("サブスクリプションの対象外の画像モデルでは、今日の残りと比べずに表示しない設定に従う", async () => {
    // 1 枚ごとに残高から支払うモデルは枠を使わないので、枠の残りが 0 でも生成は止まらない
    api.fetchNanogptUsage.mockResolvedValue({
      ...usage(0),
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
      image_model_included: false,
    });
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

    await expect(result.current.confirmImageBatch(3)).resolves.toBe(true);
    expect(result.current.pendingImageBatch).toBeNull();
  });

  it("従量課金専用のキーでも、対象の画像モデルで残りを超えるときは毎回確かめる", async () => {
    // 対象の画像モデルは 1 日の枠を使うので、残りと比べる
    api.fetchNanogptUsage.mockResolvedValue({
      ...usage(2),
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
      image_model_included: true,
    });
    const { result } = renderHook(() => useNanogptStatus(true, "nanogpt"));
    let first: Promise<boolean> | null = null;
    await act(async () => {
      first = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch?.remaining).toBe(2),
    );
    act(() => result.current.resolveImageBatch(true, true));
    await expect(first).resolves.toBe(true);

    let second: Promise<boolean> | null = null;
    await act(async () => {
      second = result.current.confirmImageBatch(3);
    });
    await waitFor(() =>
      expect(result.current.pendingImageBatch).not.toBeNull(),
    );
    act(() => result.current.resolveImageBatch(false, false));
    await expect(second).resolves.toBe(false);
  });
});
