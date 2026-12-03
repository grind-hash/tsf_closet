import { describe, expect, it } from "vitest";
import {
  drawingNeedsClick,
  imageGenerationNeedsClick,
} from "./imageGenerationPolicy";

describe("imageGenerationNeedsClick", () => {
  it("NovelAI のときだけ 1 回の操作で 1 枚にする", () => {
    expect(
      imageGenerationNeedsClick({
        imageProvider: "novelai",
        novelaiAutoGeneration: false,
      }),
    ).toBe(true);
    expect(
      imageGenerationNeedsClick({
        imageProvider: "selfhost",
        novelaiAutoGeneration: false,
      }),
    ).toBe(false);
    expect(
      imageGenerationNeedsClick({
        imageProvider: "openrouter",
        novelaiAutoGeneration: false,
      }),
    ).toBe(false);
  });

  it("以前の動きを選んでいれば NovelAI でも自動の生成を許す", () => {
    expect(
      imageGenerationNeedsClick({
        imageProvider: "novelai",
        novelaiAutoGeneration: true,
      }),
    ).toBe(false);
  });
});

describe("drawingNeedsClick", () => {
  const base = {
    imageProvider: "selfhost",
    novelaiAutoGeneration: false,
    novelaiAuxTextLimited: false,
  };

  it("画像が NovelAI なら 1 枚ずつ描く", () => {
    expect(drawingNeedsClick({ ...base, imageProvider: "novelai" })).toBe(true);
  });

  it("画像が NovelAI 以外でも、タグづくりが NovelAI の文章の制限に当たれば 1 枚ずつ描く", () => {
    expect(drawingNeedsClick({ ...base, novelaiAuxTextLimited: true })).toBe(
      true,
    );
  });

  it("どちらにも当たらなければ続けて描ける", () => {
    expect(drawingNeedsClick(base)).toBe(false);
    expect(
      drawingNeedsClick({
        ...base,
        imageProvider: "novelai",
        novelaiAutoGeneration: true,
      }),
    ).toBe(false);
  });
});
