import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptUsage } from "../../apis/nanogpt";
import i18n from "../../i18n";
import { NanoGptStatusItem } from "./NanoGptSettings";

const USAGE: NanogptUsage = {
  in_use: true,
  configured: true,
  active: true,
  state: "active",
  weekly_input_tokens: {
    used: 1200,
    limit: 60_000_000,
    remaining: 59_998_800,
    reset_at: 1,
  },
  daily_images: { used: 8, limit: 100, remaining: 92, reset_at: 1 },
  billing_mode: "subscription_only",
  subscription_only: true,
  degraded: false,
  fetched_at: 1,
  error: null,
  ledger: {
    boot_id: "boot",
    reference_usd: 0,
    charged_usd: 0,
    text_requests: 0,
    images: 0,
  },
};

function makeSettings() {
  return {
    state: {
      imageProvider: "novelai",
      nanogptConfigured: true,
      nanogptInUse: false,
      nanogptImageInUse: false,
      nanogptTextInUse: false,
    },
    nanogpt: {
      usage: null as NanogptUsage | null,
      fetchFailed: false,
      referenceUsd: 0,
      chargedUsd: 0,
      resetCost: vi.fn(),
      refresh: vi.fn(),
    },
  };
}

const settings = vi.hoisted(() => ({
  value: null as unknown as ReturnType<typeof makeSettings>,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.value = makeSettings();
});

afterEach(cleanup);

/** NanoGPT へ生成を送っている構成にする(利用状況を読めている) */
function useNanogpt(state: Partial<ReturnType<typeof makeSettings>["state"]>) {
  Object.assign(settings.value.state, { nanogptInUse: true }, state);
  settings.value.nanogpt.usage = USAGE;
}

describe("NanoGptStatusItem", () => {
  it("NovelAI だけの構成でキーがあれば、文章をすべて NanoGPT で作る手順を出す", () => {
    render(<NanoGptStatusItem />);

    const status = screen.getByTestId("nanogpt-settings-status");
    expect(status.textContent).toContain("API キーは設定済みです");
    expect(status.textContent).toContain(
      "文章をすべて NanoGPT で作る使い方（推奨）に切り替えられます",
    );
    const steps = screen.getByRole("group", {
      name: "文章をすべて NanoGPT で作る（推奨の使い方）",
    });
    expect(steps.querySelector("code")?.textContent).toBe(
      "FEELING_PROVIDER=nanogpt",
    );
    expect(steps.textContent).toContain("設定ファイル（config.env）");
    expect(steps.textContent).toContain(
      "画面の上端の帯が「文章 NanoGPT」になれば切り替えは完了です",
    );
    // 絵は NovelAI のままで、同意を確かめることも先に伝える
    expect(steps.textContent).toContain("絵は NovelAI で描く使い方です");
    expect(steps.textContent).toContain("API キー利用の同意を確かめます");
    // 生成していないあいだは利用状況を出さない
    expect(screen.queryByTestId("nanogpt-settings-usage")).toBeNull();
  });

  it("補助の送り先だけ NanoGPT の構成でも手順を出し、画像の残りは出さない", () => {
    useNanogpt({});
    render(<NanoGptStatusItem />);

    expect(screen.getByTestId("nanogpt-settings-combined")).toBeTruthy();
    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(within(usage).getByText("入力トークン（今週）")).toBeTruthy();
    expect(within(usage).queryByText("画像の残り（今日）")).toBeNull();
  });

  it("文章を NanoGPT で作る構成では手順を出さず、画像の残りも出さない", () => {
    useNanogpt({ nanogptTextInUse: true });
    render(<NanoGptStatusItem />);

    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(within(usage).getByText("入力トークン（今週）")).toBeTruthy();
    expect(within(usage).queryByText("画像の残り（今日）")).toBeNull();
    expect(within(usage).getByText("料金")).toBeTruthy();
    expect(within(usage).getByText("API キーの種類")).toBeTruthy();
  });

  it("絵も NanoGPT で描く構成では、画像の残りを出す", () => {
    useNanogpt({
      imageProvider: "nanogpt",
      nanogptImageInUse: true,
      nanogptTextInUse: true,
    });
    render(<NanoGptStatusItem />);

    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(within(usage).getByText("画像の残り（今日）")).toBeTruthy();
    expect(usage.textContent).toContain("92 / 100 枚");
  });

  it("NovelAI だけの構成でキーが無ければ、赤くせずに、キーと FEELING_PROVIDER の行をまとめて案内する", () => {
    settings.value.state.nanogptConfigured = false;
    render(<NanoGptStatusItem />);

    const status = screen.getByTestId("nanogpt-settings-status");
    expect(status.className).toContain("speech-settings__banner--idle");
    expect(status.textContent).toContain("NanoGPT は使っていません");
    expect(status.textContent).toContain("API キーは未設定です");
    // 切り替えだけの枠は出さず、キーの準備の手順に切り替えの行も含める
    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
    expect(document.querySelector("code")?.textContent).toBe(
      "FEELING_PROVIDER=nanogpt\nNANOGPT_API_KEY=",
    );
    const intro = screen.getByTestId("nanogpt-settings-setup-combined");
    expect(intro.textContent).toContain(
      "API キー（NANOGPT_API_KEY=）に加えて、FEELING_PROVIDER=nanogpt の行が要ります",
    );
    const item = document.querySelector(".nanogpt-settings");
    expect(item?.textContent).toContain("絵は NovelAI で描く使い方です");
    expect(item?.textContent).toContain(
      "画面の上端の帯が「文章 NanoGPT」になれば準備は完了です",
    );
    // 補助の生成だけに使う人には、キーだけを書くことを伝える
    expect(item?.textContent).toContain(
      "FEELING_PROVIDER=nanogpt の行を書かずに NANOGPT_API_KEY= だけを書き足し",
    );
  });

  it("絵を NovelAI で描かない構成でキーが無ければ、キーの行だけを案内する", () => {
    Object.assign(settings.value.state, {
      imageProvider: "openrouter",
      nanogptConfigured: false,
    });
    render(<NanoGptStatusItem />);

    expect(document.querySelector("code")?.textContent).toBe(
      "NANOGPT_API_KEY=",
    );
    expect(screen.queryByTestId("nanogpt-settings-setup-combined")).toBeNull();
  });

  it("使う構成なのにキーが無ければ、赤い帯で知らせ、キーの行だけを案内する", () => {
    Object.assign(settings.value.state, {
      nanogptConfigured: false,
      nanogptInUse: true,
      nanogptTextInUse: true,
    });
    render(<NanoGptStatusItem />);

    const status = screen.getByTestId("nanogpt-settings-status");
    expect(status.className).toContain("speech-settings__banner--error");
    expect(status.textContent).toContain("API キーが未設定です");
    // FEELING_PROVIDER はすでに nanogpt なので、書き足すのはキーだけ
    expect(document.querySelector("code")?.textContent).toBe(
      "NANOGPT_API_KEY=",
    );
    expect(screen.queryByTestId("nanogpt-settings-setup-combined")).toBeNull();
  });

  it("生成できない状態では、見出しも生成できないことを伝える", () => {
    useNanogpt({ nanogptTextInUse: true });
    settings.value.nanogpt.usage = { ...USAGE, error: "unauthorized" };
    render(<NanoGptStatusItem />);

    const status = screen.getByTestId("nanogpt-settings-status");
    expect(status.className).toContain("speech-settings__banner--error");
    expect(status.textContent).toContain("NanoGPT で生成できない状態です");
    expect(status.textContent).not.toContain("NanoGPT で生成しています");
  });

  it("絵を NovelAI で描かない構成には、切り替えの手順を出さず、手順の案内も書かない", () => {
    settings.value.state.imageProvider = "openrouter";
    render(<NanoGptStatusItem />);

    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
    expect(
      screen.getByTestId("nanogpt-settings-status").textContent,
    ).not.toContain("下の手順");
  });

  it("利用状況を読み込むまでは「読み込み中」と出す", () => {
    useNanogpt({ nanogptTextInUse: true });
    settings.value.nanogpt.usage = null;
    render(<NanoGptStatusItem />);

    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(usage.textContent).toContain("読み込み中…");
    expect(usage.textContent).not.toContain("読めていません");
  });

  it("前の数字のまま読み直せていなければ、いつの数字かを知らせる", () => {
    useNanogpt({ nanogptTextInUse: true });
    const fetched = new Date();
    fetched.setHours(9, 5, 0, 0);
    settings.value.nanogpt.usage = {
      ...USAGE,
      fetched_at: fetched.getTime() / 1000,
      error: "timeout",
    };
    render(<NanoGptStatusItem />);

    expect(
      screen.getByText("09:05 時点の数字です（読み直せませんでした）。"),
    ).toBeTruthy();
  });

  it("このアプリのバックエンドから読めなかったときも、いつの数字かを知らせる", () => {
    useNanogpt({ nanogptTextInUse: true });
    const fetched = new Date();
    fetched.setHours(19, 4, 0, 0);
    settings.value.nanogpt.usage = {
      ...USAGE,
      fetched_at: fetched.getTime() / 1000,
    };
    settings.value.nanogpt.fetchFailed = true;
    render(<NanoGptStatusItem />);

    expect(
      screen.getByText("19:04 時点の数字です（読み直せませんでした）。"),
    ).toBeTruthy();
    // 読めたときの「時点の数字です。」は重ねない
    expect(screen.queryByText("19:04 時点の数字です。")).toBeNull();
  });

  it("一度も読めないまま失敗したら、読み込み中のままにしない", () => {
    useNanogpt({ nanogptTextInUse: true });
    settings.value.nanogpt.usage = null;
    settings.value.nanogpt.fetchFailed = true;
    render(<NanoGptStatusItem />);

    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(usage.textContent).not.toContain("読み込み中…");
    expect(
      screen.getByText("NanoGPT の利用状況を読めませんでした。"),
    ).toBeTruthy();
  });

  it("読み直しているあいだはボタンを止め、読み直せなければ注意の文で知らせる", async () => {
    useNanogpt({ nanogptTextInUse: true });
    settings.value.nanogpt.usage = { ...USAGE, fetched_at: 1_797_000_000 };
    let finish: (value: { usage: NanogptUsage; fresh: boolean }) => void =
      () => {};
    settings.value.nanogpt.refresh = vi.fn(
      () =>
        new Promise<{ usage: NanogptUsage; fresh: boolean }>((resolve) => {
          finish = resolve;
        }),
    );
    const { rerender } = render(<NanoGptStatusItem />);

    const button = screen.getByTestId("nanogpt-settings-refresh");
    fireEvent.click(button);
    expect(settings.value.nanogpt.refresh).toHaveBeenCalledWith(true);
    expect(button.hasAttribute("disabled")).toBe(true);
    expect(button.textContent).toContain("読み直しています…");

    // 読み直しの失敗は、共有している利用状況に error として入る
    const failed = { ...USAGE, fetched_at: 1_797_000_000, error: "http" };
    settings.value.nanogpt.usage = failed;
    await act(async () => {
      finish({ usage: failed, fresh: false });
    });

    expect(button.hasAttribute("disabled")).toBe(false);
    const stale = screen.getByText(/時点の数字です（読み直せませんでした）。/);
    expect(stale).toBeTruthy();
    expect(screen.queryByTestId("nanogpt-settings-refresh-result")).toBeNull();

    // 自動の読み込みで読めたら、失敗の知らせは残さない
    settings.value.nanogpt.usage = { ...USAGE, fetched_at: 1_797_000_060 };
    rerender(<NanoGptStatusItem />);
    expect(screen.queryByText(/読み直せませんでした/)).toBeNull();
    expect(
      screen.getByTestId("nanogpt-settings-refresh-result").textContent,
    ).toMatch(/時点の数字です。$/);
  });
  it("従量課金専用のキーでは、入力トークンの行を出さず、文章を残高から支払うことを伝える", () => {
    useNanogpt({
      imageProvider: "nanogpt",
      nanogptImageInUse: true,
      nanogptTextInUse: true,
    });
    settings.value.nanogpt.usage = {
      ...USAGE,
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
    };
    settings.value.nanogpt.chargedUsd = 0.34;
    render(<NanoGptStatusItem />);

    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(within(usage).queryByText("入力トークン（今週）")).toBeNull();
    // 画像は、サブスクリプションの対象のモデルなら 1 日の枠を使う
    expect(within(usage).getByText("画像の残り（今日）")).toBeTruthy();
    expect(usage.textContent).toContain("請求 $0.34");
    expect(usage.textContent).not.toContain("従量課金なら");
    expect(usage.textContent).toContain(
      "従量課金のキー（文章は NanoGPT の残高から支払われます）",
    );
    const note = screen.getByTestId("nanogpt-settings-payg").textContent;
    expect(note).toContain(
      "文章はどのモデルでも、生成のたびに NanoGPT の残高から支払われます",
    );
    expect(note).toContain("対象のモデルなら 1 日の枠を使い");
    // 「枠を使い切ると残高から」の注意は、文章も枠を使うキーだけに出す
    expect(screen.queryByTestId("nanogpt-settings-overflow")).toBeNull();
  });

  it("従量課金専用のキーでサブスクリプションが有効でないときは、画像の枠の行も出さない", () => {
    useNanogpt({
      imageProvider: "nanogpt",
      nanogptImageInUse: true,
      nanogptTextInUse: true,
    });
    settings.value.nanogpt.usage = {
      ...USAGE,
      active: false,
      state: "inactive",
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
    };
    render(<NanoGptStatusItem />);

    const usage = screen.getByTestId("nanogpt-settings-usage");
    expect(within(usage).queryByText("入力トークン（今週）")).toBeNull();
    expect(within(usage).queryByText("画像の残り（今日）")).toBeNull();
    expect(
      screen.queryByText(/サブスクリプションが有効ではありません/),
    ).toBeNull();
  });
});
