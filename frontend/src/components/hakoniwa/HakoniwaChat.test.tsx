import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import HakoniwaChat from "./HakoniwaChat";

const state = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/HakoniwaContext", () => ({
  useHakoniwa: () => state.value,
}));
vi.mock("../../hooks/useTransparentImages", () => ({
  useTransparentImages: () => ({}),
}));
vi.mock("../favoritePrompts/FavoritePromptButtons", () => ({
  FavoritePromptInsertButton: () => null,
}));
vi.mock("./HakoniwaErrorBanner", () => ({ default: () => null }));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function setup({
  reactions = [] as Record<string, string>[],
  busy = null as string | null,
} = {}) {
  const watchReaction = vi.fn();
  state.value = {
    world: {
      player_name: "",
      residents: [
        {
          id: "aoi",
          name: "アオイ",
          current_area: "living",
          display_avatar_url: null,
        },
      ],
      areas: [],
      pending_reactions: reactions,
    },
    chatResidentId: "aoi",
    chatHistory: [
      { role: "player", text: "猫耳を付けて" },
      { role: "system", text: "アオイは猫耳の姿になった。" },
    ],
    closeChat: vi.fn(),
    sendChat: vi.fn(),
    watchReaction,
    busy,
  };
  return watchReaction;
}

const transform = {
  id: "r1",
  resident_id: "aoi",
  kind: "transform",
  change_text: "猫耳",
};

describe("HakoniwaChat: 変身のあとの反応", () => {
  it("この住民の反応が残っていれば「反応を見る」を出し、押したときに作る", () => {
    const watchReaction = setup({ reactions: [transform] });
    render(<HakoniwaChat />);
    fireEvent.click(screen.getByRole("button", { name: "反応を見る" }));
    expect(watchReaction).toHaveBeenCalledWith("r1");
  });

  it("ほかの住民の反応や、残っていないときは出さない", () => {
    setup({ reactions: [{ ...transform, resident_id: "ren" }] });
    render(<HakoniwaChat />);
    expect(screen.queryByRole("button", { name: "反応を見る" })).toBeNull();
  });

  it("作っている間は進行中の表示にして押せなくする", () => {
    setup({ reactions: [transform], busy: "reaction" });
    render(<HakoniwaChat />);
    const button = screen.getByRole("button", {
      name: "反応を書いています…",
    }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });
});
