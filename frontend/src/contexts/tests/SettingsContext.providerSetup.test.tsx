import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SettingsProvider, useSettings } from "../SettingsContext";

/** 代役のサーバー。/health と /api/settings/user だけに答える */
let health: Record<string, unknown>;
let userSettings: Record<string, unknown>;
let failSave: boolean;
/** 保存のあとでサーバーの判定が変わる分(読み取り専用の値) */
let afterSave: Record<string, unknown>;

function jsonResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
    text: async () => JSON.stringify(body),
    headers: new Headers(),
  } as Response;
}

const fetchMock = vi.fn(
  async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith("/health")) return jsonResponse(health);
    if (url.endsWith("/settings/user")) {
      if (init?.method === "PUT") {
        if (failSave) return { ok: false, status: 500 } as Response;
        userSettings = {
          ...userSettings,
          ...JSON.parse(String(init.body)),
          ...afterSave,
        };
      }
      return jsonResponse(userSettings);
    }
    // ほか(自分自身モード・メモリ・残高など)は読めないものとして扱う
    return { ok: false, status: 500 } as Response;
  },
);

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  health = { image_provider: "novelai", feeling_provider: "novelai" };
  userSettings = {
    nsfw_mode: false,
    difficulty: "normal",
    aux_text_provider: "default",
    aux_text_provider_options: [],
    novelai_text_in_use: true,
  };
  failSave = false;
  afterSave = {};
  fetchMock.mockClear();
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(console, "warn").mockImplementation(() => {});
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function Probe() {
  const { state, nanogpt, setAuxTextProvider, resetSettings } = useSettings();
  return (
    <>
      <div data-testid="loaded">{state.userSettingsLoaded ? "yes" : "no"}</div>
      <div data-testid="text">{state.textProvider ?? "null"}</div>
      <div data-testid="image">{state.imageProvider}</div>
      <div data-testid="aux">{state.auxTextProvider}</div>
      <div data-testid="aux-options">
        {state.auxTextProviderOptions.join(",")}
      </div>
      <div data-testid="nanogpt-in-use">{String(state.nanogptInUse)}</div>
      <div data-testid="nanogpt-text">{String(state.nanogptTextInUse)}</div>
      <div data-testid="nanogpt-configured">
        {String(state.nanogptConfigured)}
      </div>
      <div data-testid="novelai-text">{String(state.novelaiTextInUse)}</div>
      <div data-testid="consent-required">
        {String(nanogpt.consentRequired)}
      </div>
      <div data-testid="save-result" />
      <button
        type="button"
        onClick={async () => {
          const saved = await setAuxTextProvider("nanogpt");
          const target = document.querySelector('[data-testid="save-result"]');
          if (target) target.textContent = String(saved);
        }}
      >
        aux-nanogpt
      </button>
      <button type="button" onClick={() => resetSettings()}>
        reset
      </button>
    </>
  );
}

async function renderLoaded() {
  render(
    <SettingsProvider>
      <Probe />
    </SettingsProvider>,
  );
  await waitFor(() =>
    expect(screen.getByTestId("loaded").textContent).toBe("yes"),
  );
}

function text(id: string): string | null {
  return screen.getByTestId(id).textContent;
}

function readSaved(): Record<string, unknown> {
  return JSON.parse(localStorage.getItem("app_settings") ?? "{}");
}

describe("SettingsContext いまの構成(文章のプロバイダーと補助の送り先)", () => {
  it("文章のプロバイダーを /health から読み、空白と大文字小文字をそろえる", async () => {
    health = { image_provider: "novelai", feeling_provider: " NanoGPT " };
    await renderLoaded();
    await waitFor(() => expect(text("text")).toBe("nanogpt"));
    expect(text("image")).toBe("novelai");
  });

  it("知らない値の文章のプロバイダーは null にする", async () => {
    health = { image_provider: "novelai", feeling_provider: "something" };
    await renderLoaded();
    await waitFor(() => expect(text("image")).toBe("novelai"));
    expect(text("text")).toBe("null");
  });

  it("補助の送り先と回せる送り先をユーザー設定から読み、localStorage には書かない", async () => {
    userSettings = {
      ...userSettings,
      aux_text_provider: "openrouter",
      aux_text_provider_options: ["openrouter", "nanogpt"],
    };
    await renderLoaded();
    expect(text("aux")).toBe("openrouter");
    expect(text("aux-options")).toBe("openrouter,nanogpt");
    await waitFor(() => expect(text("text")).toBe("novelai"));

    await waitFor(() => expect(readSaved().language).toBeDefined());
    const saved = readSaved();
    expect(saved).not.toHaveProperty("textProvider");
    expect(saved).not.toHaveProperty("auxTextProvider");
    expect(saved).not.toHaveProperty("auxTextProviderOptions");
  });

  it("知らない値の補助の送り先は「NovelAI のまま」として扱う", async () => {
    userSettings = { ...userSettings, aux_text_provider: "unknown" };
    await renderLoaded();
    expect(text("aux")).toBe("default");
  });

  it("設定を初期化しても、サーバーの構成と判定は引き継ぐ", async () => {
    health = { image_provider: "novelai", feeling_provider: "nanogpt" };
    userSettings = {
      ...userSettings,
      aux_text_provider: "nanogpt",
      aux_text_provider_options: ["nanogpt"],
      novelai_text_in_use: false,
      nanogpt_in_use: true,
      nanogpt_text_in_use: true,
      nanogpt_configured: true,
    };
    localStorage.setItem("nanogpt_api_key_consent", "textOnly");
    await renderLoaded();
    await waitFor(() => expect(text("text")).toBe("nanogpt"));

    fireEvent.click(screen.getByRole("button", { name: "reset" }));

    expect(text("loaded")).toBe("yes");
    expect(text("text")).toBe("nanogpt");
    expect(text("image")).toBe("novelai");
    expect(text("aux")).toBe("nanogpt");
    expect(text("aux-options")).toBe("nanogpt");
    expect(text("nanogpt-in-use")).toBe("true");
    expect(text("nanogpt-text")).toBe("true");
    expect(text("nanogpt-configured")).toBe("true");
    expect(text("novelai-text")).toBe("false");
  });

  it("補助の送り先を保存し、サーバーの判定を読み直す", async () => {
    userSettings = {
      ...userSettings,
      aux_text_provider_options: ["nanogpt"],
    };
    localStorage.setItem("nanogpt_api_key_consent", "auxOnly");
    await renderLoaded();

    // 保存すると、サーバーは NanoGPT へ送る構成になったと返す
    afterSave = { nanogpt_in_use: true };
    fireEvent.click(screen.getByRole("button", { name: "aux-nanogpt" }));

    await waitFor(() => expect(text("save-result")).toBe("true"));
    expect(text("aux")).toBe("nanogpt");
    expect(text("nanogpt-in-use")).toBe("true");
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === "PUT");
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({
      aux_text_provider: "nanogpt",
    });
  });

  it("補助の送り先を保存できなければ、選択を元へ戻して false を返す", async () => {
    failSave = true;
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: "aux-nanogpt" }));

    await waitFor(() => expect(text("save-result")).toBe("false"));
    expect(text("aux")).toBe("default");
  });

  it("補助の送り先にだけ NanoGPT を選んでいる構成でも、同意の無いブラウザでは同意を確かめる", async () => {
    userSettings = {
      ...userSettings,
      aux_text_provider: "nanogpt",
      aux_text_provider_options: ["nanogpt"],
      nanogpt_in_use: true,
      nanogpt_image_in_use: false,
      nanogpt_text_in_use: false,
    };
    await renderLoaded();
    expect(text("consent-required")).toBe("true");
  });

  it("NanoGPT へ送らない構成では、同意を確かめない", async () => {
    // 送り先に選んでいても、準備が済んでおらず回らないあいだは確かめない
    userSettings = {
      ...userSettings,
      aux_text_provider: "nanogpt",
      aux_text_provider_options: [],
      nanogpt_in_use: false,
    };
    await renderLoaded();
    expect(text("consent-required")).toBe("false");
  });
});
