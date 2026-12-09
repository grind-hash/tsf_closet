import { cleanup, render, screen, within } from "@testing-library/react";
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

  it("キーが未設定のあいだは、キーの準備の手順だけを出す", () => {
    settings.value.state.nanogptConfigured = false;
    render(<NanoGptStatusItem />);

    expect(screen.getByTestId("nanogpt-settings-status").textContent).toContain(
      "API キーが未設定です",
    );
    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
    expect(document.querySelector("code")?.textContent).toBe(
      "NANOGPT_API_KEY=",
    );
  });

  it("絵を NovelAI で描かない構成には、切り替えの手順を出さない", () => {
    settings.value.state.imageProvider = "openrouter";
    render(<NanoGptStatusItem />);

    expect(screen.queryByTestId("nanogpt-settings-combined")).toBeNull();
  });
});
