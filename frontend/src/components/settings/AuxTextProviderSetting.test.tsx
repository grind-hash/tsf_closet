import {
  act,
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

// 準備の部品は LmStudioSetup.test.tsx で確かめる。ここでは受け渡しだけを見る
const setup = vi.hoisted(() => ({
  props: null as { selected: boolean; onChanged: () => void } | null,
}));
vi.mock("./LmStudioSetup", () => ({
  default: (props: { selected: boolean; onChanged: () => void }) => {
    setup.props = props;
    return <div data-testid="lmstudio-setup" />;
  },
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  api.fetchUserSettings.mockReset();
  api.updateUserSettings.mockReset();
  api.setShowCost.mockReset();
  api.refreshNovelaiTextPolicy.mockReset();
  setup.props = null;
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
    expect(
      screen.queryByRole("radio", { name: "自分のサーバー（LiteLLM）" }),
    ).toBeNull();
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

  it("LM Studio は設定が無くても選べ、準備が済むまでは NovelAI で行うと伝える", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockResolvedValue({});
    render(<AuxTextProviderSetting />);

    const lmstudio = await screen.findByRole("radio", { name: "LM Studio" });
    // 設定の無い送り先は出さない
    expect(screen.queryByRole("radio", { name: "OpenRouter" })).toBeNull();
    expect(screen.getByTestId("lmstudio-setup")).toBeTruthy();
    expect(setup.props?.selected).toBe(false);
    expect(screen.queryByText(/準備が済んでいない/)).toBeNull();

    fireEvent.click(lmstudio);
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "lmstudio",
      }),
    );
    expect(screen.getByText(/準備が済んでいない/)).toBeTruthy();
    expect(setup.props?.selected).toBe(true);
    // 無料なので料金の表示は出さない
    expect(api.setShowCost).not.toHaveBeenCalled();
    expect(api.refreshNovelaiTextPolicy).toHaveBeenCalled();
  });

  it("準備が済んだ知らせで設定を読み直し、注記を消す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "lmstudio",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    render(<AuxTextProviderSetting />);
    expect(await screen.findByText(/準備が済んでいない/)).toBeTruthy();

    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "lmstudio",
      aux_text_provider_options: ["lmstudio"],
      novelai_text_in_use: true,
    });
    act(() => setup.props?.onChanged());

    await waitFor(() =>
      expect(screen.queryByText(/準備が済んでいない/)).toBeNull(),
    );
    expect(api.fetchUserSettings).toHaveBeenCalledTimes(2);
  });

  it("設定の消えた送り先を選んでいるときと、効かない構成のときは理由を出す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "openrouter",
      aux_text_provider_options: [],
      novelai_text_in_use: false,
    });
    render(<AuxTextProviderSetting />);

    expect(await screen.findByText(/送り先の設定が見つからない/)).toBeTruthy();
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
      await screen.findByRole("radio", { name: "自分のサーバー（LiteLLM）" }),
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
