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

function makeSettings() {
  return {
    nanogpt: {
      consentScope: "all" as "all" | "textOnly" | "auxOnly" | null,
      consentRequired: true,
      consentReconfirm: false,
      acceptConsent: vi.fn(),
    },
    setAuxTextProvider: vi.fn(async (_next: string) => true),
  };
}

const settings = vi.hoisted(() => ({
  value: null as unknown as ReturnType<typeof makeSettings>,
  showNotification: vi.fn(),
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

vi.mock("../../contexts/NotificationContext", () => ({
  useNotification: () => ({ showNotification: settings.showNotification }),
}));

beforeEach(async () => {
  vi.useFakeTimers();
  await i18n.changeLanguage("ja");
  window.localStorage.clear();
  settings.value = makeSettings();
  settings.showNotification.mockReset();
});

/** 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成にする */
function useAuxOnlySetup() {
  settings.value.nanogpt.consentScope = "auxOnly";
}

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
    settings.value.nanogpt.consentScope = "textOnly";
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
    // 同意した範囲も覚える
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe("all");
    expect(window.localStorage.getItem("novelai_api_key_consent")).toBeNull();
    expect(settings.value.nanogpt.acceptConsent).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("api-key-consent-reconfirm")).toBeNull();
  });

  it("前の同意より広く使う構成では、あらためて確かめることを伝える", () => {
    settings.value.nanogpt.consentScope = "textOnly";
    settings.value.nanogpt.consentReconfirm = true;
    render(<NanoGptConsentGate />);
    expect(
      screen.getByTestId("api-key-consent-reconfirm").textContent,
    ).toContain("前回の同意より広い用途");
    fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe(
      "textOnly",
    );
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
    // 設定ファイルで決まる構成なので、送り先は書き換えない
    expect(settings.value.setAuxTextProvider).not.toHaveBeenCalled();
  });

  it("補助の送り先だけ NanoGPT の構成では、補助にだけ使うことと、断ると戻すことを伝える", () => {
    useAuxOnlySetup();
    render(<NanoGptConsentGate />);
    const dialog = screen.getByTestId("api-key-consent-nanogpt");
    expect(dialog.textContent).toContain("本文以外の補助の文章生成");
    expect(dialog.textContent).toContain("本文と絵はNanoGPTへ送りません");
    expect(dialog.textContent).not.toContain("立ち絵を生成します");
    expect(dialog.textContent).not.toContain("絵はNovelAIで生成します");
    expect(dialog.textContent).toContain(
      "送り先を「NovelAI のまま」に戻して続けます",
    );
    expect(
      screen.getByRole("button", { name: "NovelAI のままに戻す" }),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "キャンセル" })).toBeNull();
  });

  it("補助の送り先だけ NanoGPT の構成で断ると、送り先を戻して知らせ、アプリは止めない", async () => {
    useAuxOnlySetup();
    render(<NanoGptConsentGate />);
    fireEvent.click(
      screen.getByRole("button", { name: "NovelAI のままに戻す" }),
    );
    await act(async () => {
      vi.advanceTimersByTime(300);
    });
    expect(settings.value.setAuxTextProvider).toHaveBeenCalledWith("default");
    expect(settings.showNotification).toHaveBeenCalledWith(
      "info",
      "補助の文章生成を NovelAI に戻しました",
      expect.stringContaining("設定の「補助の文章生成」で選び直せます"),
    );
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBeNull();
    expect(settings.value.nanogpt.acceptConsent).not.toHaveBeenCalled();
    expect(screen.queryByTestId("nanogpt-consent-declined")).toBeNull();
  });

  it("送り先を戻せなかったときは、再読み込みの案内を出して先へ進ませない", async () => {
    useAuxOnlySetup();
    settings.value.setAuxTextProvider.mockResolvedValue(false);
    render(<NanoGptConsentGate />);
    fireEvent.click(
      screen.getByRole("button", { name: "NovelAI のままに戻す" }),
    );
    await act(async () => {
      vi.advanceTimersByTime(300);
    });
    expect(settings.showNotification).not.toHaveBeenCalled();
    expect(screen.getByTestId("nanogpt-consent-declined")).toBeTruthy();
  });
});
