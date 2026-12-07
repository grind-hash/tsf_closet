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
import type { SetupChoice } from "./SetupSection";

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

// 準備の部品は LmStudioSetup.test.tsx で確かめる。ここでは一覧の行と受け渡しだけを見る
interface LmStudioSetupProps {
  choice: SetupChoice;
  onChanged: () => void;
}
const setup = vi.hoisted(() => ({
  props: null as LmStudioSetupProps | null,
}));
vi.mock("./LmStudioSetup", async () => {
  const { default: SetupSection } = await import("./SetupSection");
  return {
    default: (props: LmStudioSetupProps) => {
      setup.props = props;
      return (
        <SetupSection
          choice={props.choice}
          setupTitle="LM Studio の準備"
          status="確認中"
        >
          <div data-testid="lmstudio-setup" />
        </SetupSection>
      );
    },
  };
});

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  api.fetchUserSettings.mockReset();
  api.updateUserSettings.mockReset();
  api.setShowCost.mockReset();
  api.refreshNovelaiTextPolicy.mockReset();
  setup.props = null;
});

afterEach(cleanup);

/** 送り先の行を、準備の欄の見出しから探す */
function section(title: string): HTMLElement {
  const found = screen
    .getByRole("button", { name: new RegExp(`^${escapeRegExp(title)}`) })
    .closest<HTMLElement>(".setup-section");
  if (!found) throw new Error(`section not found: ${title}`);
  return found;
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** 行の右端の、準備の欄の開閉 */
function toggle(row: HTMLElement): HTMLElement {
  const found = row.querySelector<HTMLElement>(".setup-section__toggle");
  if (!found) throw new Error("toggle not found");
  return found;
}

function isOpen(row: HTMLElement): boolean {
  return toggle(row).getAttribute("aria-expanded") === "true";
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
    // 送り先は 1 つの一覧から選ぶ
    expect(
      within(
        screen.getByRole("radiogroup", { name: "補助の文章生成" }),
      ).getAllByRole("radio"),
    ).toHaveLength(5);
    // 行には短い説明を付ける(読み上げの名前は送り先の名前だけ)
    expect(openrouter.getAttribute("aria-describedby")).toBe(
      screen.getByText(/使った分だけ API 料金がかかります。$/).id,
    );
    // 準備の要らない送り先には、準備の欄を出さない
    expect(
      screen
        .getByRole("radio", { name: "NovelAI のまま" })
        .closest(".setup-section")
        ?.querySelector(".setup-section__toggle"),
    ).toBeNull();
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
    expect(isOpen(openrouter)).toBe(true);
    expect(isOpen(selfhost)).toBe(false);
    // 選んでいる行は見分けられるようにする
    expect(openrouter.classList.contains("is-selected")).toBe(true);
    expect(selfhost.classList.contains("is-selected")).toBe(false);
    // 畳んだ行にも、開いた中の帯にも状態を出す
    expect(within(openrouter).getAllByText("設定済み")).toHaveLength(2);
    expect(within(openrouter).getByText("モデル: x-ai/grok-4.3")).toBeTruthy();
    expect(within(selfhost).getAllByText("未設定")).toHaveLength(2);
    // 畳んだ行の開閉は、読み上げでも状態が分かる
    expect(toggle(selfhost).getAttribute("aria-label")).toBe(
      "自分のサーバー（LiteLLM）の準備: 未設定",
    );
    expect(setup.props?.choice.selected).toBe(false);

    fireEvent.click(
      screen.getByRole("radio", { name: "自分のサーバー（LiteLLM）" }),
    );

    await waitFor(() => expect(isOpen(selfhost)).toBe(true));
    expect(isOpen(openrouter)).toBe(false);
    // 選んでいない送り先は、選ぶと使われると伝える
    expect(
      within(openrouter).getByText(
        /モデル: x-ai\/grok-4\.3 この送り先を選ぶと、補助の生成に使われます。/,
      ),
    ).toBeTruthy();
  });

  it("畳んだ行の準備の欄は、送り先を変えずに開け閉めできる", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    render(<AuxTextProviderSetting />);

    await screen.findByRole("radio", { name: "OpenRouter" });
    const openrouter = section("OpenRouter の準備");
    const body = openrouter.querySelector<HTMLElement>(".setup-section__body");
    expect(body?.hidden).toBe(true);

    fireEvent.click(toggle(openrouter));
    expect(isOpen(openrouter)).toBe(true);
    expect(body?.hidden).toBe(false);
    // 開いた欄には見出しが付く
    expect(
      within(openrouter).getByRole("group", { name: "OpenRouter の準備" }),
    ).toBeTruthy();

    fireEvent.click(toggle(openrouter));
    expect(isOpen(openrouter)).toBe(false);
    expect(body?.hidden).toBe(true);
    // 開け閉めでは送り先を保存しない
    expect(api.updateUserSettings).not.toHaveBeenCalled();
    expect(
      (
        screen.getByRole("radio", {
          name: "NovelAI のまま",
        }) as HTMLInputElement
      ).checked,
    ).toBe(true);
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
        "OPENROUTER_LLM_TIMEOUT=120",
      ].join("\n"),
    );
    expect(openrouter.textContent).toContain("配布版は config.env");
    expect(openrouter.textContent).toContain("TSF Closet を起動し直し");
    // 行の説明から外した注意は、準備の欄の中で伝える
    expect(openrouter.textContent).toContain(
      "モデルによっては、成人向けの内容を断ることがあります。",
    );
    fireEvent.click(toggle(openrouter));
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

  it("NanoGPT は API キーの作り方と Subscription only を案内し、選んでも料金の表示は出さない", async () => {
    api.fetchUserSettings.mockResolvedValue({
      aux_text_provider: "default",
      aux_text_provider_options: ["nanogpt"],
      aux_text_provider_details: { nanogpt: { models: ["GLM-5.4"] } },
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockResolvedValue({});
    render(<AuxTextProviderSetting />);

    const nanogpt = await screen.findByRole("radio", { name: "NanoGPT" });
    const row = section("NanoGPT の準備");
    expect(row.querySelector("code")?.textContent).toBe("NANOGPT_API_KEY=");
    // 枠を超えた請求を避けられるキーの種類をすすめる
    expect(row.textContent).toContain("Subscription only");
    expect(within(row).getAllByText("設定済み")).toHaveLength(2);
    expect(row.textContent).toContain("モデル: GLM-5.4");
    fireEvent.click(toggle(row));
    expect(
      within(row)
        .getByRole("link", { name: "NanoGPT の API キーのページを開く" })
        .getAttribute("href"),
    ).toBe("https://nano-gpt.com/api");

    fireEvent.click(nanogpt);
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "nanogpt",
      }),
    );
    // サブスクリプションの枠で生成するので、従量課金の料金の表示は出さない
    expect(api.setShowCost).not.toHaveBeenCalled();
    // 利用状況の表示は、この読み直しで切り替わる
    expect(api.refreshNovelaiTextPolicy).toHaveBeenCalled();
    expect(screen.queryByText(/準備が済んでいない/)).toBeNull();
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
    expect(setup.props?.choice.selected).toBe(false);
    expect(screen.queryByText(/準備が済んでいない/)).toBeNull();

    fireEvent.click(lmstudio);
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "lmstudio",
      }),
    );
    expect(screen.getByText(/準備が済んでいない/)).toBeTruthy();
    expect(setup.props?.choice.selected).toBe(true);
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
