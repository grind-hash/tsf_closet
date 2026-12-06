import { describe, expect, it } from "vitest";
import type { HakoniwaResident } from "../../apis/hakoniwa";
import { fusionOutcome, fusionShares, splitPercent } from "./fusionCast";

function resident(
  id: string,
  name: string,
  sources: {
    id: string;
    name: string;
    weight: number;
    fused_day: number;
  }[] = [],
): HakoniwaResident {
  return {
    id,
    name,
    fusion:
      sources.length > 0
        ? {
            sources: sources.map((source) => ({ ...source, avatar_url: null })),
            lost: [],
          }
        : null,
  } as unknown as HakoniwaResident;
}

describe("splitPercent", () => {
  // バックエンド(hakoniwa_fusion.normalize_weights)のテストと同じ値になること
  it("均等に分けて余りは並びの先から足し、合計を 100 にする", () => {
    expect(splitPercent([1, 1, 1])).toEqual([34, 33, 33]);
  });

  it("比を合計 100 に直す", () => {
    expect(splitPercent([30, 10])).toEqual([75, 25]);
  });

  it("どれも 0 なら均等にする", () => {
    expect(splitPercent([0, 0])).toEqual([50, 50]);
  });

  it("小さい比も 1 を下回らない", () => {
    const shares = splitPercent([100, 100, 1]);
    expect(shares[2]).toBeGreaterThanOrEqual(1);
    expect(shares.reduce((sum, value) => sum + value, 0)).toBe(100);
  });
});

describe("fusionShares", () => {
  it("割合を指定しなければ均等", () => {
    expect(fusionShares(["a", "b"], null)).toEqual({ a: 50, b: 50 });
  });

  it("触っていない住民は既定の値として合計 100 に直す", () => {
    expect(fusionShares(["a", "b"], { a: 100 })).toEqual({ a: 67, b: 33 });
  });
});

describe("fusionOutcome", () => {
  const aoi = resident("aoi", "アオイ");
  const ren = resident("ren", "レン");
  const shiori = resident("shiori", "シオリ");

  it("名前は割合が最大の住民から。同じ割合なら中心の住民", () => {
    expect(fusionOutcome([aoi, ren], { aoi: 50, ren: 50 }, 2).name).toBe(
      "アオイ",
    );
    expect(fusionOutcome([aoi, ren], { aoi: 30, ren: 70 }, 2).name).toBe(
      "レン",
    );
  });

  it("ふつうの住民どうしなら、今日の姿として全員が残る", () => {
    const outcome = fusionOutcome(
      [aoi, ren, shiori],
      { aoi: 34, ren: 33, shiori: 33 },
      4,
    );
    expect(outcome.lost).toEqual([]);
    expect(outcome.kept.map((item) => [item.id, item.weight])).toEqual([
      ["aoi", 34],
      ["ren", 33],
      ["shiori", 33],
    ]);
    expect(outcome.kept.every((item) => item.fusedDay === 4)).toBe(true);
  });

  it("融合している住民は元の住民へ開き、上限を超えたら古い順(同じ日は割合の小さい順)に失う", () => {
    const fused = resident("fusion_2", "タマコ", [
      { id: "aoi", name: "アオイ", weight: 20, fused_day: 1 },
      { id: "tamako", name: "タマコ", weight: 30, fused_day: 1 },
      { id: "ren", name: "レン", weight: 50, fused_day: 3 },
    ]);
    const outcome = fusionOutcome(
      [fused, shiori],
      { fusion_2: 50, shiori: 50 },
      5,
    );
    expect(outcome.name).toBe("タマコ");
    expect(outcome.lost.map((item) => item.name)).toEqual(["アオイ"]);
    expect(
      outcome.kept.map((item) => [item.id, item.weight, item.fusedDay]),
    ).toEqual([
      ["tamako", 17, 1],
      ["ren", 28, 3],
      ["shiori", 55, 5],
    ]);
  });
});
