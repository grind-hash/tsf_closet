import { describe, expect, it } from "vitest";
import {
  auxProviderUnblocks,
  isNovelaiTextModeBlocked,
  textGenerationNeedsClick,
} from "./novelaiTextPolicy";

describe("isNovelaiTextModeBlocked", () => {
  it("バックエンドが止めると判定したモードだけ止める", () => {
    const settings = { novelaiTextBlockedModes: ["salon", "memory"] };
    expect(isNovelaiTextModeBlocked(settings, "salon")).toBe(true);
    expect(isNovelaiTextModeBlocked(settings, "memory")).toBe(true);
    expect(isNovelaiTextModeBlocked(settings, "adventure")).toBe(false);
  });
});

describe("auxProviderUnblocks", () => {
  it("本文も何回も作るモードは、補助の送り先だけでは使えない", () => {
    expect(auxProviderUnblocks("adventure")).toBe(true);
    expect(auxProviderUnblocks("salon")).toBe(false);
    expect(auxProviderUnblocks("hakoniwa")).toBe(false);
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
