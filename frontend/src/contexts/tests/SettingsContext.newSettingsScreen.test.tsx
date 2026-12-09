import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SettingsProvider, useSettings } from "../SettingsContext";

const fetchMock = vi.fn(
  async (_input: RequestInfo | URL, _init?: RequestInit) =>
    ({ ok: false }) as Response,
);

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  fetchMock.mockClear();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function ScreenProbe() {
  const { state, setNewSettingsScreenEnabled, resetSettings } = useSettings();
  return (
    <>
      <div data-testid="screen">
        {state.newSettingsScreenEnabled ? "v2" : "classic"}
      </div>
      <button type="button" onClick={() => setNewSettingsScreenEnabled(false)}>
        use-classic
      </button>
      <button type="button" onClick={() => resetSettings()}>
        reset
      </button>
    </>
  );
}

function renderProbe() {
  render(
    <SettingsProvider>
      <ScreenProbe />
    </SettingsProvider>,
  );
}

function readSaved(): Record<string, unknown> {
  return JSON.parse(localStorage.getItem("app_settings") ?? "{}");
}

describe("SettingsContext 新しい設定画面の既定", () => {
  it("保存が無いときは新しい設定画面にする", () => {
    renderProbe();
    expect(screen.getByTestId("screen").textContent).toBe("v2");
  });

  it("保存済みの OFF は書き換えない", async () => {
    localStorage.setItem(
      "app_settings",
      JSON.stringify({ newSettingsScreenEnabled: false }),
    );
    renderProbe();
    expect(screen.getByTestId("screen").textContent).toBe("classic");
    // 読み込んだあとの保存でも OFF のまま残る
    await waitFor(() => {
      expect(readSaved().newSettingsScreenEnabled).toBe(false);
    });
  });

  it("項目が無い古い保存は新しい設定画面にする", () => {
    localStorage.setItem("app_settings", JSON.stringify({ language: "ja" }));
    renderProbe();
    expect(screen.getByTestId("screen").textContent).toBe("v2");
  });

  it("設定を初期化すると新しい設定画面に戻る", async () => {
    renderProbe();
    fireEvent.click(screen.getByRole("button", { name: "use-classic" }));
    expect(screen.getByTestId("screen").textContent).toBe("classic");
    await waitFor(() => {
      expect(readSaved().newSettingsScreenEnabled).toBe(false);
    });

    fireEvent.click(screen.getByRole("button", { name: "reset" }));
    expect(screen.getByTestId("screen").textContent).toBe("v2");
  });
});
