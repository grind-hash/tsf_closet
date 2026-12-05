import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import SettingsNav from "./SettingsNav";

const settings = vi.hoisted(() => ({ novelaiAutoGeneration: false }));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: settings }),
}));

function renderNav() {
  return render(
    <SettingsNav
      query=""
      onQueryChange={() => {}}
      activeCategory="game"
      onSelectCategory={() => {}}
      matchCounts={null}
    />,
  );
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.novelaiAutoGeneration = false;
});

afterEach(cleanup);

describe("SettingsNav", () => {
  it("「NovelAI の利用」をゲーム設定の次に並べる", () => {
    renderNav();

    const labels = screen
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(labels.indexOf("NovelAI の利用")).toBe(
      labels.indexOf("ゲーム設定") + 1,
    );
    expect(screen.queryByTestId("settings-nav-previous-behavior")).toBeNull();
  });

  it("以前の動きが ON のあいだは、カテゴリ名に印を付ける", () => {
    settings.novelaiAutoGeneration = true;
    renderNav();

    expect(
      screen.getByTestId("settings-nav-previous-behavior").textContent,
    ).toBe("以前の動き ON");
  });
});
