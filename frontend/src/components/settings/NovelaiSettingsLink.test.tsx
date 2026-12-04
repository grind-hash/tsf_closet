import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import NovelaiSettingsLink from "./NovelaiSettingsLink";

function Location() {
  const location = useLocation();
  return (
    <output data-testid="location">{`${location.pathname}${location.search}`}</output>
  );
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

describe("NovelaiSettingsLink", () => {
  it("押すと、設定の「NovelAI の利用」を指定して開く", () => {
    const onNavigate = vi.fn();
    render(
      <MemoryRouter initialEntries={["/adventure/run-1"]}>
        <NovelaiSettingsLink onNavigate={onNavigate} />
        <Location />
      </MemoryRouter>,
    );

    fireEvent.click(
      screen.getByRole("button", { name: "設定の「NovelAI の利用」を開く" }),
    );

    // 移る前の処理(ダイアログを閉じるなど)を先に行う
    expect(onNavigate).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("location").textContent).toBe(
      "/settings?category=novelai",
    );
  });
});
