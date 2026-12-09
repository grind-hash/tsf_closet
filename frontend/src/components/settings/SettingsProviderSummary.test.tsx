import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import SettingsProviderSummary from "./SettingsProviderSummary";

function makeState() {
  return {
    textProvider: "novelai" as string | null,
    imageProvider: "novelai",
    userSettingsLoaded: true,
    novelaiTextInUse: true,
    nanogptTextInUse: false,
    auxTextProvider: "default",
    auxTextProviderOptions: [] as string[],
  };
}

const settings = vi.hoisted(() => ({
  state: null as unknown as ReturnType<typeof makeState>,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: settings.state }),
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.state = makeState();
});

afterEach(cleanup);

describe("SettingsProviderSummary", () => {
  it("文章と絵のプロバイダーと、設定ファイルで決まることを出す", () => {
    render(<SettingsProviderSummary />);
    const summary = screen.getByRole("region", { name: "いまの構成" });
    expect(summary.textContent).toContain("文章");
    expect(
      screen.getByTestId("settings-provider-summary-text").textContent,
    ).toBe("NovelAI");
    expect(
      screen.getByTestId("settings-provider-summary-image").textContent,
    ).toBe("NovelAI");
    expect(summary.textContent).toContain("配布版は config.env");
    // 設定画面の E2E が数える要素(見出し・項目・状態の知らせ)は使わない
    expect(summary.querySelector("h2")).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
    expect(summary.classList.contains("settings-screen__section")).toBe(false);
  });

  it("文章を NanoGPT で作る構成", () => {
    settings.state.textProvider = "nanogpt";
    settings.state.novelaiTextInUse = false;
    settings.state.nanogptTextInUse = true;
    render(<SettingsProviderSummary />);
    expect(
      screen.getByTestId("settings-provider-summary-text").textContent,
    ).toBe("NanoGPT");
    expect(
      screen.getByTestId("settings-provider-summary-image").textContent,
    ).toBe("NovelAI");
  });

  it("補助の文章生成を回しているときは、送り先を添える", () => {
    settings.state.auxTextProvider = "nanogpt";
    settings.state.auxTextProviderOptions = ["nanogpt"];
    render(<SettingsProviderSummary />);
    expect(
      screen.getByTestId("settings-provider-summary-text").textContent,
    ).toBe("NovelAI（補助は NanoGPT）");
  });

  it("読み終えるまでは出さない", () => {
    settings.state.textProvider = null;
    const { container } = render(<SettingsProviderSummary />);
    expect(container.textContent).toBe("");
  });

  it("英語でも出す", async () => {
    await i18n.changeLanguage("en");
    settings.state.auxTextProvider = "lmstudio";
    settings.state.auxTextProviderOptions = ["lmstudio"];
    render(<SettingsProviderSummary />);
    expect(screen.getByRole("region", { name: "Current setup" })).toBeTruthy();
    expect(
      screen.getByTestId("settings-provider-summary-text").textContent,
    ).toBe("NovelAI (auxiliary: LM Studio)");
  });
});
