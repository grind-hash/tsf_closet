import { describe, expect, it } from "vitest";
import type { HakoniwaResident } from "../../apis/hakoniwa";
import {
  fusionMainMember,
  fusionOriginalNames,
  fusionShares,
  headCount,
  isStackedFusion,
  splitPercent,
} from "./fusionCast";

/** sources: 控えている住民の id → その住民が融合した住民なら、中にいる元の住民の名前 */
function resident(
  id: string,
  name: string,
  sources: Record<string, string[]> = {},
): HakoniwaResident {
  const sourceIds = Object.keys(sources);
  return {
    id,
    name,
    fusion:
      sourceIds.length > 0
        ? {
            sources: sourceIds.map((sourceId) => ({
              id: sourceId,
              name: sourceId,
              weight: Math.floor(100 / sourceIds.length),
              fused_day: 1,
              avatar_url: null,
              members: sources[sourceId],
            })),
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

describe("fusionMainMember", () => {
  const aoi = resident("aoi", "アオイ");
  const ren = resident("ren", "レン");

  it("名前は割合が最大の住民から。同じ割合なら中心の住民", () => {
    expect(fusionMainMember([aoi, ren], { aoi: 50, ren: 50 }).name).toBe(
      "アオイ",
    );
    expect(fusionMainMember([aoi, ren], { aoi: 30, ren: 70 }).name).toBe(
      "レン",
    );
  });
});

describe("fusionOriginalNames", () => {
  it("重ねた融合は、控えている融合した住民の中まで開く", () => {
    const stacked = resident("fusion_2", "タマコ", {
      fusion_1: ["アオイ", "タマコ"],
      ren: [],
    });
    const flat = resident("fusion_1", "タマコ", { aoi: [], tamako: [] });

    expect(stacked.fusion && fusionOriginalNames(stacked.fusion)).toEqual([
      "アオイ",
      "タマコ",
      "ren",
    ]);
    expect(stacked.fusion && isStackedFusion(stacked.fusion)).toBe(true);
    expect(flat.fusion && fusionOriginalNames(flat.fusion)).toEqual([
      "aoi",
      "tamako",
    ]);
    expect(flat.fusion && isStackedFusion(flat.fusion)).toBe(false);
  });
});

describe("headCount", () => {
  it("融合した住民は、中にいる元の住民の人数で数える", () => {
    expect(
      headCount([
        resident("fusion_2", "タマコ", {
          fusion_1: ["アオイ", "タマコ", "シオリ"],
          ren: [],
        }),
        resident("ritsu", "リツ"),
      ]),
    ).toBe(5);
    expect(
      headCount([resident("fusion_1", "タマコ", { aoi: [], tamako: [] })]),
    ).toBe(2);
  });

  it("融合していなければ住民の数と同じ", () => {
    expect(
      headCount([resident("aoi", "アオイ"), resident("ren", "レン")]),
    ).toBe(2);
  });
});
