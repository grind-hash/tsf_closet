import { describe, expect, it } from "vitest";
import {
  groupProviderRoles,
  novelaiSectionNoteKey,
  resolveProviderSummary,
} from "./providerSummary";

type SummaryInput = Parameters<typeof resolveProviderSummary>[0];

function makeState(overrides: Partial<SummaryInput> = {}): SummaryInput {
  return {
    textProvider: "novelai",
    imageProvider: "novelai",
    userSettingsLoaded: true,
    novelaiTextInUse: true,
    nanogptTextInUse: false,
    auxTextProvider: "default",
    auxTextProviderOptions: [],
    ...overrides,
  };
}

describe("resolveProviderSummary", () => {
  it("サーバーの値を読み終えるまでは null", () => {
    expect(
      resolveProviderSummary(makeState({ userSettingsLoaded: false })),
    ).toBeNull();
    expect(
      resolveProviderSummary(makeState({ textProvider: null })),
    ).toBeNull();
  });

  it("NovelAI だけの構成", () => {
    expect(resolveProviderSummary(makeState())).toEqual({
      text: "novelai",
      aux: null,
      image: "novelai",
    });
  });

  it("文章を NanoGPT で作り、絵だけ NovelAI で描く構成", () => {
    const summary = resolveProviderSummary(
      makeState({
        textProvider: "nanogpt",
        novelaiTextInUse: false,
        nanogptTextInUse: true,
        // 設定で送り先を選んでいても、この構成では補助も NanoGPT で行う
        auxTextProvider: "openrouter",
        auxTextProviderOptions: ["openrouter", "nanogpt"],
      }),
    );
    expect(summary).toEqual({ text: "nanogpt", aux: null, image: "novelai" });
  });

  it("NanoGPT だけの構成", () => {
    expect(
      resolveProviderSummary(
        makeState({
          textProvider: "nanogpt",
          imageProvider: "nanogpt",
          novelaiTextInUse: false,
          nanogptTextInUse: true,
        }),
      ),
    ).toEqual({ text: "nanogpt", aux: null, image: "nanogpt" });
  });

  it("補助の送り先は、選んでいて準備が済んでいるときだけ出す", () => {
    expect(
      resolveProviderSummary(
        makeState({
          auxTextProvider: "nanogpt",
          auxTextProviderOptions: ["nanogpt"],
        }),
      )?.aux,
    ).toBe("nanogpt");
    // 準備が済んでいない送り先は、選んでいても NovelAI で行う
    expect(
      resolveProviderSummary(
        makeState({ auxTextProvider: "lmstudio", auxTextProviderOptions: [] }),
      )?.aux,
    ).toBeNull();
  });

  it("NovelAI へ向かう文章生成が無い構成では、補助の送り先を出さない", () => {
    expect(
      resolveProviderSummary(
        makeState({
          textProvider: "openrouter",
          imageProvider: "openrouter",
          novelaiTextInUse: false,
          auxTextProvider: "lmstudio",
          auxTextProviderOptions: ["lmstudio"],
        }),
      )?.aux,
    ).toBeNull();
  });

  it("補助の送り先が文章のプロバイダーと同じなら、補助としては出さない", () => {
    // 絵が NovelAI で文章が OpenRouter の構成(絵のタグづくりが NovelAI の文章へ向かう)
    expect(
      resolveProviderSummary(
        makeState({
          textProvider: "openrouter",
          auxTextProvider: "openrouter",
          auxTextProviderOptions: ["openrouter"],
        }),
      ),
    ).toEqual({ text: "openrouter", aux: null, image: "novelai" });
  });
});

describe("groupProviderRoles", () => {
  it("文章と絵が同じプロバイダーなら 1 つにまとめる", () => {
    expect(
      groupProviderRoles({ text: "novelai", aux: null, image: "novelai" }),
    ).toEqual([{ provider: "novelai", roles: ["text", "image"] }]);
  });

  it("文章と絵が別のプロバイダーなら、文章・絵の順に分ける", () => {
    expect(
      groupProviderRoles({ text: "nanogpt", aux: null, image: "novelai" }),
    ).toEqual([
      { provider: "nanogpt", roles: ["text"] },
      { provider: "novelai", roles: ["image"] },
    ]);
  });

  it("補助だけ別の送り先なら、文章と絵のあとに補助を出す", () => {
    expect(
      groupProviderRoles({ text: "novelai", aux: "nanogpt", image: "novelai" }),
    ).toEqual([
      { provider: "novelai", roles: ["text", "image"] },
      { provider: "nanogpt", roles: ["aux"] },
    ]);
  });

  it("補助の送り先が絵と同じプロバイダーなら、そこへまとめる", () => {
    expect(
      groupProviderRoles({ text: "novelai", aux: "nanogpt", image: "nanogpt" }),
    ).toEqual([
      { provider: "novelai", roles: ["text"] },
      { provider: "nanogpt", roles: ["aux", "image"] },
    ]);
  });
});

describe("novelaiSectionNoteKey", () => {
  const base = {
    imageProvider: "novelai",
    novelaiTextInUse: true,
    userSettingsLoaded: true,
  } as const;

  it("NovelAI で文章を作る構成では、絵と文章の制限を説明する", () => {
    expect(novelaiSectionNoteKey(base)).toBe("settings.novelaiSectionNote");
  });

  it("絵だけ NovelAI で描く構成では、絵の制限だけを説明する", () => {
    expect(novelaiSectionNoteKey({ ...base, novelaiTextInUse: false })).toBe(
      "settings.novelaiSectionNoteImageOnly",
    );
  });

  it("NovelAI を使わない構成では、使っていないと伝える", () => {
    expect(
      novelaiSectionNoteKey({
        ...base,
        imageProvider: "nanogpt",
        novelaiTextInUse: false,
      }),
    ).toBe("settings.novelaiSectionNoteNotInUse");
  });

  it("読み終えるまでは、これまでどおりの説明を出す", () => {
    expect(
      novelaiSectionNoteKey({
        imageProvider: "selfhost",
        novelaiTextInUse: false,
        userSettingsLoaded: false,
      }),
    ).toBe("settings.novelaiSectionNote");
  });
});
