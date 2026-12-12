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
import type { UserSettingsResponse } from "../../apis/settings";
import { SettingsProvider, useSettings } from "../../contexts/SettingsContext";
import i18n from "../../i18n";
import AuxTextProviderSetting from "./AuxTextProviderSetting";
import { SettingsViewContext, type SettingsViewState } from "./SettingsView";
import type { SetupChoice } from "./SetupSection";

const api = vi.hoisted(() => ({
  fetchUserSettings: vi.fn(),
  updateUserSettings: vi.fn(),
}));

// 選んでいる送り先は SettingsProvider が持つので、本物の Provider で包み、
// バックエンドのユーザー設定だけを代役にする(ほかの通信は失敗させる)
vi.mock("../../apis/settings", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../apis/settings")>()),
  fetchUserSettings: api.fetchUserSettings,
  updateUserSettings: api.updateUserSettings,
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

/** 代役のサーバーが返すユーザー設定。保存すると書き換わる */
let server: UserSettingsResponse;

/** ユーザー設定の代役を用意する。保存した値は、次の読み込みから返る */
function serve(settings: Partial<UserSettingsResponse>) {
  server = {
    nsfw_mode: false,
    difficulty: "normal",
    ...settings,
  } as UserSettingsResponse;
  api.fetchUserSettings.mockImplementation(async () => ({ ...server }));
  api.updateUserSettings.mockImplementation(
    async (update: Partial<UserSettingsResponse>) => {
      server = { ...server, ...update };
      return { ...server };
    },
  );
}

function CostProbe() {
  const { state } = useSettings();
  return <div data-testid="show-cost">{state.showCost ? "on" : "off"}</div>;
}

const CLASSIC_VIEW: SettingsViewState = {
  mode: "classic",
  activeCategory: "novelai",
  matchedIds: null,
  unavailableIds: new Set(),
};

function renderSetting(view: SettingsViewState = CLASSIC_VIEW) {
  return render(
    <SettingsProvider>
      <SettingsViewContext.Provider value={view}>
        <AuxTextProviderSetting />
      </SettingsViewContext.Provider>
      <CostProbe />
    </SettingsProvider>,
  );
}

function isChecked(name: string): boolean {
  return (screen.getByRole("radio", { name }) as HTMLInputElement).checked;
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  window.localStorage.clear();
  window.sessionStorage.clear();
  api.fetchUserSettings.mockReset();
  api.updateUserSettings.mockReset();
  setup.props = null;
  // ユーザー設定のほか(/health・自分自身モード・メモリなど)は読めないものとして扱う
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: false, status: 500 }) as Response),
  );
  vi.spyOn(console, "warn").mockImplementation(() => {});
  // 同意の確認は「NanoGPT を選ぶ前に同意を確かめる」のテストで見る
  window.localStorage.setItem("nanogpt_api_key_consent", "all");
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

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
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();

    const openrouter = await screen.findByRole("radio", {
      name: "OpenRouter",
    });
    expect(screen.getByTestId("show-cost").textContent).toBe("off");
    const loads = api.fetchUserSettings.mock.calls.length;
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
    expect(isChecked("NovelAI のまま")).toBe(true);

    fireEvent.click(openrouter);
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "openrouter",
      }),
    );
    // OpenRouter は従量課金なので、料金の表示を出す
    await waitFor(() =>
      expect(screen.getByTestId("show-cost").textContent).toBe("on"),
    );
    // 止めるモードが変わるので、方針を読み直す
    await waitFor(() =>
      expect(api.fetchUserSettings.mock.calls.length).toBeGreaterThan(loads),
    );
    // 準備が済むまでは NovelAI で行うと伝え、準備の欄へ案内する
    expect(
      screen.getByText(/OpenRouter の準備が済んでいないため/),
    ).toBeTruthy();
    expect(isChecked("OpenRouter")).toBe(true);
  });

  it("選んでいる送り先の準備の欄だけを開き、ほかは状態つきで畳む", async () => {
    serve({
      aux_text_provider: "openrouter",
      aux_text_provider_options: ["openrouter"],
      aux_text_provider_details: {
        openrouter: { models: ["x-ai/grok-4.3"] },
        selfhost: { base_url: "http://127.0.0.1:4000", models: ["a", "b"] },
      },
      novelai_text_in_use: true,
    });
    renderSetting();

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
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();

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
    expect(isChecked("NovelAI のまま")).toBe(true);
  });

  it("設定ファイルで準備する送り先は、書き足す内容と起動し直しを案内する", async () => {
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();

    await screen.findByRole("radio", { name: "OpenRouter" });
    const openrouter = section("OpenRouter の準備");
    expect(openrouter.querySelector("code")?.textContent).toBe(
      [
        "OPENROUTER_API_KEY=",
        "OPENROUTER_LLM_MODEL=x-ai/grok-4.3",
        "OPENROUTER_LLM_TIMEOUT=120",
      ].join("\n"),
    );
    expect(openrouter.textContent).toContain("設定ファイル（config.env）");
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
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: ["nanogpt"],
      aux_text_provider_details: { nanogpt: { models: ["GLM-5.4"] } },
      novelai_text_in_use: true,
    });
    renderSetting();

    const nanogpt = await screen.findByRole("radio", { name: "NanoGPT" });
    const loads = api.fetchUserSettings.mock.calls.length;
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
    // 同意済みのブラウザでは、確かめ直さずに保存する
    expect(screen.queryByTestId("api-key-consent-nanogpt")).toBeNull();
    // 利用状況の表示は、この読み直しで切り替わる
    await waitFor(() =>
      expect(api.fetchUserSettings.mock.calls.length).toBeGreaterThan(loads),
    );
    // サブスクリプションの枠で生成するので、従量課金の料金の表示は出さない
    expect(screen.getByTestId("show-cost").textContent).toBe("off");
    expect(screen.queryByText(/準備が済んでいない/)).toBeNull();
    expect(isChecked("NanoGPT")).toBe(true);
  });

  it("NanoGPT を選ぶ前に API キー利用の同意を確かめ、断ったら保存しない", async () => {
    window.localStorage.removeItem("nanogpt_api_key_consent");
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: ["nanogpt"],
      novelai_text_in_use: true,
    });
    renderSetting();

    fireEvent.click(await screen.findByRole("radio", { name: "NanoGPT" }));
    const dialog = screen.getByTestId("api-key-consent-nanogpt");
    // 補助の生成にだけ使うことと、要約・判定のために本文を送ることがあることを伝える
    expect(dialog.textContent).toContain("本文以外の補助の文章生成");
    expect(dialog.textContent).toContain(
      "会話や心境などの文章をNanoGPTへ送ることがあります",
    );
    expect(dialog.textContent).not.toContain("立ち絵を生成します");
    expect(api.updateUserSettings).not.toHaveBeenCalled();

    fireEvent.click(within(dialog).getByRole("button", { name: "キャンセル" }));
    await waitFor(() =>
      expect(screen.queryByTestId("api-key-consent-nanogpt")).toBeNull(),
    );
    // 断ったら送り先は元のまま(アプリは止めない)
    expect(api.updateUserSettings).not.toHaveBeenCalled();
    expect(isChecked("NovelAI のまま")).toBe(true);
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBeNull();

    // 同意すると、同意を覚えてから保存する
    fireEvent.click(screen.getByRole("radio", { name: "NanoGPT" }));
    fireEvent.click(
      within(screen.getByTestId("api-key-consent-nanogpt")).getByRole(
        "button",
        { name: "同意して続行" },
      ),
    );
    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        aux_text_provider: "nanogpt",
      }),
    );
    // 補助の生成にだけ使う範囲で覚える
    expect(window.localStorage.getItem("nanogpt_api_key_consent")).toBe(
      "auxOnly",
    );
    await waitFor(() => expect(isChecked("NanoGPT")).toBe(true));
    expect(screen.queryByTestId("api-key-consent-nanogpt")).toBeNull();
  });

  it("LM Studio は設定が無くても選べ、準備が済むまでは NovelAI で行うと伝える", async () => {
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();

    const lmstudio = await screen.findByRole("radio", { name: "LM Studio" });
    const loads = api.fetchUserSettings.mock.calls.length;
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
    await waitFor(() =>
      expect(api.fetchUserSettings.mock.calls.length).toBeGreaterThan(loads),
    );
    // 無料なので料金の表示は出さない
    expect(screen.getByTestId("show-cost").textContent).toBe("off");
  });

  it("準備が済んだ知らせで設定を読み直し、注記を消す", async () => {
    serve({
      aux_text_provider: "lmstudio",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();
    expect(await screen.findByText(/準備が済んでいない/)).toBeTruthy();
    const loads = api.fetchUserSettings.mock.calls.length;

    server = { ...server, aux_text_provider_options: ["lmstudio"] };
    act(() => setup.props?.onChanged());

    await waitFor(() =>
      expect(screen.queryByText(/準備が済んでいない/)).toBeNull(),
    );
    expect(api.fetchUserSettings.mock.calls.length).toBeGreaterThan(loads);
  });

  it("準備の済んでいない送り先を選んでいるときは理由を出す", async () => {
    serve({
      aux_text_provider: "openrouter",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    renderSetting();

    expect(
      await screen.findByText(/OpenRouter の準備が済んでいないため/),
    ).toBeTruthy();
  });

  it("NovelAI で文章を生成していない構成では、選択肢を出さず、使わない理由を出す", async () => {
    serve({
      aux_text_provider: "openrouter",
      aux_text_provider_options: [],
      novelai_text_in_use: false,
    });
    renderSetting();

    const item = await screen.findByTestId("aux-text-provider-unused");
    expect(item.textContent).toContain("いまの構成では使いません");
    expect(item.textContent).toContain(
      "いまは NovelAI で文章を生成していないので、ここで選ぶものはありません。",
    );
    expect(screen.queryAllByRole("radio")).toHaveLength(0);
    // 回らない送り先の準備の注記も出さない
    expect(screen.queryByText(/準備が済んでいないため/)).toBeNull();
  });

  it("文章を NanoGPT で作る構成では、選択肢を出さず、補助も NanoGPT で行うと伝える", async () => {
    serve({
      // 以前に選んだ送り先が残っていても、この構成では使わない
      aux_text_provider: "nanogpt",
      aux_text_provider_options: ["nanogpt"],
      novelai_text_in_use: false,
      nanogpt_text_in_use: true,
      nanogpt_in_use: true,
    });
    renderSetting();

    const item = await screen.findByTestId("aux-text-provider-unused");
    expect(item.textContent).toContain("補助の文章生成");
    expect(item.textContent).toContain("いまの構成では使いません");
    // どの使い方のための設定かと、いまは補助も NanoGPT で行うことを、変数の値つきで伝える
    expect(item.textContent).toContain(
      "文章を NovelAI で作る使い方（FEELING_PROVIDER=novelai）のときに",
    );
    expect(item.textContent).toContain(
      "いまは文章をすべて NanoGPT で作っている（FEELING_PROVIDER=nanogpt）ので、補助の生成も NanoGPT で行います。",
    );
    // 選んでも回らないので、送り先の一覧と細かい動きの説明は出さない
    expect(screen.queryAllByRole("radio")).toHaveLength(0);
    expect(screen.queryByText("NovelAI のままにしたときの動き")).toBeNull();
  });

  it("細かい動きの説明は折りたたみに入れ、検索しているあいだは開く", async () => {
    serve({
      aux_text_provider: "default",
      aux_text_provider_options: [],
      novelai_text_in_use: true,
    });
    const { unmount } = renderSetting();

    await screen.findByRole("radio", { name: "OpenRouter" });
    const summary = screen.getByText("NovelAI のままにしたときの動き");
    const details = summary.closest("details");
    expect(details?.open).toBe(false);
    expect(details?.textContent).toContain("好みメモリの生成を止めています");
    expect(details?.textContent).toContain(
      "1回の操作で文章生成が1回になる流れ",
    );
    // 項目の説明そのものは短く保つ
    const desc = screen.getByText(
      /選んだ送り先で行います。本文は NovelAI のままです。$/,
    );
    expect(desc.textContent?.length).toBeLessThan(120);
    unmount();

    renderSetting({
      mode: "v2",
      activeCategory: "novelai",
      matchedIds: new Set(["auxTextProvider"]),
      unavailableIds: new Set(),
    });
    await screen.findByRole("radio", { name: "OpenRouter" });
    expect(
      screen.getByText("NovelAI のままにしたときの動き").closest("details")
        ?.open,
    ).toBe(true);
  });

  it("保存に失敗したら選択を元に戻す", async () => {
    serve({
      aux_text_provider: "selfhost",
      aux_text_provider_options: ["openrouter", "selfhost"],
      novelai_text_in_use: true,
    });
    api.updateUserSettings.mockRejectedValue(new Error("boom"));
    vi.spyOn(console, "error").mockImplementation(() => {});
    renderSetting();

    fireEvent.click(await screen.findByRole("radio", { name: "OpenRouter" }));
    await waitFor(() => expect(api.updateUserSettings).toHaveBeenCalled());
    const loads = api.fetchUserSettings.mock.calls.length;
    await waitFor(() =>
      expect(isChecked("自分のサーバー（LiteLLM）")).toBe(true),
    );
    // 保存できなかったので、料金の表示は出さず、方針も読み直さない
    expect(screen.getByTestId("show-cost").textContent).toBe("off");
    expect(api.fetchUserSettings.mock.calls.length).toBe(loads);
  });
});
