import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import NanoGptBatchQuota from "./NanoGptBatchQuota";

const settings = vi.hoisted(() => ({
  value: {
    state: { imageProvider: "nanogpt" },
    nanogpt: {
      usage: null as unknown,
      refresh: vi.fn(async () => {}),
    },
  },
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

function usage(remaining: number, subscriptionOnly = true) {
  return {
    daily_images: {
      used: 100 - remaining,
      limit: 100,
      remaining,
      reset_at: 1,
    },
    subscription_only: subscriptionOnly,
  };
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.value = {
    state: { imageProvider: "nanogpt" },
    nanogpt: { usage: usage(92), refresh: vi.fn(async () => {}) },
  };
});

afterEach(cleanup);

describe("NanoGptBatchQuota", () => {
  it("今日の残りを出し、開いた時点の利用状況を読み直す", () => {
    render(<NanoGptBatchQuota count={3} />);
    expect(screen.getByTestId("nanogpt-batch-quota").textContent).toBe(
      "今日の残りは 92 枚です。",
    );
    expect(settings.value.nanogpt.refresh).toHaveBeenCalledTimes(1);
    expect(settings.value.nanogpt.refresh).toHaveBeenCalledWith(true);
    expect(screen.queryByText(/今日の残りを超えるため/)).toBeNull();
  });

  it("枚数が残りを超えるときは注意を出す", () => {
    settings.value.nanogpt.usage = usage(2);
    const { unmount } = render(<NanoGptBatchQuota count={3} />);
    expect(
      screen.getByText(/今日の残りを超えるため、途中から生成できなくなります/),
    ).toBeTruthy();
    unmount();

    settings.value.nanogpt.usage = usage(2, false);
    render(<NanoGptBatchQuota count={3} />);
    expect(screen.getByText(/超えた分は残高から支払われます/)).toBeTruthy();
  });

  it("サブスクリプションの対象外の画像モデルでは、残りの代わりに残高から支払うことを出す", () => {
    settings.value.nanogpt.usage = {
      ...usage(0, false),
      image_model_included: false,
    };
    render(<NanoGptBatchQuota count={3} />);
    expect(screen.getByTestId("nanogpt-batch-quota").textContent).toBe(
      "選んでいる画像モデルの絵は、今日の画像の枠を使わず、1 枚ごとに NanoGPT の残高から支払われます。",
    );
    expect(screen.queryByText(/今日の残り/)).toBeNull();
  });

  it("従量課金専用のキーでも、対象の画像モデルなら今日の残りを出す", () => {
    settings.value.nanogpt.usage = {
      ...usage(92, false),
      active: true,
      payg_only: true,
      image_model_included: true,
    };
    const { unmount } = render(<NanoGptBatchQuota count={3} />);
    expect(screen.getByTestId("nanogpt-batch-quota").textContent).toBe(
      "今日の残りは 92 枚です。",
    );
    unmount();

    // サブスクリプションが有効でなければ枠が無いので、残高から支払う
    settings.value.nanogpt.usage = {
      ...usage(92, false),
      active: false,
      payg_only: true,
      image_model_included: true,
    };
    render(<NanoGptBatchQuota count={3} />);
    expect(screen.getByTestId("nanogpt-batch-quota").textContent).toContain(
      "1 枚ごとに NanoGPT の残高から支払われます",
    );
  });

  it("画像が NanoGPT 以外のときは何も出さず、利用状況も読まない", () => {
    settings.value.state.imageProvider = "novelai";
    const { container } = render(<NanoGptBatchQuota count={3} />);
    expect(container.textContent).toBe("");
    expect(settings.value.nanogpt.refresh).not.toHaveBeenCalled();
  });

  it("残りが読めていないときは何も出さない", () => {
    settings.value.nanogpt.usage = null;
    const { container } = render(<NanoGptBatchQuota count={3} />);
    expect(container.textContent).toBe("");
  });
});
