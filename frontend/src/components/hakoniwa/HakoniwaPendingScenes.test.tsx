import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import HakoniwaPendingScenes from "./HakoniwaPendingScenes";

const state = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/HakoniwaContext", () => ({
  useHakoniwa: () => state.value,
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function setup({
  confrontation = false,
  reactions = [] as Record<string, string>[],
  overrides = {} as Record<string, unknown>,
} = {}) {
  const watchConfrontation = vi.fn();
  const watchReaction = vi.fn();
  state.value = {
    world: {
      residents: [
        { id: "aoi", name: "アオイ" },
        { id: "ren", name: "レン" },
      ],
      dissonance: { confrontation_pending: confrontation },
      pending_reactions: reactions,
    },
    busy: null,
    playbackQueue: [],
    watchConfrontation,
    watchReaction,
    ...overrides,
  };
  return { watchConfrontation, watchReaction };
}

describe("HakoniwaPendingScenes", () => {
  it("見ていない場面が無ければ何も出さない", () => {
    setup();
    render(<HakoniwaPendingScenes />);
    expect(screen.queryByTestId("hakoniwa-pending")).toBeNull();
  });

  it("対面を待っている世界では、気づきはじめたことと「対面を見る」を出す", () => {
    const { watchConfrontation } = setup({ confrontation: true });
    render(<HakoniwaPendingScenes />);
    expect(
      screen.getByText("住民たちが世界の違和感に気づきはじめています。"),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "対面を見る" }));
    expect(watchConfrontation).toHaveBeenCalledTimes(1);
  });

  it("変身・改変ごとに「反応を見る」を出し、押した反応だけを作る", () => {
    const { watchReaction } = setup({
      reactions: [
        { id: "r1", resident_id: "aoi", kind: "transform", change_text: "猫" },
        { id: "r2", resident_id: "ren", kind: "reality", change_text: "執事" },
      ],
    });
    render(<HakoniwaPendingScenes />);
    expect(screen.getByText(/アオイが変身しました/)).toBeTruthy();
    expect(screen.getByText(/レンの姿が書き換わりました/)).toBeTruthy();
    expect(screen.getByText(/1日進めると/)).toBeTruthy();
    const buttons = screen.getAllByRole("button", { name: "反応を見る" });
    expect(buttons).toHaveLength(2);
    fireEvent.click(buttons[1]);
    expect(watchReaction).toHaveBeenCalledTimes(1);
    expect(watchReaction).toHaveBeenCalledWith("r2");
  });

  it("ほかの処理や出来事の再生の間は押せない", () => {
    setup({
      confrontation: true,
      reactions: [
        { id: "r1", resident_id: "aoi", kind: "transform", change_text: "猫" },
      ],
      overrides: { playbackQueue: [{ id: "e1" }] },
    });
    render(<HakoniwaPendingScenes />);
    for (const button of screen.getAllByRole("button")) {
      expect((button as HTMLButtonElement).disabled).toBe(true);
    }
  });

  it("作っている間は、進行中と分かる表示にする", () => {
    setup({ confrontation: true, overrides: { busy: "confrontation" } });
    render(<HakoniwaPendingScenes />);
    const button = screen.getByRole("button", {
      name: "対面の場面を書いています…",
    }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(button.querySelector(".hakoniwa-spinner")).toBeTruthy();
  });
});
