import { describe, expect, it } from "vitest";
import { imageGenerationNeedsClick } from "./imageGenerationPolicy";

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

  it("以前の描き方を選んでいれば NovelAI でも自動の生成を許す", () => {
    expect(
      imageGenerationNeedsClick({
        imageProvider: "novelai",
        novelaiAutoGeneration: true,
      }),
    ).toBe(false);
  });
});
