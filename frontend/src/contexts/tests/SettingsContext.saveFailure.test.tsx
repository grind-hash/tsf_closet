import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import { SettingsProvider, useSettings } from "../SettingsContext";

/** PUT /api/settings/user の応答を、テストの中で1件ずつ決める */
type PendingSave = { body: string; respond: (ok: boolean) => void };
let pendingSaves: PendingSave[] = [];

const fetchMock = vi.fn((_input: RequestInfo | URL, init?: RequestInit) => {
  if (init?.method === "PUT") {
    return new Promise<Response>((resolve) => {
      pendingSaves.push({
        body: String(init.body),
        respond: (ok) =>
          resolve({
            ok,
            status: ok ? 200 : 500,
            json: async () => ({}),
            text: async () => "",
            headers: new Headers(),
          } as Response),
      });
    });
  }
  // 起動時の読み込みは失敗させ、既定値のまま始める
  return Promise.resolve({ ok: false, status: 500 } as Response);
});

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  pendingSaves = [];
  fetchMock.mockClear();
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await i18n.changeLanguage("ja");
});

function Probe() {
  const { state, setNsfwMode, toggleNsfw, setDifficulty, setLanguage } =
    useSettings();
  return (
    <>
      <div data-testid="nsfw">{state.nsfwMode ? "on" : "off"}</div>
      <div data-testid="difficulty">{state.difficulty}</div>
      <div data-testid="language">{state.language}</div>
      <button type="button" onClick={() => setNsfwMode(true)}>
        nsfw-on
      </button>
      <button type="button" onClick={() => toggleNsfw()}>
        nsfw-toggle
      </button>
      <button type="button" onClick={() => setDifficulty("hard")}>
        hard
      </button>
      <button type="button" onClick={() => setDifficulty("easy")}>
        easy
      </button>
      <button type="button" onClick={() => setLanguage("en")}>
        english
      </button>
    </>
  );
}

function renderProbe() {
  render(
    <SettingsProvider>
      <Probe />
    </SettingsProvider>,
  );
}

async function respond(index: number, ok: boolean) {
  await waitFor(() => expect(pendingSaves.length).toBeGreaterThan(index));
  await act(async () => {
    pendingSaves[index].respond(ok);
  });
}

describe("SettingsContext: 保存に失敗したら画面の値を戻す", () => {
  it("NSFW モードは、保存に失敗すると保存前の値に戻る", async () => {
    renderProbe();
    fireEvent.click(screen.getByRole("button", { name: "nsfw-on" }));
    expect(screen.getByTestId("nsfw").textContent).toBe("on");

    await respond(0, false);

    expect(pendingSaves[0].body).toContain('"nsfw_mode":true');
    await waitFor(() =>
      expect(screen.getByTestId("nsfw").textContent).toBe("off"),
    );
    expect(console.error).toHaveBeenCalledWith(
      "Failed to save nsfw_mode to backend:",
      expect.anything(),
    );
  });

  it("保存に成功したら、新しい値のまま残る", async () => {
    renderProbe();
    fireEvent.click(screen.getByRole("button", { name: "nsfw-toggle" }));

    await respond(0, true);

    expect(screen.getByTestId("nsfw").textContent).toBe("on");
    expect(console.error).not.toHaveBeenCalled();
  });

  it("保存を待つあいだに別の値へ変えていたら、その変更は戻さない", async () => {
    renderProbe();
    fireEvent.click(screen.getByRole("button", { name: "hard" }));
    fireEvent.click(screen.getByRole("button", { name: "easy" }));
    expect(screen.getByTestId("difficulty").textContent).toBe("easy");

    await respond(0, false);
    expect(screen.getByTestId("difficulty").textContent).toBe("easy");

    await respond(1, true);
    expect(screen.getByTestId("difficulty").textContent).toBe("easy");
  });

  it("続けて変えた保存がどれも失敗したら、続けて変える前の値まで戻す", async () => {
    renderProbe();
    fireEvent.click(screen.getByRole("button", { name: "hard" }));
    fireEvent.click(screen.getByRole("button", { name: "easy" }));

    await respond(0, false);
    await respond(1, false);

    await waitFor(() =>
      expect(screen.getByTestId("difficulty").textContent).toBe("normal"),
    );
  });

  it("言語は、保存に失敗すると表示の言語も保存前に戻る", async () => {
    await i18n.changeLanguage("ja");
    renderProbe();
    const before = screen.getByTestId("language").textContent;
    fireEvent.click(screen.getByRole("button", { name: "english" }));
    expect(screen.getByTestId("language").textContent).toBe("en");

    await respond(0, false);

    await waitFor(() =>
      expect(screen.getByTestId("language").textContent).toBe(before),
    );
    expect(i18n.language).toBe(before);
  });
});
