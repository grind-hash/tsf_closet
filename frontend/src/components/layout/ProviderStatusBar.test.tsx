import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptUsage } from "../../apis/nanogpt";
import i18n from "../../i18n";
import ProviderStatusBar from "./ProviderStatusBar";

/** 文章も絵も NanoGPT で作る構成 */
function makeState(overrides: Record<string, unknown> = {}) {
  return {
    textProvider: "nanogpt",
    imageProvider: "nanogpt",
    userSettingsLoaded: true,
    novelaiTextInUse: false,
    nanogptTextInUse: true,
    auxTextProvider: "default",
    auxTextProviderOptions: [] as string[],
    anlasBalance: null as unknown,
    nanogptInUse: true,
    nanogptImageInUse: true,
    ...overrides,
  };
}

/** 文章も絵も NovelAI で作る構成 */
const NOVELAI_ONLY = {
  textProvider: "novelai",
  imageProvider: "novelai",
  novelaiTextInUse: true,
  nanogptTextInUse: false,
  nanogptInUse: false,
  nanogptImageInUse: false,
};

/** 文章を NanoGPT で作り、絵だけ NovelAI で描く構成 */
const COMBINED = {
  textProvider: "nanogpt",
  imageProvider: "novelai",
  nanogptImageInUse: false,
};

const ANLAS = { totalAnlas: 16285, fixedAnlas: 9670, purchasedAnlas: 6615 };

const settings = vi.hoisted(() => ({
  value: {
    state: {} as Record<string, unknown>,
    isNovelaiV5Active: false,
    nanogpt: {
      usage: null as unknown,
      referenceUsd: 0,
      chargedUsd: 0,
      resetCost: vi.fn(),
    },
  },
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

function usage(overrides: Partial<NanogptUsage> = {}): NanogptUsage {
  return {
    in_use: true,
    configured: true,
    active: true,
    state: "active",
    weekly_input_tokens: {
      used: 10_500,
      limit: 60_000_000,
      remaining: 59_989_500,
      reset_at: new Date(2026, 11, 14, 9, 0).getTime(),
    },
    daily_images: {
      used: 8,
      limit: 100,
      remaining: 92,
      reset_at: new Date(2026, 11, 8, 9, 0).getTime(),
    },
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
    ...overrides,
  };
}

/** 帯に並んだプロバイダーの欄を、「役割 名前」の形で順に返す */
function headings(): string[] {
  return Array.from(
    document.querySelectorAll(".provider-status__heading"),
    (heading) =>
      Array.from(heading.children, (child) => child.textContent).join(" "),
  );
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.value = {
    state: makeState(),
    isNovelaiV5Active: false,
    nanogpt: {
      usage: usage(),
      referenceUsd: 0.12,
      chargedUsd: 0,
      resetCost: vi.fn(),
    },
  };
});

afterEach(cleanup);

describe("ProviderStatusBar: いまの構成", () => {
  it("文章も絵も NovelAI なら、1 つの欄にまとめる", () => {
    settings.value.state = makeState(NOVELAI_ONLY);
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["文章・絵 NovelAI"]);
    expect(screen.queryByTestId("provider-status-nanogpt")).toBeNull();
  });

  it("文章が NanoGPT で絵が NovelAI なら、文章・絵の順に分け、利用状況は NanoGPT の欄に出す", () => {
    settings.value.state = makeState(COMBINED);
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["文章 NanoGPT", "絵 NovelAI"]);
    const nanogpt = screen.getByTestId("provider-status-nanogpt");
    expect(nanogpt.textContent).toContain("入力 10.5K / 60M（今週）");
    // 絵を NanoGPT で描かないので、画像の残りは出さない
    expect(screen.queryByTestId("nanogpt-usage-images")).toBeNull();
    expect(
      screen.getByTestId("provider-status-novelai").textContent,
    ).not.toContain("入力");
  });

  it("文章も絵も NanoGPT なら、1 つの欄にまとめて画像の残りも出す", () => {
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["文章・絵 NanoGPT"]);
    expect(screen.getByTestId("nanogpt-usage-images").textContent).toBe(
      "画像 残り 92 枚",
    );
  });

  it("補助だけ NanoGPT へ回しているときは、補助の欄を足す", () => {
    settings.value.state = makeState({
      ...NOVELAI_ONLY,
      nanogptInUse: true,
      auxTextProvider: "nanogpt",
      auxTextProviderOptions: ["nanogpt"],
    });
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["文章・絵 NovelAI", "補助 NanoGPT"]);
    expect(screen.getByTestId("provider-status-nanogpt").textContent).toContain(
      "入力 10.5K / 60M（今週）",
    );
  });

  it("NovelAI も NanoGPT も使わない構成では出さない", () => {
    settings.value.state = makeState({
      textProvider: "openrouter",
      imageProvider: "openrouter",
      nanogptTextInUse: false,
      nanogptInUse: false,
      nanogptImageInUse: false,
    });
    render(<ProviderStatusBar />);
    expect(screen.queryByTestId("provider-status")).toBeNull();
  });

  it("構成をまだ読めていないあいだも、NanoGPT の利用状況は役割なしで出す", () => {
    settings.value.state = makeState({ textProvider: null });
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["NanoGPT"]);
    expect(screen.getByTestId("nanogpt-usage-tokens").textContent).toBe(
      "入力 10.5K / 60M（今週）",
    );
  });

  it("構成が決まる場所を、欄の見出しの title で伝える", () => {
    render(<ProviderStatusBar />);
    expect(
      document
        .querySelector(".provider-status__heading")
        ?.getAttribute("title"),
    ).toContain("設定ファイル（config.env）");
  });
});

describe("ProviderStatusBar: Anlas の残り", () => {
  it("showAnlas の画面では、絵を NovelAI で描く欄に Anlas の残りを出す", () => {
    settings.value.state = makeState({ ...COMBINED, anlasBalance: ANLAS });
    render(<ProviderStatusBar showAnlas />);
    const novelai = screen.getByTestId("provider-status-novelai");
    expect(novelai.textContent).toContain("Anlas: 16,285");
    expect(novelai.textContent).toContain("(9,670 + 6,615)");
    expect(
      screen.getByTestId("provider-status-nanogpt").textContent,
    ).not.toContain("Anlas");
  });

  it("showAnlas でない画面では、Anlas の残りは出さない(各画面の表示に任せる)", () => {
    settings.value.state = makeState({ ...COMBINED, anlasBalance: ANLAS });
    render(<ProviderStatusBar />);
    expect(headings()).toEqual(["文章 NanoGPT", "絵 NovelAI"]);
    expect(screen.getByTestId("provider-status").textContent).not.toContain(
      "Anlas",
    );
  });

  it("絵を NovelAI で描かない構成では、showAnlas でも出さない", () => {
    settings.value.state = makeState({ anlasBalance: ANLAS });
    render(<ProviderStatusBar showAnlas />);
    expect(screen.getByTestId("provider-status").textContent).not.toContain(
      "Anlas",
    );
  });

  it("構成をまだ読めていないあいだも、Anlas の残りは役割なしで出す", () => {
    settings.value.state = makeState({
      ...NOVELAI_ONLY,
      textProvider: null,
      anlasBalance: ANLAS,
    });
    render(<ProviderStatusBar showAnlas />);
    expect(headings()).toEqual(["NovelAI"]);
    expect(screen.getByTestId("provider-status-novelai").textContent).toContain(
      "Anlas: 16,285",
    );
  });
});

describe("ProviderStatusBar: NanoGPT の利用状況", () => {
  it("今週の入力トークン・画像の残り・料金を出す", () => {
    render(<ProviderStatusBar />);
    expect(screen.getByTestId("nanogpt-usage-tokens").textContent).toBe(
      "入力 10.5K / 60M（今週）",
    );
    expect(screen.getByTestId("nanogpt-usage-images").textContent).toBe(
      "画像 残り 92 枚",
    );
    expect(screen.getByTestId("nanogpt-usage-reference").textContent).toBe(
      "従量課金なら約 $0.12",
    );
    expect(screen.getByTestId("nanogpt-usage-charged").textContent).toBe(
      "請求 $0.00",
    );
  });

  it("絵を NanoGPT で描かない構成では、画像の残りも枠切れの知らせも出さない", () => {
    // 絵だけ NovelAI で描く構成。NanoGPT の画像の枠は生成に関わらない
    settings.value.state = makeState(COMBINED);
    settings.value.nanogpt.usage = usage({
      daily_images: {
        used: 100,
        limit: 100,
        remaining: 0,
        reset_at: new Date(2026, 11, 8, 9, 0).getTime(),
      },
    });
    render(<ProviderStatusBar />);
    expect(screen.getByTestId("nanogpt-usage-tokens").textContent).toBe(
      "入力 10.5K / 60M（今週）",
    );
    expect(screen.queryByTestId("nanogpt-usage-images")).toBeNull();
    expect(screen.queryByText(/今日の画像の枠を使い切りました/)).toBeNull();
  });

  it("料金の表示を 0 に戻す前に確かめ、「0 に戻す」で戻す", () => {
    render(<ProviderStatusBar />);
    fireEvent.click(
      screen.getByRole("button", { name: "料金の表示を 0 に戻す" }),
    );
    // 押しただけでは戻さず、いまの額を出して確かめる
    expect(settings.value.nanogpt.resetCost).not.toHaveBeenCalled();
    const dialog = screen.getByTestId("nanogpt-reset-cost-confirm");
    expect(dialog.textContent).toContain("料金の表示を 0 に戻しますか");
    expect(dialog.textContent).toContain("参考額（$0.12）");
    expect(dialog.textContent).toContain("請求された額（$0.00）");
    // 確認は帯の外に出す(帯の書体を引き継がせない)
    expect(screen.getByTestId("provider-status").contains(dialog)).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "0 に戻す" }));
    expect(settings.value.nanogpt.resetCost).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("nanogpt-reset-cost-confirm")).toBeNull();
  });

  it("確認で「やめる」を選ぶと、料金の表示は戻さない", () => {
    render(<ProviderStatusBar />);
    fireEvent.click(
      screen.getByRole("button", { name: "料金の表示を 0 に戻す" }),
    );
    fireEvent.click(screen.getByRole("button", { name: "やめる" }));
    expect(settings.value.nanogpt.resetCost).not.toHaveBeenCalled();
    expect(screen.queryByTestId("nanogpt-reset-cost-confirm")).toBeNull();
  });

  it("画像の枠を使い切ったら、リセットの時刻と文章は続けられることを伝える", () => {
    settings.value.nanogpt.usage = usage({
      daily_images: {
        used: 100,
        limit: 100,
        remaining: 0,
        reset_at: new Date(2026, 11, 8, 9, 0).getTime(),
      },
    });
    render(<ProviderStatusBar />);
    expect(
      screen.getByText(/今日の画像の枠を使い切りました（リセットは .*09:00）/),
    ).toBeTruthy();
    expect(screen.getByText(/文章の生成は続けられます/)).toBeTruthy();
  });

  it("残高からも支払うキーでは、枠を使い切ったあと残高から支払われると伝える", () => {
    settings.value.nanogpt.usage = usage({
      subscription_only: false,
      billing_mode: "subscription_then_paygo",
      daily_images: { used: 100, limit: 100, remaining: 0, reset_at: 1 },
    });
    render(<ProviderStatusBar />);
    expect(
      screen.getByText(/このあとの画像は残高から支払われます/),
    ).toBeTruthy();
  });

  it("API キーが無いとき・契約が有効でないときは理由を出す", () => {
    settings.value.nanogpt.usage = usage({
      configured: false,
      weekly_input_tokens: null,
      daily_images: null,
      fetched_at: null,
    });
    const { unmount } = render(<ProviderStatusBar />);
    expect(
      screen.getByText(/NANOGPT_API_KEY が設定されていません/),
    ).toBeTruthy();
    unmount();

    settings.value.nanogpt.usage = usage({ active: false, state: "expired" });
    render(<ProviderStatusBar />);
    expect(
      screen.getByText(/サブスクリプションが有効ではありません/),
    ).toBeTruthy();
  });

  it("まだ読めていないあいだは読み込み中と出す", () => {
    settings.value.nanogpt.usage = null;
    render(<ProviderStatusBar />);
    expect(screen.getByText("利用状況を読み込み中…")).toBeTruthy();
  });
  it("従量課金専用のキーでは、入力トークンの枠と参考額を出さず、画像の枠と請求額を出す", () => {
    // 文章は毎回残高から支払う。画像は、サブスクリプションの対象のモデルなら 1 日の枠を使う
    settings.value.nanogpt.usage = usage({
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
      weekly_input_tokens: {
        used: 60_000_000,
        limit: 60_000_000,
        remaining: 0,
        reset_at: 1,
      },
    });
    settings.value.nanogpt.chargedUsd = 0.34;
    render(<ProviderStatusBar />);

    expect(screen.queryByTestId("nanogpt-usage-tokens")).toBeNull();
    expect(screen.getByTestId("nanogpt-usage-images").textContent).toBe(
      "画像 残り 92 枚",
    );
    expect(screen.queryByTestId("nanogpt-usage-reference")).toBeNull();
    const charged = screen.getByTestId("nanogpt-usage-charged");
    expect(charged.textContent).toBe("請求 $0.34");
    expect(charged.title).toContain("従量課金のキー");
    // 入力トークンの枠は使わないので、尽きていても知らせない
    expect(screen.queryByText(/使い切/)).toBeNull();
  });

  it("従量課金専用のキーでサブスクリプションが有効でないときは、枠を出さない", () => {
    // 枠が無く、すべて残高から支払うので、契約が有効でなくても生成できる
    settings.value.nanogpt.usage = usage({
      billing_mode: "payg_only",
      subscription_only: false,
      payg_only: true,
      active: false,
      state: "inactive",
      daily_images: { used: 100, limit: 100, remaining: 0, reset_at: 1 },
    });
    settings.value.nanogpt.chargedUsd = 0.34;
    render(<ProviderStatusBar />);

    expect(screen.queryByTestId("nanogpt-usage-tokens")).toBeNull();
    expect(screen.queryByTestId("nanogpt-usage-images")).toBeNull();
    expect(screen.getByTestId("nanogpt-usage-charged").textContent).toBe(
      "請求 $0.34",
    );
    expect(
      screen.queryByText(/サブスクリプションが有効ではありません/),
    ).toBeNull();
    expect(screen.queryByText(/使い切/)).toBeNull();
  });
});
