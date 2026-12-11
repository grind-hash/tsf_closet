import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import SalonGenerationSettings from "./SalonGenerationSettings";

const mocks = vi.hoisted(() => ({
  settings: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: mocks.settings }),
}));

vi.mock("../../contexts/GameContext", () => ({
  useGame: () => ({ state: { request: null } }),
}));

// 欄の中身は右パネルのテストで確かめる。ここでは出し分けだけを見る
vi.mock("../layout/rightPanel/NovelaiGenerationFields", () => ({
  NovelaiPromptFields: () => null,
  NovelaiImageModelFields: () => null,
  NovelaiTextModelField: () => <div data-testid="novelai-text-model" />,
}));

vi.mock("../layout/rightPanel/NanoGptSettingsSection", () => ({
  default: ({ novelaiNote }: { novelaiNote?: boolean }) => (
    <div
      data-testid="nanogpt-section"
      data-novelai-note={String(novelaiNote)}
    />
  ),
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  mocks.settings = {
    imageProvider: "novelai",
    nsfwMode: false,
    novelaiTier: 3,
    nanogptTextInUse: false,
  };
});

afterEach(cleanup);

function renderOpen() {
  render(<SalonGenerationSettings open onOpenChange={vi.fn()} />);
}

describe("SalonGenerationSettings", () => {
  it("NovelAI だけの構成では、NovelAI の文章モデルを出し、NanoGPT の欄は出さない", () => {
    renderOpen();

    expect(screen.getByTestId("novelai-text-model")).toBeTruthy();
    expect(screen.queryByTestId("nanogpt-section")).toBeNull();
  });

  it("文章を NanoGPT で作る構成では、NanoGPT の文章モデルを選べる", () => {
    mocks.settings.nanogptTextInUse = true;
    renderOpen();

    expect(screen.queryByTestId("novelai-text-model")).toBeNull();
    const section = screen.getByTestId("nanogpt-section");
    // NovelAI の設定が効かないことはサロンの注記が伝えるので、重ねない
    expect(section.dataset.novelaiNote).toBe("false");
    expect(screen.getByRole("dialog").textContent).toContain(
      "サロンでは、心境・質問への答え・口コミ・依頼の文章に使われます。",
    );
  });

  it("画像を NovelAI 以外で描く構成では、生成元が設定ファイルで決まると伝える", () => {
    mocks.settings.imageProvider = "nanogpt";
    renderOpen();

    expect(screen.getByRole("dialog").textContent).toContain(
      "生成元は設定ファイル（config.env）で決まります。",
    );
    expect(screen.getByTestId("nanogpt-section")).toBeTruthy();
  });
});
