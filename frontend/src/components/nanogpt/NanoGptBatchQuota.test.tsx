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
