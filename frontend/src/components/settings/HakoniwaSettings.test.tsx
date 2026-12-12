import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import { SettingsProvider } from "../../contexts/SettingsContext";
import i18n from "../../i18n";
import { HakoniwaWebSearchSetting } from "./HakoniwaSettings";

/** GET /api/settings/user の応答 */
let userSettings: Record<string, unknown>;

const fetchMock = vi.fn(
  async (input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input) === "/api/settings/user" && !init?.method) {
      return {
        ok: true,
        status: 200,
        statusText: "",
        json: async () => userSettings,
      } as unknown as Response;
    }
    return {
      ok: false,
      status: 500,
      statusText: "",
      json: async () => null,
    } as unknown as Response;
  },
);

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  localStorage.clear();
  sessionStorage.clear();
  userSettings = {
    nsfw_mode: false,
    difficulty: "normal",
    web_search_configured: true,
  };
  fetchMock.mockClear();
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(console, "warn").mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function renderSetting() {
  // 注記の「設定を開く」が画面を移るので、ルーターの中で描く
  render(
    <MemoryRouter>
      <SettingsProvider>
        <HakoniwaWebSearchSetting />
      </SettingsProvider>
    </MemoryRouter>,
  );
  await waitFor(() =>
    expect(
      fetchMock.mock.calls.filter(([url]) => url === "/api/settings/user")
        .length,
    ).toBeGreaterThanOrEqual(2),
  );
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

describe("HakoniwaWebSearchSetting", () => {
  it("NovelAI の文章の制限がかかる構成では、チャットでは検索しないことと設定への入口を出す", async () => {
    userSettings = { ...userSettings, novelai_aux_text_limited: true };
    await renderSetting();

    const note = screen.getByTestId("hakoniwa-web-search-limited");
    expect(note.textContent).toContain("チャットではWeb検索を行いません");
    expect(note.textContent).toContain("補助の文章生成");
    expect(
      screen.getByRole("button", { name: "設定の「NovelAI の利用」を開く" }),
    ).toBeTruthy();
    // 効き方が変わるだけなので、スイッチは操作できるままにする
    expect((screen.getByRole("checkbox") as HTMLInputElement).disabled).toBe(
      false,
    );
  });

  it("制限がかからない構成では注記を出さない", async () => {
    userSettings = { ...userSettings, novelai_aux_text_limited: false };
    await renderSetting();

    expect(screen.queryByTestId("hakoniwa-web-search-limited")).toBeNull();
    expect(
      screen.queryByRole("button", { name: "設定の「NovelAI の利用」を開く" }),
    ).toBeNull();
  });

  it("検索の鍵が無いときは、鍵が無いことだけを伝える", async () => {
    userSettings = {
      ...userSettings,
      web_search_configured: false,
      novelai_aux_text_limited: true,
    };
    await renderSetting();

    expect(screen.getByText(/TAVILY_API_KEY/)).toBeTruthy();
    expect(screen.queryByTestId("hakoniwa-web-search-limited")).toBeNull();
  });
});
