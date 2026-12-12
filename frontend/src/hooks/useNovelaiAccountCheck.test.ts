import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useNovelaiAccountCheck } from "./useNovelaiAccountCheck";

const api = vi.hoisted(() => ({ fetchAnlasBalance: vi.fn() }));

vi.mock("../apis/anlas", () => ({
  fetchAnlasBalance: api.fetchAnlasBalance,
}));

function makeSettings() {
  return {
    novelaiConsent: {
      grantedScope: null as "all" | "imageOnly" | null,
      accept: vi.fn(),
    },
    setAnlasBalance: vi.fn(),
    setNovelaiTier: vi.fn(),
  };
}

const settings = vi.hoisted(() => ({
  value: null as unknown as ReturnType<typeof makeSettings>,
}));

vi.mock("../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

const fetchMock = vi.fn();

beforeEach(() => {
  settings.value = makeSettings();
  window.localStorage.clear();
  api.fetchAnlasBalance.mockReset();
  api.fetchAnlasBalance.mockResolvedValue({ total: 100 });
  fetchMock.mockReset();
  fetchMock.mockResolvedValue({
    ok: true,
    json: async () => ({ tier: 1 }),
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("useNovelaiAccountCheck", () => {
  it("同意が済むまでプランも残高も確かめず、同意したら 1 回だけ確かめる", async () => {
    const { result, rerender } = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await result.current.startCheck();
    });
    expect(api.fetchAnlasBalance).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();

    settings.value.novelaiConsent.grantedScope = "imageOnly";
    rerender();
    await waitFor(() => expect(result.current.showWarning).toBe(true));
    expect(api.fetchAnlasBalance).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith("/novelai/subscription");
    expect(settings.value.setNovelaiTier).toHaveBeenCalledWith(1);

    // 範囲を広げて同意し直しても、確かめ直さない
    settings.value.novelaiConsent.grantedScope = "all";
    rerender();
    await act(async () => {});
    expect(api.fetchAnlasBalance).toHaveBeenCalledTimes(1);
  });

  it("同意済みなら、頼まれた時点で確かめる", async () => {
    settings.value.novelaiConsent.grantedScope = "all";
    const { result } = renderHook(() => useNovelaiAccountCheck());
    expect(api.fetchAnlasBalance).not.toHaveBeenCalled();
    await act(async () => {
      await result.current.startCheck();
    });
    await waitFor(() => expect(api.fetchAnlasBalance).toHaveBeenCalledTimes(1));
  });

  it("非 Opus の警告で続けると、次からはプランを確かめない", async () => {
    settings.value.novelaiConsent.grantedScope = "all";
    const first = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await first.result.current.startCheck();
    });
    await waitFor(() => expect(first.result.current.showWarning).toBe(true));
    act(() => first.result.current.continueWithoutOpus());
    expect(first.result.current.showWarning).toBe(false);
    first.unmount();

    fetchMock.mockClear();
    const second = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await second.result.current.startCheck();
    });
    await waitFor(() => expect(api.fetchAnlasBalance).toHaveBeenCalledTimes(2));
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
