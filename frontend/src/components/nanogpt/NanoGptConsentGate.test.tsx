import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import NanoGptConsentGate from "./NanoGptConsentGate";

const settings = vi.hoisted(() => ({
  value: {
    state: { nanogptImageInUse: true },
    nanogpt: { consentRequired: true, acceptConsent: vi.fn() },
  },
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

beforeEach(async () => {
  vi.useFakeTimers();
  await i18n.changeLanguage("ja");
  window.localStorage.clear();
  settings.value = {
    state: { nanogptImageInUse: true },
    nanogpt: { consentRequired: true, acceptConsent: vi.fn() },
  };
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("NanoGptConsentGate", () => {
  it("同意が要らないときは何も出さない", () => {
    settings.value.nanogpt.consentRequired = false;
    const { container } = render(<NanoGptConsentGate />);
    expect(container.textContent).toBe("");
  });

  it("NanoGPT の API キーの使い道を出し、NovelAI 向けの文面は出さない", () => {
    render(<NanoGptConsentGate />);
    const dialog = screen.getByTestId("api-key-consent-nanogpt");
    expect(dialog.textContent).toContain("APIキーの利用について");
    expect(dialog.textContent).toContain("NanoGPT APIキー");
    expect(dialog.textContent).toContain("利用状況の取得");
    expect(dialog.textContent).toContain("Subscription only");
    expect(dialog.textContent).not.toContain("NovelAI");
    expect(dialog.textContent).not.toContain("Anlas");
  });

  it("NanoGPT 版では、画像の生成と文章の生成の両方の用途を出す", () => {
    render(<NanoGptConsentGate />);
    const dialog = screen.getByTestId("api-key-consent-nanogpt");
    expect(dialog.textContent).toContain("画像生成");
    expect(dialog.textContent).toContain("立ち絵を生成します");
    expect(dialog.textContent).toContain("いまの絵をNanoGPTへ送って");
  });

  it("絵だけ NovelAI で描く構成では、文章の生成に使うことだけを出す", () => {
    settings.value.state.nanogptImageInUse = false;
    render(<NanoGptConsentGate />);
    const dialog = screen.getByTestId("api-key-consent-nanogpt");
    expect(dialog.textContent).toContain("利用状況の取得");
    expect(dialog.textContent).toContain("絵はNovelAIで生成します");
    // 絵を NanoGPT で描く・絵を NanoGPT へ送る、という用途は出さない
    expect(dialog.textContent).not.toContain("立ち絵を生成します");
    expect(dialog.textContent).not.toContain("NanoGPTへ送");
  });

  it("「同意して続行」で同意を覚え、同意したことを伝える", () => {
    render(<NanoGptConsentGate />);
    fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe("true");
    expect(window.localStorage.getItem("novelai_api_key_consent")).toBeNull();
    expect(settings.value.nanogpt.acceptConsent).toHaveBeenCalledTimes(1);
  });

  it("「キャンセル」では同意を覚えず、再読み込みの案内を出して先へ進ませない", () => {
    render(<NanoGptConsentGate />);
    fireEvent.click(screen.getByRole("button", { name: "キャンセル" }));
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBeNull();
    expect(settings.value.nanogpt.acceptConsent).not.toHaveBeenCalled();
    const declined = screen.getByTestId("nanogpt-consent-declined");
    expect(declined.textContent).toContain("NanoGPTで生成するには");
    expect(screen.getByRole("button", { name: "再読み込み" })).toBeTruthy();
  });
});
