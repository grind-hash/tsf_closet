import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { HakoniwaMemoFusion } from "../../apis/hakoniwa";
import i18n from "../../i18n";
import HakoniwaMemoFusionStatus from "./HakoniwaMemoFusionStatus";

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

function setup(
  memoFusion: HakoniwaMemoFusion,
  { busy = null as string | null, residents = [] as unknown[] } = {},
) {
  const planMemoFusion = vi.fn();
  const applyMemoFusion = vi.fn();
  state.value = {
    world: { day: 5, residents, memo_fusion: memoFusion },
    busy,
    playbackQueue: [],
    planMemoFusion,
    applyMemoFusion,
  };
  return { planMemoFusion, applyMemoFusion };
}

const group = (
  overrides: Partial<HakoniwaMemoFusion["groups"][number]>,
): HakoniwaMemoFusion["groups"][number] => ({
  index: 0,
  names: ["アオイ", "レン"],
  note: "",
  resident_ids: ["aoi", "ren"],
  weights: {},
  status: "pending",
  reason: null,
  ...overrides,
});

describe("HakoniwaMemoFusionStatus", () => {
  it("まだ読み取っていないメモは、押したときだけ読み取る", () => {
    const { planMemoFusion } = setup({ planned: false, groups: [] });
    render(<HakoniwaMemoFusionStatus />);
    expect(screen.getByText(/まだ確かめていません/)).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "融合の記述を読み取る" }),
    );
    expect(planMemoFusion).toHaveBeenCalledWith();
  });

  it("読み取り中はスピナーつきの進行表示にする", () => {
    setup({ planned: false, groups: [] }, { busy: "memoFusion" });
    render(<HakoniwaMemoFusionStatus />);
    expect(screen.getByRole("status").textContent).toMatch(/確かめています/);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("融合が書かれていないメモでも、読み取り直せる", () => {
    const { planMemoFusion } = setup({ planned: true, groups: [] });
    render(<HakoniwaMemoFusionStatus />);
    expect(screen.getByText(/融合は書かれていません/)).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "融合の記述を読み取り直す" }),
    );
    expect(planMemoFusion).toHaveBeenCalledWith(true);
  });

  it("読み取った組は、押した組だけ融合させる。済んだ組と融合できない組は状態を出す", () => {
    const { applyMemoFusion } = setup(
      {
        planned: true,
        groups: [
          group({ index: 0, note: "昔から1人として暮らしている" }),
          group({
            index: 1,
            names: ["シオリ", "タマコ"],
            resident_ids: ["fusion_1"],
            status: "applied",
          }),
          group({
            index: 2,
            names: ["レン", "ユキ"],
            resident_ids: ["ren"],
            status: "invalid",
            reason: "member_missing",
          }),
        ],
      },
      {
        residents: [
          { id: "aoi", name: "アオイ", fusion: null },
          { id: "ren", name: "レン", fusion: null },
        ],
      },
    );
    render(<HakoniwaMemoFusionStatus />);

    const rows = screen.getAllByRole("listitem");
    expect(rows).toHaveLength(3);
    expect(within(rows[0]).getByText("アオイ ＋ レン")).toBeTruthy();
    expect(within(rows[0]).getByText(/昔から1人として/)).toBeTruthy();
    expect(within(rows[1]).getByText("融合済み")).toBeTruthy();
    expect(within(rows[1]).queryByRole("button")).toBeNull();
    expect(within(rows[2]).getByText(/この世界にいない住民/)).toBeTruthy();
    expect(within(rows[2]).queryByRole("button")).toBeNull();

    fireEvent.click(
      within(rows[0]).getByRole("button", { name: "融合させる" }),
    );
    expect(applyMemoFusion).toHaveBeenCalledWith(0);
  });

  it("融合している住民を含む組も、確認なしでそのまま融合させる", () => {
    const { applyMemoFusion } = setup(
      {
        planned: true,
        groups: [
          group({
            names: ["アオイ", "タマコ", "レン", "シオリ"],
            resident_ids: ["fusion_1", "shiori"],
          }),
        ],
      },
      {
        residents: [
          {
            id: "fusion_1",
            name: "タマコ",
            fusion: {
              sources: [
                {
                  id: "aoi",
                  name: "アオイ",
                  weight: 20,
                  fused_day: 1,
                  members: [],
                },
                {
                  id: "tamako",
                  name: "タマコ",
                  weight: 30,
                  fused_day: 1,
                  members: [],
                },
                {
                  id: "ren",
                  name: "レン",
                  weight: 50,
                  fused_day: 3,
                  members: [],
                },
              ],
            },
          },
          { id: "shiori", name: "シオリ", fusion: null },
        ],
      },
    );
    render(<HakoniwaMemoFusionStatus />);
    fireEvent.click(screen.getByRole("button", { name: "融合させる" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(applyMemoFusion).toHaveBeenCalledWith(0);
  });
});
