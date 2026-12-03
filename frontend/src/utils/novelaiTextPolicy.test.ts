import { describe, expect, it } from "vitest";
import {
  isNovelaiTextModeBlocked,
  textGenerationNeedsClick,
} from "./novelaiTextPolicy";

describe("isNovelaiTextModeBlocked", () => {
  it("バックエンドが止めると判定したモードだけ止める", () => {
    const settings = { novelaiTextBlockedModes: ["salon", "memory"] };
    expect(isNovelaiTextModeBlocked(settings, "salon")).toBe(true);
    expect(isNovelaiTextModeBlocked(settings, "memory")).toBe(true);
    expect(isNovelaiTextModeBlocked(settings, "hakoniwa")).toBe(false);
  });
});

describe("textGenerationNeedsClick", () => {
  it("本文と補助の制限を別々に返す", () => {
    // 補助を別のプロバイダーへ移した構成: 本文だけが制限される
    const auxMoved = {
      novelaiMainTextLimited: true,
      novelaiAuxTextLimited: false,
    };
    expect(textGenerationNeedsClick(auxMoved, "main")).toBe(true);
    expect(textGenerationNeedsClick(auxMoved, "aux")).toBe(false);

    const novelaiOnly = {
      novelaiMainTextLimited: true,
      novelaiAuxTextLimited: true,
    };
    expect(textGenerationNeedsClick(novelaiOnly, "main")).toBe(true);
    expect(textGenerationNeedsClick(novelaiOnly, "aux")).toBe(true);
  });

  it("制限が無ければどちらも false", () => {
    const free = {
      novelaiMainTextLimited: false,
      novelaiAuxTextLimited: false,
    };
    expect(textGenerationNeedsClick(free, "main")).toBe(false);
    expect(textGenerationNeedsClick(free, "aux")).toBe(false);
  });
});
