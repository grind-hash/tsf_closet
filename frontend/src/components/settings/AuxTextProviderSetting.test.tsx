import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import AuxTextProviderSetting from "./AuxTextProviderSetting";

const api = vi.hoisted(() => ({
  fetchUserSettings: vi.fn(),
  updateUserSettings: vi.fn(),
  setShowCost: vi.fn(),
  refreshNovelaiTextPolicy: vi.fn(),
}));

vi.mock("../../apis/settings", () => ({
  fetchUserSettings: api.fetchUserSettings,
  updateUserSettings: api.updateUserSettings,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({
    setShowCost: api.setShowCost,
    refreshNovelaiTextPolicy: api.refreshNovelaiTextPolicy,
  }),
}));

vi.mock("./SettingsView", async () => {
  const { createContext } = await import("react");
  return { SettingsViewContext: createContext({ mode: "v2" }) };
});

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  api.fetchUserSettings.mockReset();
  api.updateUserSettings.mockReset();
  api.setShowCost.mockReset();
  api.refreshNovelaiTextPolicy.mockReset();
});

afterEach(cleanup);

describe("AuxTextProviderSetting", () => {
  it("設定のある送り先だけを出し、選ぶと保存して料金の表示を出す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: ["openrouter"],
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockResolvedValue(undefined);
    render(<AuxTextProviderSetting />);

    const openrouter = await screen.findByRole("radio", {
      name: "OpenRouter",
    });
    expect(screen.queryByRole("radio", { name: "自分のサーバー" })).toBeNull();
    expect(
      (
        screen.getByRole("radio", {
          name: "NovelAI のまま",
        }) as HTMLInputElement
      ).checked,
    ).toBe(true);

    fireEvent.click(openrouter);
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "openrouter",
      }),
    );
    expect(api.setShowCost).toHaveBeenCalledWith(true);
    // 止めるモードが変わるので、方針を読み直す
    expect(api.refreshNovelaiTextPolicy).toHaveBeenCalled();
  });

  it("選べる送り先が無いときと、効かない構成のときは理由を出す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: false,
    });
    render(<AuxTextProviderSetting />);

    expect(await screen.findByText(/選べる送り先がありません/)).toBeTruthy();
    expect(screen.getByText(/この設定は効きません/)).toBeTruthy();
  });

  it("保存に失敗したら選択を元に戻す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "openrouter",
      aux_text_provider_options: ["openrouter", "selfhost"],
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockRejectedValue(new Error("boom"));
    vi.spyOn(console, "error").mockImplementation(() => {});
    render(<AuxTextProviderSetting />);

    fireEvent.click(
      await screen.findByRole("radio", { name: "自分のサーバー" }),
    );
    await waitFor(() =>
      expect(
        (screen.getByRole("radio", { name: "OpenRouter" }) as HTMLInputElement)
          .checked,
      ).toBe(true),
    );
    expect(api.setShowCost).not.toHaveBeenCalled();
    expect(api.refreshNovelaiTextPolicy).not.toHaveBeenCalled();
  });
});
