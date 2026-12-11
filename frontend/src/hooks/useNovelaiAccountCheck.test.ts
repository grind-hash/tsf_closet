import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { saveApiKeyConsent } from "../components/apiKeyConsentStorage";
import { useNovelaiAccountCheck } from "./useNovelaiAccountCheck";

vi.mock("../apis/anlas", () => ({
  fetchAnlasBalance: vi.fn(async () => null),
}));

function makeSettings() {
  return {
    state: { nanogptTextInUse: true, userSettingsLoaded: true },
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

beforeEach(() => {
  settings.value = makeSettings();
  window.localStorage.clear();
  // プランの確認(fetch)は通さない
  window.localStorage.setItem("novelai_opus_confirmed", "true");
});

describe("useNovelaiAccountCheck", () => {
  it("文章を NanoGPT で生成する構成では、絵だけの範囲で同意を確かめる", async () => {
    const { result } = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await result.current.startCheck();
    });
    expect(result.current.showConsent).toBe(true);
    expect(result.current.consentScope).toBe("imageOnly");
    expect(result.current.consentReconfirm).toBe(false);
  });

  it("絵だけに同意したあとで NovelAI で文章も生成する構成になったら、同意を取り直す", async () => {
    saveApiKeyConsent("novelai", "imageOnly");
    const { result, rerender } = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await result.current.startCheck();
    });
    expect(result.current.showConsent).toBe(false);

    settings.value.state.nanogptTextInUse = false;
    rerender();
    expect(result.current.showConsent).toBe(true);
    expect(result.current.consentScope).toBe("all");
    expect(result.current.consentReconfirm).toBe(true);

    // 同意の画面が範囲を保存してから onConsent を呼ぶ
    saveApiKeyConsent("novelai", "all");
    await act(async () => {
      await result.current.acceptConsent();
    });
    expect(result.current.showConsent).toBe(false);
  });

  it("構成を読み込む前と、確認を始める前は、範囲を判定しない", async () => {
    saveApiKeyConsent("novelai", "imageOnly");
    settings.value.state.nanogptTextInUse = false;
    settings.value.state.userSettingsLoaded = false;
    const { result, rerender } = renderHook(() => useNovelaiAccountCheck());
    expect(result.current.showConsent).toBe(false);
    await act(async () => {
      await result.current.startCheck();
    });
    expect(result.current.showConsent).toBe(false);

    settings.value.state.nanogptTextInUse = true;
    settings.value.state.userSettingsLoaded = true;
    rerender();
    expect(result.current.showConsent).toBe(false);
  });

  it("範囲を覚える前の同意は、文章も絵もの同意として読む", async () => {
    window.localStorage.setItem("novelai_api_key_consent", "true");
    settings.value.state.nanogptTextInUse = false;
    const { result } = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await result.current.startCheck();
    });
    expect(result.current.showConsent).toBe(false);
  });

  it("取り直しを断ると、先へ進ませない", async () => {
    saveApiKeyConsent("novelai", "imageOnly");
    settings.value.state.nanogptTextInUse = false;
    const { result } = renderHook(() => useNovelaiAccountCheck());
    await act(async () => {
      await result.current.startCheck();
    });
    expect(result.current.showConsent).toBe(true);
    act(() => result.current.declineConsent());
    expect(result.current.showConsent).toBe(false);
    expect(result.current.consentDeclined).toBe(true);
  });
});
