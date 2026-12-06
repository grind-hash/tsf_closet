import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { UseAdventureBgmResult } from "../../hooks/useAdventureBgm";
import i18n from "../../i18n";
import HakoniwaAdv from "./HakoniwaAdv";

const state = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/HakoniwaContext", () => ({
  useHakoniwa: () => state.value,
}));
vi.mock("../../hooks/useTransparentImages", () => ({
  useTransparentImages: () => ({}),
}));
vi.mock("./HakoniwaBgmControl", () => ({ default: () => null }));
vi.mock("../favoritePrompts/FavoritePromptButtons", () => ({
  FavoritePromptInsertButton: () => null,
}));
vi.mock("./HakoniwaErrorBanner", () => ({ default: () => null }));

const bgm = {} as UseAdventureBgmResult;

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function setup({
  auxTextOnClick = true,
  event = {} as Record<string, unknown>,
} = {}) {
  const changeLooksAfterEvent = vi.fn();
  const continueEvent = vi.fn();
  state.value = {
    world: {
      day: 3,
      player_name: "",
      residents: [{ id: "aoi", name: "アオイ", display_avatar_url: null }],
      areas: [],
      locations: [],
      events: [
        {
          id: "e1",
          day: 3,
          title: "庭の散歩",
          narration: "二人は庭を歩いた。",
          lines: [],
          participants: ["aoi"],
          area: "garden",
          kind: "directed",
          ...event,
        },
      ],
    },
    advEventId: "e1",
    closeAdv: vi.fn(),
    generateSceneImage: vi.fn(),
    continueEvent,
    changeLooksAfterEvent,
    auxTextOnClick,
    busy: null,
    eventProgress: null,
    clearError: vi.fn(),
  };
  return { changeLooksAfterEvent, continueEvent };
}

const laterButton = () =>
  screen.queryByRole("button", { name: "立ち絵も変える" });

/** 「続きを指示」は窓の右上と、最後の幕の下の両方にある */
const openComposer = () =>
  fireEvent.click(screen.getAllByRole("button", { name: "続きを指示" })[0]);

describe("HakoniwaAdv: あとから押す生成", () => {
  it("指示した今日の出来事には「立ち絵も変える」を出し、押したときに姿の変化を決める", () => {
    const { changeLooksAfterEvent } = setup();
    render(<HakoniwaAdv bgm={bgm} />);
    const button = laterButton();
    expect(button).toBeTruthy();
    if (button) fireEvent.click(button);
    expect(changeLooksAfterEvent).toHaveBeenCalledWith("e1");
  });

  it("姿の変化を決めたあと・続きの場面・毎日の出来事・前の日の出来事には出さない", () => {
    for (const event of [
      { looks_planned: true },
      { continues: "e0" },
      { kind: null },
      { day: 2 },
    ]) {
      setup({ event });
      render(<HakoniwaAdv bgm={bgm} />);
      expect(laterButton()).toBeNull();
      cleanup();
    }
  });

  it("制限の無い構成では出さない(出来事の指示と一緒に済んでいる)", () => {
    setup({ auxTextOnClick: false });
    render(<HakoniwaAdv bgm={bgm} />);
    expect(laterButton()).toBeNull();
  });

  it("続きの指示では、場面の絵の切り替えを残したまま案内を出し、オンでも絵なしで続きを書く", () => {
    const { continueEvent } = setup({
      event: { scene_image_url: "/media/scene.png" },
    });
    render(<HakoniwaAdv bgm={bgm} />);
    openComposer();
    // 絵のある場面なので、切り替えは最初からオン
    expect((screen.getByRole("checkbox") as HTMLInputElement).checked).toBe(
      true,
    );
    expect(screen.getByText(/続きの場面の絵は同時には描きません/)).toBeTruthy();
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "そのまま夜まで過ごす" },
    });
    fireEvent.click(screen.getByRole("button", { name: "続きを生成" }));
    expect(continueEvent).toHaveBeenCalledWith(
      "e1",
      "そのまま夜まで過ごす",
      false,
    );
  });

  it("制限の無い構成の続きの指示は、絵のある場面なら絵つきで続ける", () => {
    const { continueEvent } = setup({
      auxTextOnClick: false,
      event: { scene_image_url: "/media/scene.png" },
    });
    render(<HakoniwaAdv bgm={bgm} />);
    openComposer();
    expect(screen.getByRole("checkbox")).toBeTruthy();
    expect(screen.queryByText(/続きの場面の絵は同時には描きません/)).toBeNull();
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "そのまま夜まで過ごす" },
    });
    fireEvent.click(screen.getByRole("button", { name: "続きを生成" }));
    expect(continueEvent).toHaveBeenCalledWith(
      "e1",
      "そのまま夜まで過ごす",
      true,
    );
  });
});
