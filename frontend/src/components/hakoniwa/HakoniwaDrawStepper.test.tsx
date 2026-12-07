import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import HakoniwaDrawStepper from "./HakoniwaDrawStepper";

const state = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

const settings = vi.hoisted(() => ({
  value: {
    imageProvider: "novelai",
    novelaiAutoGeneration: false,
    novelaiAuxTextLimited: false,
  },
}));

vi.mock("../../contexts/HakoniwaContext", () => ({
  useHakoniwa: () => state.value,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: settings.value }),
}));

afterEach(cleanup);

function setup(overrides: Record<string, unknown> = {}) {
  const drawNext = vi.fn();
  const closeDrawQueue = vi.fn();
  state.value = {
    drawQueue: {
      worldId: "w1",
      jobs: [
        { label: "ユイ（いつもの姿）", run: vi.fn() },
        { label: "ユイ（ドレス姿）", run: vi.fn() },
      ],
      done: 1,
      total: 3,
    },
    drawingNext: false,
    drawNext,
    closeDrawQueue,
    opening: null,
    ...overrides,
  };
  return { drawNext, closeDrawQueue };
}

describe("HakoniwaDrawStepper", () => {
  it("次に描く絵と残りの枚数を出し、描くを押すと 1 件だけ描く", async () => {
    await i18n.changeLanguage("ja");
    const { drawNext, closeDrawQueue } = setup();
    render(<HakoniwaDrawStepper />);
    expect(screen.getByText(/次に描く: ユイ（いつもの姿）/)).toBeTruthy();
    expect(screen.getByText(/1 \/ 3 枚/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "描く（残り2枚）" }));
    expect(drawNext).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "描かずに閉じる" }));
    expect(closeDrawQueue).toHaveBeenCalledTimes(1);
  });

  it("1 枚ずつにしている理由を、構成に合わせて伝える", async () => {
    await i18n.changeLanguage("ja");
    setup();
    const { unmount } = render(<HakoniwaDrawStepper />);
    expect(screen.getByText(/^NovelAI を使っているので/)).toBeTruthy();
    unmount();

    // NanoGPT では、まとめて生成する前の確認をやめたときにここへ回る
    settings.value = { ...settings.value, imageProvider: "nanogpt" };
    setup();
    render(<HakoniwaDrawStepper />);
    expect(screen.getByText(/^まとめての生成をやめたので/)).toBeTruthy();
    settings.value = { ...settings.value, imageProvider: "novelai" };
  });

  it("開幕の演出中と、積んだ絵が無いときは出さない", () => {
    setup({ opening: { worldId: "w1" } });
    const { rerender } = render(<HakoniwaDrawStepper />);
    expect(screen.queryByTestId("hakoniwa-draw-stepper")).toBeNull();
    setup({ drawQueue: null });
    rerender(<HakoniwaDrawStepper />);
    expect(screen.queryByTestId("hakoniwa-draw-stepper")).toBeNull();
  });

  it("描いている間は両方のボタンを押せない", () => {
    setup({ drawingNext: true });
    render(<HakoniwaDrawStepper />);
    expect(
      (
        screen.getByRole("button", {
          name: "描いています…",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    expect(
      (
        screen.getByRole("button", {
          name: "描かずに閉じる",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
  });
});
