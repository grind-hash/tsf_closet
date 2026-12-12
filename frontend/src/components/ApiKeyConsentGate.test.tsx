import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import i18n from "../i18n";
import ApiKeyConsentGate from "./ApiKeyConsentGate";

type Scope = "all" | "textOnly" | "auxOnly" | "imageOnly";

function makeSettings() {
  return {
    state: {
      imageProvider: "novelai",
      nanogptTextInUse: true,
    },
    configLoaded: true,
    nanogpt: {
      consentScope: "textOnly" as Scope | null,
      consentRequired: true,
      consentReconfirm: false,
      acceptConsent: vi.fn(),
    },
    novelaiConsent: {
      grantedScope: null as Scope | null,
      accept: vi.fn(),
    },
    setAuxTextProvider: vi.fn(async (_next: string) => true),
  };
}

const settings = vi.hoisted(() => ({
  value: null as unknown as ReturnType<typeof makeSettings>,
  showNotification: vi.fn(),
}));

vi.mock("../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

vi.mock("../contexts/NotificationContext", () => ({
  useNotification: () => ({ showNotification: settings.showNotification }),
}));

beforeEach(async () => {
  vi.useFakeTimers();
  await i18n.changeLanguage("ja");
  window.localStorage.clear();
  settings.value = makeSettings();
  settings.showNotification.mockReset();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

function renderGate(path = "/play/new") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ApiKeyConsentGate />
    </MemoryRouter>,
  );
}

/** 閉じる動き(200ms)のあとで onConsent / onDecline が呼ばれる */
function finishAnimation() {
  act(() => {
    vi.advanceTimersByTime(300);
  });
}

/** 文章も絵も NanoGPT で生成する構成にする(NovelAI のキーは使わない) */
function useNanogptOnlySetup() {
  settings.value.state.imageProvider = "nanogpt";
  settings.value.nanogpt.consentScope = "all";
}

/** 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成にする */
function useAuxOnlySetup() {
  settings.value.state.nanogptTextInUse = false;
  settings.value.nanogpt.consentScope = "auxOnly";
}

describe("ApiKeyConsentGate", () => {
  it("構成を読み込むまでは何も出さない", () => {
    settings.value.configLoaded = false;
    const { container } = renderGate();
    expect(container.textContent).toBe("");
  });

  it("同意が済んでいれば何も出さない", () => {
    settings.value.nanogpt.consentRequired = false;
    settings.value.novelaiConsent.grantedScope = "imageOnly";
    const { container } = renderGate();
    expect(container.textContent).toBe("");
  });

  describe("絵は NovelAI・文章は NanoGPT の構成で、両方の同意が要るとき", () => {
    it("1 つのダイアログにまとめ、キーごとの用途は畳んで要約を出す", () => {
      renderGate();
      expect(screen.queryByTestId("api-key-consent-nanogpt")).toBeNull();
      expect(screen.queryByTestId("api-key-consent-novelai")).toBeNull();
      const dialog = screen.getByTestId("api-key-consent-combined");
      expect(dialog.textContent).toContain(
        "NovelAIとNanoGPTのAPIキーを、それぞれ以下の目的で利用します",
      );

      const novelai = screen.getByRole("button", {
        name: /NovelAI の API キーの利用目的/,
      });
      const nanogpt = screen.getByRole("button", {
        name: /NanoGPT の API キーの利用目的/,
      });
      expect(novelai.getAttribute("aria-expanded")).toBe("false");
      expect(nanogpt.getAttribute("aria-expanded")).toBe("false");
      // 絵だけに使う NovelAI は文章の用途を、文章だけに使う NanoGPT は絵の用途を出さない
      expect(novelai.textContent).toContain("プラン情報・残高の取得、画像生成");
      expect(novelai.textContent).not.toContain("テキスト生成");
      expect(nanogpt.textContent).toContain("利用状況の取得、テキスト生成");
      expect(nanogpt.textContent).not.toContain("画像生成");
      // 詳しい用途は畳んである
      const novelaiPanel = document.getElementById(
        novelai.getAttribute("aria-controls") ?? "",
      );
      expect(novelaiPanel?.hidden).toBe(true);
      // キーの種類のおすすめと、キーの送り先の説明は畳まずに出す
      expect(dialog.textContent).toContain("Subscription only");
      expect(dialog.textContent).toContain(
        "それぞれのサービス（NovelAI・NanoGPT）以外へ送信",
      );
    });

    it("見出しを押すと、そのキーの詳しい用途だけが開く", () => {
      renderGate();
      const novelai = screen.getByRole("button", {
        name: /NovelAI の API キーの利用目的/,
      });
      fireEvent.click(novelai);
      expect(novelai.getAttribute("aria-expanded")).toBe("true");
      const panel = document.getElementById(
        novelai.getAttribute("aria-controls") ?? "",
      );
      expect(panel?.hidden).toBe(false);
      expect(panel?.textContent).toContain(
        "NovelAIのテキスト生成には使用しません",
      );
      expect(
        screen
          .getByRole("button", { name: /NanoGPT の API キーの利用目的/ })
          .getAttribute("aria-expanded"),
      ).toBe("false");

      fireEvent.click(novelai);
      expect(panel?.hidden).toBe(true);
    });

    it("「同意して続行」で両方の同意を、それぞれの範囲で覚える", () => {
      renderGate();
      fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
      finishAnimation();
      expect(window.localStorage.getItem("novelai_api_key_consent")).toBe(
        "imageOnly",
      );
      expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe(
        "textOnly",
      );
      expect(settings.value.novelaiConsent.accept).toHaveBeenCalledWith(
        "imageOnly",
      );
      expect(settings.value.nanogpt.acceptConsent).toHaveBeenCalledTimes(1);
    });

    it("「キャンセル」では同意を覚えず、再読み込みの案内を出して先へ進ませない", () => {
      renderGate();
      fireEvent.click(screen.getByRole("button", { name: "キャンセル" }));
      finishAnimation();
      expect(window.localStorage.getItem("novelai_api_key_consent")).toBeNull();
      expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBeNull();
      const declined = screen.getByTestId("api-key-consent-declined");
      expect(declined.textContent).toContain("NovelAIとNanoGPTで生成するには");
      expect(screen.getByRole("button", { name: "再読み込み" })).toBeTruthy();
    });

    it("設定画面など、生成しない画面から開いてもまとめて出す", () => {
      renderGate("/settings");
      expect(screen.getByTestId("api-key-consent-combined")).toBeTruthy();
    });

    it("片方の同意だけ済んでいれば、残りの 1 つだけを出す", () => {
      settings.value.novelaiConsent.grantedScope = "imageOnly";
      renderGate();
      expect(screen.queryByTestId("api-key-consent-combined")).toBeNull();
      const dialog = screen.getByTestId("api-key-consent-nanogpt");
      // 文章だけに使うことを出す
      expect(dialog.textContent).toContain("絵はNovelAIで生成します");
      expect(dialog.textContent).not.toContain("立ち絵を生成します");
    });
  });

  describe("フォーカスをダイアログの中に閉じ込める", () => {
    function renderWithBackground() {
      return render(
        <MemoryRouter initialEntries={["/play/new"]}>
          <button type="button">背後の画面のボタン</button>
          <ApiKeyConsentGate />
        </MemoryRouter>,
      );
    }

    it("まとめたダイアログでは、端で Tab を押すと反対の端へ戻る", () => {
      renderWithBackground();
      const consent = screen.getByRole("button", { name: "同意して続行" });
      const first = screen.getByRole("button", {
        name: /NovelAI の API キーの利用目的/,
      });
      expect(document.activeElement).toBe(consent);

      fireEvent.keyDown(consent, { key: "Tab" });
      expect(document.activeElement).toBe(first);

      fireEvent.keyDown(first, { key: "Tab", shiftKey: true });
      expect(document.activeElement).toBe(consent);
    });

    it("1 つだけのダイアログでも、背後の画面へ移ったフォーカスを同意ボタンへ戻す", () => {
      settings.value.novelaiConsent.grantedScope = "imageOnly";
      renderWithBackground();
      const dialog = screen.getByTestId("api-key-consent-nanogpt");
      const consent = within(dialog).getByRole("button", {
        name: "同意して続行",
      });

      act(() => {
        screen.getByRole("button", { name: "背後の画面のボタン" }).focus();
      });
      expect(document.activeElement).toBe(consent);

      fireEvent.keyDown(consent, { key: "Tab" });
      expect(document.activeElement).toBe(
        within(dialog).getByRole("button", { name: "キャンセル" }),
      );
    });
  });

  it("Prompt Expander の画面では、文章も絵も NovelAI で作るので、その範囲でまとめる", () => {
    renderGate("/prompt-expander");
    const novelai = screen.getByRole("button", {
      name: /NovelAI の API キーの利用目的/,
    });
    expect(novelai.textContent).toContain(
      "プラン情報・残高の取得、画像生成、テキスト生成",
    );
    fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
    finishAnimation();
    expect(window.localStorage.getItem("novelai_api_key_consent")).toBe("all");
  });

  describe("NanoGPT だけを使う構成", () => {
    it("NanoGPT の用途だけを出し、NovelAI 向けの文面は出さない", () => {
      useNanogptOnlySetup();
      renderGate();
      const dialog = screen.getByTestId("api-key-consent-nanogpt");
      expect(dialog.textContent).toContain("NanoGPT APIキー");
      expect(dialog.textContent).toContain("利用状況の取得");
      expect(dialog.textContent).toContain("立ち絵を生成します");
      expect(dialog.textContent).toContain("いまの絵をNanoGPTへ送って");
      expect(dialog.textContent).toContain("Subscription only");
      expect(dialog.textContent).not.toContain("NovelAI");
      expect(dialog.textContent).not.toContain("Anlas");
    });

    it("同意すると範囲も覚え、断ると再読み込みを案内する", () => {
      useNanogptOnlySetup();
      const { unmount } = renderGate();
      fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
      finishAnimation();
      expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe(
        "all",
      );
      expect(window.localStorage.getItem("novelai_api_key_consent")).toBeNull();
      expect(settings.value.nanogpt.acceptConsent).toHaveBeenCalledTimes(1);
      unmount();

      window.localStorage.clear();
      renderGate();
      fireEvent.click(screen.getByRole("button", { name: "キャンセル" }));
      finishAnimation();
      expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBeNull();
      expect(
        screen.getByTestId("api-key-consent-declined").textContent,
      ).toContain("NanoGPTで生成するには");
      // 設定ファイルで決まる構成なので、送り先は書き換えない
      expect(settings.value.setAuxTextProvider).not.toHaveBeenCalled();
    });

    it("前の同意より広く使う構成では、あらためて確かめることを伝える", () => {
      useNanogptOnlySetup();
      settings.value.nanogpt.consentReconfirm = true;
      renderGate();
      expect(
        screen.getByTestId("api-key-consent-reconfirm").textContent,
      ).toContain("前回の同意より広い用途");
    });
  });

  describe("NovelAI だけを使う構成", () => {
    it("NovelAI の同意を出し、断ると再読み込みを案内する", () => {
      settings.value.state.nanogptTextInUse = false;
      settings.value.nanogpt.consentScope = null;
      settings.value.nanogpt.consentRequired = false;
      renderGate();
      const dialog = screen.getByTestId("api-key-consent-novelai");
      expect(dialog.textContent).toContain("NovelAI APIキー");
      expect(dialog.textContent).toContain("テキスト生成");
      fireEvent.click(screen.getByRole("button", { name: "キャンセル" }));
      finishAnimation();
      expect(
        screen.getByTestId("api-key-consent-declined").textContent,
      ).toContain("NovelAI機能を使用するには");
    });

    it("絵だけに同意したあとで NovelAI で文章も作る構成になったら、取り直す", () => {
      settings.value.state.nanogptTextInUse = false;
      settings.value.nanogpt.consentScope = null;
      settings.value.nanogpt.consentRequired = false;
      settings.value.novelaiConsent.grantedScope = "imageOnly";
      renderGate();
      expect(
        screen.getByTestId("api-key-consent-reconfirm").textContent,
      ).toContain("前回の同意より広い用途");
      fireEvent.click(screen.getByRole("button", { name: "同意して続行" }));
      finishAnimation();
      expect(settings.value.novelaiConsent.accept).toHaveBeenCalledWith("all");
    });
  });

  describe("補助の文章生成の送り先にだけ NanoGPT を選んでいる構成", () => {
    it("まとめずに NanoGPT の同意を先に出し、断ると戻すことを伝える", () => {
      useAuxOnlySetup();
      renderGate();
      expect(screen.queryByTestId("api-key-consent-combined")).toBeNull();
      const dialog = screen.getByTestId("api-key-consent-nanogpt");
      expect(dialog.textContent).toContain("本文以外の補助の文章生成");
      // 本文の生成は NovelAI だが、要約・判定のために本文を送ることは伝える
      expect(dialog.textContent).toContain("本文と絵はNovelAIで生成します");
      expect(dialog.textContent).toContain(
        "会話や心境などの文章をNanoGPTへ送ることがあります",
      );
      expect(dialog.textContent).not.toContain("立ち絵を生成します");
      expect(dialog.textContent).toContain(
        "送り先を「NovelAI のまま」に戻して続けます",
      );
      expect(
        within(dialog).getByRole("button", { name: "NovelAI のままに戻す" }),
      ).toBeTruthy();
      expect(
        within(dialog).queryByRole("button", { name: "キャンセル" }),
      ).toBeNull();
    });

    it("断ると送り先を戻して知らせ、アプリは止めない", async () => {
      useAuxOnlySetup();
      renderGate();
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
      expect(screen.queryByTestId("api-key-consent-declined")).toBeNull();
    });

    it("送り先を戻せなかったときは、再読み込みの案内を出して先へ進ませない", async () => {
      useAuxOnlySetup();
      settings.value.setAuxTextProvider.mockResolvedValue(false);
      renderGate();
      fireEvent.click(
        screen.getByRole("button", { name: "NovelAI のままに戻す" }),
      );
      await act(async () => {
        vi.advanceTimersByTime(300);
      });
      expect(settings.showNotification).not.toHaveBeenCalled();
      expect(screen.getByTestId("api-key-consent-declined")).toBeTruthy();
    });

    it.each([
      ["同意して続行", "acceptConsent"],
      ["NovelAI のままに戻す", "setAuxTextProvider"],
    ] as const)("「%s」のあとに出す NovelAI の同意は、透明のまま残さない", async (label, action) => {
      useAuxOnlySetup();
      const finishAux = () => {
        settings.value.nanogpt.consentRequired = false;
        if (action === "setAuxTextProvider") {
          settings.value.nanogpt.consentScope = null;
        }
      };
      settings.value.nanogpt.acceptConsent.mockImplementation(finishAux);
      settings.value.setAuxTextProvider.mockImplementation(async () => {
        finishAux();
        return true;
      });
      const { rerender } = renderGate();
      // 開く動き(50ms)が終わってから押す
      act(() => {
        vi.advanceTimersByTime(100);
      });
      fireEvent.click(screen.getByRole("button", { name: label }));
      await act(async () => {
        vi.advanceTimersByTime(300);
      });
      // 実際のアプリでは SettingsContext の更新で描き直される
      rerender(
        <MemoryRouter initialEntries={["/play/new"]}>
          <ApiKeyConsentGate />
        </MemoryRouter>,
      );
      act(() => {
        vi.advanceTimersByTime(100);
      });
      const overlay = screen.getByTestId("api-key-consent-novelai");
      expect(overlay.classList.contains("is-visible")).toBe(true);
      // 開いた直後に同意ボタンへフォーカスがある
      expect(document.activeElement?.textContent).toBe("同意して続行");
    });

    it("補助の同意が済むと、NovelAI の同意を 1 つで出す", () => {
      useAuxOnlySetup();
      settings.value.nanogpt.consentRequired = false;
      renderGate();
      expect(screen.getByTestId("api-key-consent-novelai")).toBeTruthy();
      expect(screen.queryByTestId("api-key-consent-combined")).toBeNull();
    });
  });
});
