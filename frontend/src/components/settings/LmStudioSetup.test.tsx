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
import type { LmStudioStatus } from "../../apis/lmstudio";
import i18n from "../../i18n";
import { ApiError } from "../../utils/http";
import LmStudioSetup from "./LmStudioSetup";
import type { SetupChoice } from "./SetupSection";

const api = vi.hoisted(() => ({
  getLmStudioStatus: vi.fn(),
  startLmStudioServer: vi.fn(),
  downloadLmStudioModel: vi.fn(),
  loadLmStudioModel: vi.fn(),
  testLmStudioGeneration: vi.fn(),
  updateUserSettings: vi.fn(),
  refreshNovelaiTextPolicy: vi.fn(),
}));

vi.mock("../../apis/lmstudio", () => ({
  getLmStudioStatus: api.getLmStudioStatus,
  startLmStudioServer: api.startLmStudioServer,
  downloadLmStudioModel: api.downloadLmStudioModel,
  loadLmStudioModel: api.loadLmStudioModel,
  testLmStudioGeneration: api.testLmStudioGeneration,
}));

vi.mock("../../apis/settings", () => ({
  updateUserSettings: api.updateUserSettings,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({
    refreshNovelaiTextPolicy: api.refreshNovelaiTextPolicy,
  }),
}));

vi.mock("./SettingsView", async () => {
  const { createContext } = await import("react");
  return { SettingsViewContext: createContext({ mode: "v2" }) };
});

const GEMMA = "google/gemma-4-e4b";
const FAILED_HINT =
  "「状態を確かめ直す」を押すか、ページを読み込み直してから試してみてください";
const TOKEN = "sk-lm-secret-token";

const GEMMA_MODEL = {
  id: GEMMA,
  display_name: "Gemma 4 E4B",
  loaded: true,
  context_length: 16384,
  max_context_length: 131072,
  size_bytes: 6_300_000_000,
};

function makeStatus(overrides: Partial<LmStudioStatus> = {}): LmStudioStatus {
  return {
    mode: "local",
    platform: "windows",
    base_url: "http://127.0.0.1:1234",
    cli_found: true,
    server: "ok",
    models: [],
    manageable: true,
    recommended_model: GEMMA,
    model: "",
    context_length_target: 16384,
    download: null,
    api_key_source: "none",
    ready: false,
    download_page_url: "https://lmstudio.ai/download",
    ...overrides,
  };
}

const READY = makeStatus({ models: [GEMMA_MODEL], model: GEMMA, ready: true });

/** 状態の応答を順に返す。尽きたら最後の応答を返し続ける */
function queueStatuses(...statuses: LmStudioStatus[]) {
  const queue = [...statuses];
  api.getLmStudioStatus.mockImplementation(async () =>
    queue.length > 1 ? queue.shift() : queue[0],
  );
}

/** 一覧の行としての送り先(選択の受け渡し) */
function choiceOf(selected: boolean): SetupChoice {
  return {
    name: "auxTextProvider",
    value: "lmstudio",
    label: "LM Studio",
    description: "自分の PC で動かす LM Studio で生成します。",
    selected,
    onSelect: vi.fn(),
  };
}

function renderSetup(selected = true) {
  const onChanged = vi.fn();
  render(
    <LmStudioSetup
      choice={choiceOf(selected)}
      onChanged={onChanged}
      pollIntervalMs={0}
    />,
  );
  return onChanged;
}

function banner() {
  return screen.getByRole("status");
}

function step(title: RegExp) {
  const item = screen.getByText(title).closest("li");
  if (!item) throw new Error(`step not found: ${title}`);
  return item;
}

async function pressPrepare() {
  const button = await screen.findByRole("button", { name: "準備する" });
  await waitFor(() =>
    expect((button as HTMLButtonElement).disabled).toBe(false),
  );
  fireEvent.click(button);
}

/** 別のウィンドウからこの画面へ戻ってきたことにする(状態の読み直しが始まるまで待つ) */
async function returnToWindow() {
  const calls = api.getLmStudioStatus.mock.calls.length;
  await waitFor(() => {
    fireEvent.focus(window);
    expect(api.getLmStudioStatus.mock.calls.length).toBeGreaterThan(calls);
  });
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  for (const mock of Object.values(api)) mock.mockReset();
  api.updateUserSettings.mockResolvedValue({});
});

afterEach(cleanup);

describe("LmStudioSetup", () => {
  it("この PC: サーバーの起動から確認の生成まで順に行い、使える状態を知らせる", async () => {
    const stopped = makeStatus({ server: "unreachable" });
    const downloading = makeStatus({
      download: {
        model: GEMMA,
        status: "downloading",
        downloaded_bytes: 2_646_000_000,
        total_size_bytes: 6_300_000_000,
      },
    });
    const downloaded = makeStatus({
      models: [{ ...GEMMA_MODEL, loaded: false, context_length: null }],
      download: {
        model: GEMMA,
        status: "completed",
        downloaded_bytes: 6_300_000_000,
        total_size_bytes: 6_300_000_000,
      },
    });
    queueStatuses(
      stopped, // 画面を開いたとき
      stopped, // 準備の最初の確認
      makeStatus(), // 起動のあと
      downloading, // ダウンロードを始めた直後
      downloading,
      downloaded,
      READY,
    );
    api.startLmStudioServer.mockResolvedValue({ status: "running" });
    api.downloadLmStudioModel.mockResolvedValue({ status: "downloading" });
    api.loadLmStudioModel.mockResolvedValue({
      status: "loaded",
      context_length: 16384,
      reduced: false,
    });
    api.testLmStudioGeneration.mockResolvedValue({
      status: "ok",
      model: GEMMA,
      seconds: 1.2,
    });
    const onChanged = renderSetup();

    expect(
      await within(banner()).findByText(
        "LM Studio のサーバーが起動していません",
      ),
    ).toBeTruthy();
    // LM Studio は入っている(CLI が見つかった)ので、最初の段は済み
    expect(step(/LM Studio を入れて、1 回起動する/).className).toContain(
      "--done",
    );
    expect(step(/サーバーを起動する/).className).toContain("--todo");

    await pressPrepare();

    expect(await within(banner()).findByText("利用できます")).toBeTruthy();
    expect(
      within(banner()).getByText(`${GEMMA}（コンテキスト長 16384）`),
    ).toBeTruthy();
    expect(api.startLmStudioServer).toHaveBeenCalledTimes(1);
    expect(api.downloadLmStudioModel).toHaveBeenCalledWith(GEMMA);
    expect(api.loadLmStudioModel).toHaveBeenCalledWith(GEMMA);
    expect(api.testLmStudioGeneration).toHaveBeenCalledWith(GEMMA);
    const order = [
      api.startLmStudioServer,
      api.downloadLmStudioModel,
      api.loadLmStudioModel,
      api.testLmStudioGeneration,
    ].map((mock) => mock.mock.invocationCallOrder[0]);
    expect(order).toEqual([...order].sort((a, b) => a - b));
    for (const title of [
      /サーバーを起動する/,
      /モデルをダウンロードする/,
      /モデルを読み込む/,
      /確認の生成をする/,
    ]) {
      expect(step(title).className).toContain("--done");
    }
    // 使えるようになったことを、項目と NovelAI の方針の判定へ伝える
    expect(onChanged).toHaveBeenCalled();
    expect(api.refreshNovelaiTextPolicy).toHaveBeenCalled();
  });

  it("済んでいる段は飛ばし、失敗した段で止まって理由を出す", async () => {
    queueStatuses(
      makeStatus({
        models: [{ ...GEMMA_MODEL, loaded: false, context_length: null }],
      }),
    );
    api.loadLmStudioModel.mockRejectedValue(
      new ApiError("LM Studio returned HTTP 500", 400, "lmstudio_error"),
    );
    const onChanged = renderSetup();

    await pressPrepare();

    expect(
      await within(banner()).findByText("準備できませんでした"),
    ).toBeTruthy();
    expect(
      within(banner()).getByText(/LM Studio でエラーが起きました: .*HTTP 500/),
    ).toBeTruthy();
    // やり直し方を添える
    expect(banner().textContent).toContain(FAILED_HINT);
    // 起動済み・ダウンロード済みなので、その段は呼ばない。後ろの段にも進まない
    expect(api.startLmStudioServer).not.toHaveBeenCalled();
    expect(api.downloadLmStudioModel).not.toHaveBeenCalled();
    expect(api.testLmStudioGeneration).not.toHaveBeenCalled();
    expect(onChanged).not.toHaveBeenCalled();
    // もう一度押せる
    expect(
      (screen.getByRole("button", { name: "準備する" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false);
  });

  it("LM Studio が入っていないときは、入手先を案内する", async () => {
    queueStatuses(makeStatus({ server: "unreachable", cli_found: false }));
    api.startLmStudioServer.mockRejectedValue(
      new ApiError("not found", 400, "lmstudio_cli_not_found"),
    );
    renderSetup();

    expect(
      await within(banner()).findByText("LM Studio が見つかりません"),
    ).toBeTruthy();
    const link = screen.getByRole("link", { name: "LM Studio の入手先を開く" });
    expect(link.getAttribute("href")).toBe("https://lmstudio.ai/download");

    await pressPrepare();
    expect(
      await within(banner()).findByText(
        /LM Studio を入れて 1 回起動してください/,
      ),
    ).toBeTruthy();
    expect(api.downloadLmStudioModel).not.toHaveBeenCalled();
  });

  it("送り先に選んでいるあいだだけ開き、畳んだ行にも状態を出す", async () => {
    queueStatuses(READY);
    const { rerender } = render(
      <LmStudioSetup
        choice={choiceOf(false)}
        onChanged={vi.fn()}
        pollIntervalMs={0}
      />,
    );

    // 開かなくても、準備が済んでいることが分かる
    const toggle = await screen.findByRole("button", {
      name: "LM Studio の準備: 利用できます",
    });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(within(toggle).getByText("利用できます")).toBeTruthy();
    expect(
      (screen.getByRole("radio", { name: "LM Studio" }) as HTMLInputElement)
        .checked,
    ).toBe(false);

    rerender(
      <LmStudioSetup
        choice={choiceOf(true)}
        onChanged={vi.fn()}
        pollIntervalMs={0}
      />,
    );
    await waitFor(() =>
      expect(toggle.getAttribute("aria-expanded")).toBe("true"),
    );
    expect(
      (screen.getByRole("radio", { name: "LM Studio" }) as HTMLInputElement)
        .checked,
    ).toBe(true);
  });

  it("速さの目安を参考値として載せ、既定のモデルに印を付ける", async () => {
    queueStatuses(makeStatus());
    renderSetup();

    const summary = await screen.findByText("速さの目安（参考値）");
    const details = summary.closest("details");
    if (!details) throw new Error("speed guide not found");
    // 開かなければ見えない(縦に長くしない)
    expect(details.open).toBe(false);
    expect(details.querySelectorAll("li")).toHaveLength(5);
    expect(details.textContent).toContain(
      "通常プレイで指示を送ってから絵が出るまで",
    );
    await waitFor(() =>
      expect(
        within(details).getAllByText(`モデル: ${GEMMA}（既定）`),
      ).toHaveLength(4),
    );
    expect(within(details).getByText("モデル: google/gemma-3-1b")).toBeTruthy();
    // ダウンロードに時間がかかることは、開かなくても見える手順に書く
    expect(step(/モデルをダウンロードする/).textContent).toContain(
      "1 時間以上かかることがあります",
    );
  });

  it("状態を読めなかったときは、やり直し方を案内し、確かめ直すと進める", async () => {
    api.getLmStudioStatus.mockRejectedValue(new Error("Failed to fetch"));
    renderSetup();

    expect(
      await within(banner()).findByText("準備できませんでした"),
    ).toBeTruthy();
    expect(banner().textContent).toContain(FAILED_HINT);

    queueStatuses(makeStatus());
    fireEvent.click(screen.getByRole("button", { name: "状態を確かめ直す" }));

    expect(await within(banner()).findByText("準備の途中です")).toBeTruthy();
    expect(banner().textContent).not.toContain(FAILED_HINT);
  });

  it("LM Studio を入れて画面へ戻ると、押さなくても表示が追いつく", async () => {
    queueStatuses(makeStatus({ server: "unreachable", cli_found: false }));
    api.startLmStudioServer.mockRejectedValue(
      new ApiError("not found", 400, "lmstudio_cli_not_found"),
    );
    renderSetup();

    expect(
      await within(banner()).findByText("LM Studio が見つかりません"),
    ).toBeTruthy();
    // 入れ終わったあとに押すボタンを、手順と帯の両方で案内する
    const install = step(/LM Studio を入れて、1 回起動する/);
    expect(install.className).toContain("--todo");
    expect(install.textContent).toContain("「状態を確かめ直す」");
    expect(banner().textContent).toContain("「状態を確かめ直す」");

    // 入れる前に押して、失敗の表示が出ている
    await pressPrepare();
    expect(
      await within(banner()).findByText("準備できませんでした"),
    ).toBeTruthy();

    // LM Studio を入れて 1 回起動し、この画面へ戻ってきた
    queueStatuses(makeStatus({ server: "unreachable" }));
    await returnToWindow();

    expect(
      await within(banner()).findByText(
        "LM Studio のサーバーが起動していません",
      ),
    ).toBeTruthy();
    expect(step(/LM Studio を入れて、1 回起動する/).className).toContain(
      "--done",
    );
  });

  it("画面へ戻っても状態が変わっていなければ、失敗の表示を残す", async () => {
    queueStatuses(
      makeStatus({
        models: [{ ...GEMMA_MODEL, loaded: false, context_length: null }],
      }),
    );
    api.loadLmStudioModel.mockRejectedValue(
      new ApiError("LM Studio returned HTTP 500", 400, "lmstudio_error"),
    );
    renderSetup();

    await pressPrepare();
    expect(
      await within(banner()).findByText("準備できませんでした"),
    ).toBeTruthy();

    await returnToWindow();
    // 読み直しの結果が画面へ反映されるまで待つ
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(within(banner()).getByText("準備できませんでした")).toBeTruthy();
  });

  it("ダウンロードが失敗したら、読み込みへ進まない", async () => {
    queueStatuses(
      makeStatus(),
      makeStatus(),
      makeStatus({
        download: {
          model: GEMMA,
          status: "failed",
          downloaded_bytes: 10,
          total_size_bytes: 100,
        },
      }),
    );
    api.downloadLmStudioModel.mockResolvedValue({ status: "downloading" });
    renderSetup();

    await pressPrepare();

    expect(
      await within(banner()).findByText(/ダウンロードに失敗しました/),
    ).toBeTruthy();
    expect(api.loadLmStudioModel).not.toHaveBeenCalled();
  });

  it("別の PC: 手順とコマンドを出し、URL とトークンを保存してから準備する", async () => {
    const empty = makeStatus({
      mode: "remote",
      base_url: "",
      cli_found: null,
      server: "not_configured",
    });
    const connected = makeStatus({
      mode: "remote",
      base_url: "http://192.168.11.112:1234",
      cli_found: null,
      models: [GEMMA_MODEL],
      api_key_source: "settings",
    });
    queueStatuses(empty, connected, {
      ...connected,
      model: GEMMA,
      ready: true,
    });
    api.updateUserSettings.mockResolvedValue({
      lmstudio_base_url: "http://192.168.11.112:1234",
      lmstudio_api_key_set: true,
    });
    api.loadLmStudioModel.mockResolvedValue({
      status: "already_loaded",
      context_length: 16384,
      reduced: false,
    });
    api.testLmStudioGeneration.mockResolvedValue({ status: "ok" });
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    renderSetup();

    expect(
      await within(banner()).findByText("別の PC の URL を入力してください"),
    ).toBeTruthy();
    // 別の PC で行う段は、コマンドと LM Studio での操作で案内する
    const serverStep = step(/別の PC でサーバーを起動する/);
    expect(
      within(serverStep).getByText(
        "lms server start --bind 0.0.0.0 --port 1234",
      ),
    ).toBeTruthy();
    fireEvent.click(within(serverStep).getByRole("button", { name: "コピー" }));
    await waitFor(() =>
      expect(writeText).toHaveBeenCalledWith(
        "lms server start --bind 0.0.0.0 --port 1234",
      ),
    );
    expect(
      await within(serverStep).findByRole("button", { name: "コピーしました" }),
    ).toBeTruthy();
    expect(
      screen.getByText(/Require Authentication.*Create new token/),
    ).toBeTruthy();
    // この PC 用の段(サーバーをここから起動する)は出さない
    expect(screen.queryByText("LM Studio のサーバーを起動する")).toBeNull();

    fireEvent.change(screen.getByLabelText("別の PC の URL"), {
      target: { value: " 192.168.11.112:1234 " },
    });
    const token = screen.getByLabelText(/API トークン/) as HTMLInputElement;
    expect(token.type).toBe("password");
    fireEvent.change(token, { target: { value: TOKEN } });
    await pressPrepare();

    expect(await within(banner()).findByText("利用できます")).toBeTruthy();
    expect(api.updateUserSettings).toHaveBeenCalledWith({
      lmstudio_base_url: "192.168.11.112:1234",
      lmstudio_api_key: TOKEN,
    });
    // 保存は準備より先
    expect(api.updateUserSettings.mock.invocationCallOrder[0]).toBeLessThan(
      api.loadLmStudioModel.mock.invocationCallOrder[0],
    );
    // 別の PC のサーバーはここから起動しない
    expect(api.startLmStudioServer).not.toHaveBeenCalled();
    // 保存した URL は直した形で出し、トークンは有無だけ出す
    expect(
      (screen.getByLabelText("別の PC の URL") as HTMLInputElement).value,
    ).toBe("http://192.168.11.112:1234");
    expect(
      (screen.getByLabelText(/API トークン/) as HTMLInputElement).value,
    ).toBe("");
    expect(screen.getByText("設定済み")).toBeTruthy();
    expect(document.body.textContent).not.toContain(TOKEN);
  });

  it("別の PC: 受け付けられない URL は理由を出し、準備へ進まない", async () => {
    queueStatuses(
      makeStatus({
        mode: "remote",
        base_url: "",
        cli_found: null,
        server: "not_configured",
      }),
    );
    api.updateUserSettings.mockRejectedValue(
      new ApiError("not local", 400, "lmstudio_url_not_local"),
    );
    renderSetup();

    fireEvent.change(await screen.findByLabelText("別の PC の URL"), {
      target: { value: "https://api.example.com" },
    });
    await pressPrepare();

    expect(
      await within(banner()).findByText(/LAN 内のアドレスだけを指定できます/),
    ).toBeTruthy();
    expect(api.loadLmStudioModel).not.toHaveBeenCalled();
    // 入力は残す(直してもう一度押せる)
    expect(
      (screen.getByLabelText("別の PC の URL") as HTMLInputElement).value,
    ).toBe("https://api.example.com");
  });

  it("別の PC: トークンが違うときは認証が必要と伝え、準備は止まる", async () => {
    queueStatuses(
      makeStatus({
        mode: "remote",
        base_url: "http://192.168.11.112:1234",
        cli_found: null,
        server: "unauthorized",
        api_key_source: "settings",
      }),
    );
    renderSetup();

    expect(await within(banner()).findByText("認証が必要です")).toBeTruthy();
    expect(within(banner()).getByText(/API トークンが違います/)).toBeTruthy();

    await pressPrepare();
    expect(
      await within(banner()).findByText(
        /API トークンが違うか、入力されていません/,
      ),
    ).toBeTruthy();
    expect(api.downloadLmStudioModel).not.toHaveBeenCalled();
    expect(api.loadLmStudioModel).not.toHaveBeenCalled();
  });

  it("場所を切り替えると保存し、準備し直しになったことを知らせる", async () => {
    queueStatuses(
      READY,
      makeStatus({
        mode: "remote",
        base_url: "http://192.168.11.112:1234",
        cli_found: null,
        server: "unreachable",
      }),
    );
    api.updateUserSettings.mockResolvedValue({
      lmstudio_mode: "remote",
      lmstudio_base_url: "http://192.168.11.112:1234",
    });
    const onChanged = renderSetup();
    expect(await within(banner()).findByText("利用できます")).toBeTruthy();

    fireEvent.click(screen.getByRole("radio", { name: "LAN 内の別の PC" }));

    expect(
      await within(banner()).findByText("別の PC の LM Studio に届きません"),
    ).toBeTruthy();
    expect(api.updateUserSettings).toHaveBeenCalledWith({
      lmstudio_mode: "remote",
    });
    // 前に入れた URL を出す
    expect(
      (screen.getByLabelText("別の PC の URL") as HTMLInputElement).value,
    ).toBe("http://192.168.11.112:1234");
    expect(onChanged).toHaveBeenCalled();
    expect(api.refreshNovelaiTextPolicy).toHaveBeenCalled();
  });

  it("送り先に選んでいないときは、選ぶと使われると伝える", async () => {
    queueStatuses(READY);
    renderSetup(false);

    // 選んでいない行は畳まれているので、右端から準備の欄を開く
    fireEvent.click(
      await screen.findByRole("button", {
        name: "LM Studio の準備: 利用できます",
      }),
    );
    expect(
      await within(banner()).findByText(
        /この送り先を選ぶと、補助の生成に使われます。/,
      ),
    ).toBeTruthy();
  });

  it("画面を開いたときにダウンロード中なら、進み具合を読み直して出す", async () => {
    const at = (downloaded: number) =>
      makeStatus({
        download: {
          model: GEMMA,
          status: "downloading",
          downloaded_bytes: downloaded,
          total_size_bytes: 6_300_000_000,
        },
      });
    queueStatuses(at(630_000_000), at(3_150_000_000));
    renderSetup();

    expect(
      await within(banner()).findByText("モデルをダウンロードしています"),
    ).toBeTruthy();
    expect(
      await within(step(/モデルをダウンロードする/)).findByText(
        "50%（3.1 / 6.3 GB）",
      ),
    ).toBeTruthy();
    // 準備を押していないので、ダウンロードは始め直さない
    expect(api.downloadLmStudioModel).not.toHaveBeenCalled();
  });

  it("サーバーにあるほかのモデルを選んで準備できる", async () => {
    const other = { ...GEMMA_MODEL, id: "qwen/qwen3-4b" };
    const listed = makeStatus({ models: [GEMMA_MODEL, other] });
    queueStatuses(listed, listed, {
      ...listed,
      model: other.id,
      ready: true,
    });
    api.loadLmStudioModel.mockResolvedValue({
      status: "already_loaded",
      context_length: 16384,
      reduced: false,
    });
    api.testLmStudioGeneration.mockResolvedValue({ status: "ok" });
    renderSetup();

    const select = (await screen.findByLabelText(
      "使うモデル",
    )) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe(GEMMA));
    expect(screen.getByText("既定のモデルです。")).toBeTruthy();
    fireEvent.change(select, { target: { value: other.id } });
    expect(screen.getByText(`既定のモデルは ${GEMMA} です。`)).toBeTruthy();
    await pressPrepare();

    await waitFor(() =>
      expect(api.testLmStudioGeneration).toHaveBeenCalledWith(other.id),
    );
    expect(api.loadLmStudioModel).toHaveBeenCalledWith(other.id);
    // 手で実行するコマンドも、選んだモデルで出す
    expect(screen.getByText(`lms get ${other.id} -y`)).toBeTruthy();
    expect(screen.getByText(`lms load ${other.id} -c 16384 -y`)).toBeTruthy();
  });
});
