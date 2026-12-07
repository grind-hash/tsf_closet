import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptUsage } from "../../apis/nanogpt";
import i18n from "../../i18n";
import NanoGptUsageBar from "./NanoGptUsageBar";

const settings = vi.hoisted(() => ({
  value: {
    state: { nanogptInUse: true, nanogptImageInUse: true },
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

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.value = {
    state: { nanogptInUse: true, nanogptImageInUse: true },
    nanogpt: {
      usage: usage(),
      referenceUsd: 0.12,
      chargedUsd: 0,
      resetCost: vi.fn(),
    },
  };
});

afterEach(cleanup);

describe("NanoGptUsageBar", () => {
  it("今週の入力トークン・画像の残り・料金を出す", () => {
    render(<NanoGptUsageBar />);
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
    settings.value.state.nanogptImageInUse = false;
    settings.value.nanogpt.usage = usage({
      daily_images: {
        used: 100,
        limit: 100,
        remaining: 0,
        reset_at: new Date(2026, 11, 8, 9, 0).getTime(),
      },
    });
    render(<NanoGptUsageBar />);
    expect(screen.getByTestId("nanogpt-usage-tokens").textContent).toBe(
      "入力 10.5K / 60M（今週）",
    );
    expect(screen.queryByTestId("nanogpt-usage-images")).toBeNull();
    expect(screen.queryByText(/今日の画像の枠を使い切りました/)).toBeNull();
  });

  it("NanoGPT を使わない構成では出さない", () => {
    settings.value.state.nanogptInUse = false;
    render(<NanoGptUsageBar />);
    expect(screen.queryByTestId("nanogpt-usage")).toBeNull();
  });

  it("料金の表示を 0 に戻す前に確かめ、「0 に戻す」で戻す", () => {
    render(<NanoGptUsageBar />);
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
    expect(screen.getByTestId("nanogpt-usage").contains(dialog)).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "0 に戻す" }));
    expect(settings.value.nanogpt.resetCost).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("nanogpt-reset-cost-confirm")).toBeNull();
  });

  it("確認で「やめる」を選ぶと、料金の表示は戻さない", () => {
    render(<NanoGptUsageBar />);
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
    render(<NanoGptUsageBar />);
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
    render(<NanoGptUsageBar />);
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
    const { unmount } = render(<NanoGptUsageBar />);
    expect(
      screen.getByText(/NANOGPT_API_KEY が設定されていません/),
    ).toBeTruthy();
    unmount();

    settings.value.nanogpt.usage = usage({ active: false, state: "expired" });
    render(<NanoGptUsageBar />);
    expect(
      screen.getByText(/サブスクリプションが有効ではありません/),
    ).toBeTruthy();
  });

  it("まだ読めていないあいだは読み込み中と出す", () => {
    settings.value.nanogpt.usage = null;
    render(<NanoGptUsageBar />);
    expect(screen.getByText("利用状況を読み込み中…")).toBeTruthy();
  });
});
