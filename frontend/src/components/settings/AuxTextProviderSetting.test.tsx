import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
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

/** 準備の欄(畳める)を、題から探す */
function section(title: string): HTMLDetailsElement {
  const found = screen.getByText(title).closest("details");
  if (!found) throw new Error(`section not found: ${title}`);
  return found;
}

describe("AuxTextProviderSetting", () => {
  it("準備の前でもどの送り先も選べ、選ぶと保存して料金の表示を出す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockResolvedValue(undefined);
    render(<AuxTextProviderSetting />);

    const openrouter = await screen.findByRole("radio", {
      name: "OpenRouter",
    });
    // 設定ファイルに書く前でも、選択肢には出す(存在に気づけるように)
    expect(
      screen.getByRole("radio", { name: "自分のサーバー（LiteLLM）" }),
    ).toBeTruthy();
    expect(screen.queryByText(/準備が済んでいない/)).toBeNull();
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
    // 準備が済むまでは NovelAI で行うと伝え、準備の欄へ案内する
    expect(
      screen.getByText(/OpenRouter の準備が済んでいないため/),
    ).toBeTruthy();
  });

  it("選んでいる送り先の準備の欄だけを開き、ほかは状態つきで畳む", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "openrouter",
      aux_text_provider_options: ["openrouter"],
      aux_text_provider_details: {
        openrouter: { models: ["x-ai/grok-4.3"] },
        selfhost: { base_url: "http://127.0.0.1:4000", models: ["a", "b"] },
      },
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockResolvedValue({});
    render(<AuxTextProviderSetting />);

    await screen.findByRole("radio", { name: "OpenRouter" });
    const openrouter = section("OpenRouter の準備");
    const selfhost = section("自分のサーバー（LiteLLM）の準備");
    expect(openrouter.open).toBe(true);
    expect(selfhost.open).toBe(false);
    // 畳んだ行にも、開いた中の帯にも状態を出す
    expect(within(openrouter).getAllByText("設定済み")).toHaveLength(2);
    expect(within(openrouter).getByText("モデル: x-ai/grok-4.3")).toBeTruthy();
    expect(within(selfhost).getAllByText("未設定")).toHaveLength(2);
    expect(setup.props?.selected).toBe(false);

    fireEvent.click(
      screen.getByRole("radio", { name: "自分のサーバー（LiteLLM）" }),
    );

    await waitFor(() => expect(selfhost.open).toBe(true));
    expect(openrouter.open).toBe(false);
    // 選んでいない送り先は、選ぶと使われると伝える
    expect(
      within(openrouter).getByText(
        /モデル: x-ai\/grok-4\.3 上の送り先で「OpenRouter」を選ぶと/,
      ),
    ).toBeTruthy();
  });

  it("設定ファイルで準備する送り先は、書き足す内容と起動し直しを案内する", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    render(<AuxTextProviderSetting />);

    await screen.findByRole("radio", { name: "OpenRouter" });
    const openrouter = section("OpenRouter の準備");
    expect(openrouter.querySelector("code")?.textContent).toBe(
      [
        "OPENROUTER_API_KEY=",
        "OPENROUTER_LLM_MODEL=x-ai/grok-4.3",
        "OPENROUTER_LLM_TIMEOUT=60",
      ].join("\n"),
    );
    expect(openrouter.textContent).toContain("配布版は config.env");
    expect(openrouter.textContent).toContain("TSF Closet を起動し直し");
    expect(
      within(openrouter)
        .getByRole("link", { name: "OpenRouter の API キーのページを開く" })
        .getAttribute("href"),
    ).toBe("https://openrouter.ai/keys");

    // 自分のサーバーは、汎用の文章生成のモデルも要る
    const lines =
      section("自分のサーバー（LiteLLM）の準備").querySelector("code")
        ?.textContent ?? "";
    for (const name of [
      "LITELLM_BASE_URL=",
      "LITELLM_API_KEY=",
      "LITELLM_LLM_MODEL=",
      "LITELLM_FEELING_MODEL=",
      "LITELLM_REQUEST_TIMEOUT=",
    ]) {
      expect(lines).toContain(name);
    }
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

  it("準備の済んでいない送り先を選んでいるときと、効かない構成のときは理由を出す", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "openrouter",
      aux_text_provider_options: [],
      novelai_text_in_use: false,
    });
    render(<AuxTextProviderSetting />);

    expect(
      await screen.findByText(/OpenRouter の準備が済んでいないため/),
    ).toBeTruthy();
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
