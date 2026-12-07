import { describe, expect, it } from "vitest";
import { estimateAdventureImageMax } from "./adventureImageEstimate";

const base = {
  preset: "infiltration" as const,
  enableCompositeScene: true,
  drawPortrait: true,
  drawPartner: true,
  companionMode: false,
};

describe("estimateAdventureImageMax", () => {
  it("通常の手番は立ち絵と合成シーンを数える", () => {
    expect(estimateAdventureImageMax({ ...base, kind: "turn" })).toBe(2);
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "turn",
        enableCompositeScene: false,
      }),
    ).toBe(1);
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "turn",
        enableCompositeScene: false,
        drawPortrait: false,
      }),
    ).toBe(0);
  });

  it("romance の手番は攻略対象の立ち絵と背景も数える", () => {
    expect(
      estimateAdventureImageMax({ ...base, kind: "turn", preset: "romance" }),
    ).toBe(4);
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "turn",
        preset: "romance",
        drawPartner: false,
      }),
    ).toBe(3);
  });

  it("対面会話モードは主人公の立ち絵と合成シーンを数えない", () => {
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "turn",
        preset: "romance",
        companionMode: true,
      }),
    ).toBe(2);
    // romance 以外では対面会話モードは効かない
    expect(
      estimateAdventureImageMax({ ...base, kind: "turn", companionMode: true }),
    ).toBe(2);
  });

  it("開幕は設定に関わらず背景と立ち絵を数える", () => {
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "opening",
        drawPortrait: false,
        drawPartner: false,
      }),
    ).toBe(3);
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "opening",
        preset: "romance",
      }),
    ).toBe(4);
    expect(
      estimateAdventureImageMax({
        ...base,
        kind: "opening",
        preset: "romance",
        companionMode: true,
      }),
    ).toBe(3);
  });
});
