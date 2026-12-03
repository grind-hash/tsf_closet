import { describe, expect, it } from "vitest";
import { estimateAdventureAnlas } from "./adventureAnlasEstimate";

describe("estimateAdventureAnlas", () => {
  it("estimates a romance turn with composite scene as 10-15", () => {
    expect(
      estimateAdventureAnlas({
        kind: "turn",
        preset: "romance",
        enableCompositeScene: true,
      }),
    ).toEqual({ min: 10, max: 15 });
  });

  it("estimates a romance turn without composite scene as 10", () => {
    expect(
      estimateAdventureAnlas({
        kind: "turn",
        preset: "romance",
        enableCompositeScene: false,
      }),
    ).toEqual({ min: 10, max: 10 });
  });

  it("estimates a romance start with composite scene as 15-20", () => {
    expect(
      estimateAdventureAnlas({
        kind: "start",
        preset: "romance",
        enableCompositeScene: true,
      }),
    ).toEqual({ min: 15, max: 20 });
  });

  it("estimates a romance start without composite scene as 10", () => {
    expect(
      estimateAdventureAnlas({
        kind: "start",
        preset: "romance",
        enableCompositeScene: false,
      }),
    ).toEqual({ min: 10, max: 10 });
  });

  it("estimates a non-romance start with composite scene as 10", () => {
    expect(
      estimateAdventureAnlas({
        kind: "start",
        preset: "infiltration",
        enableCompositeScene: true,
      }),
    ).toEqual({ min: 10, max: 10 });
  });

  it("estimates a non-romance start without composite scene as 5", () => {
    expect(
      estimateAdventureAnlas({
        kind: "start",
        preset: "infiltration",
        enableCompositeScene: false,
      }),
    ).toEqual({ min: 5, max: 5 });
  });

  it("estimates one drawn image by its step", () => {
    const draw = (
      step: "background" | "portrait" | "partner" | "composite",
      preset: "romance" | "escape" = "romance",
    ) =>
      estimateAdventureAnlas({
        kind: "draw",
        preset,
        enableCompositeScene: true,
        step,
      });
    expect(draw("background")).toEqual({ min: 0, max: 0 });
    expect(draw("portrait")).toEqual({ min: 5, max: 5 });
    expect(draw("partner")).toEqual({ min: 5, max: 5 });
    expect(draw("composite")).toEqual({ min: 5, max: 10 });
    expect(draw("composite", "escape")).toEqual({ min: 5, max: 5 });
  });

  it("covers every candidate while the first image is undecided", () => {
    const undecided = (preset: "romance" | "escape", composite: boolean) =>
      estimateAdventureAnlas({
        kind: "draw",
        preset,
        enableCompositeScene: composite,
        step: "background",
        stepUndecided: true,
      });
    expect(undecided("romance", true)).toEqual({ min: 0, max: 10 });
    expect(undecided("romance", false)).toEqual({ min: 0, max: 5 });
    expect(undecided("escape", true)).toEqual({ min: 0, max: 5 });
  });
});
