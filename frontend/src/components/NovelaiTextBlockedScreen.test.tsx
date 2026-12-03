import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../i18n";
import i18n from "../i18n";
import NovelaiTextBlockedScreen from "./NovelaiTextBlockedScreen";

const navigate = vi.hoisted(() => vi.fn());

vi.mock("react-router-dom", () => ({
  useNavigate: () => navigate,
}));

vi.mock("./layout/MainLayout", () => ({
  default: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  navigate.mockReset();
});

afterEach(cleanup);

describe("NovelaiTextBlockedScreen", () => {
  it("補助の送り先で使えるモードは、送り先と以前の動きの両方を案内する", () => {
    render(<NovelaiTextBlockedScreen mode="adventure" />);

    expect(
      screen.getByRole("heading", {
        name: "TSFシナリオは、いまの設定では使えません",
      }),
    ).toBeTruthy();
    expect(screen.getByText(/「補助の文章生成」で OpenRouter/)).toBeTruthy();
    expect(screen.getByText(/以前の動きを使う」を ON にする/)).toBeTruthy();
    expect(screen.queryByText(/送り先を選ぶだけでは使えません/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "設定を開く" }));
    expect(navigate).toHaveBeenCalledWith("/settings");
  });

  it("本文も何回も作るモードは、補助の送り先だけでは足りないと伝える", () => {
    render(<NovelaiTextBlockedScreen mode="hakoniwa" />);

    expect(screen.queryByText(/「補助の文章生成」で OpenRouter/)).toBeNull();
    expect(screen.getByText(/以前の動きを使う」を ON にする/)).toBeTruthy();
    expect(
      screen.getByText(/箱庭は本文も1回の操作で何回も作るため/),
    ).toBeTruthy();
  });
});
