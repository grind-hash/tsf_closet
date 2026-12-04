import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import AdventureDrawOnClickNotice, {
  DRAW_ON_CLICK_NOTICE_SEEN_KEY,
} from "./AdventureDrawOnClickNotice";

const settings = vi.hoisted(() => ({
  state: {
    imageProvider: "novelai",
    novelaiAutoGeneration: false,
    novelaiAuxTextLimited: false,
    userSettingsLoaded: true,
  } as Record<string, unknown>,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: settings.state }),
}));

function setState(overrides: Record<string, unknown> = {}) {
  settings.state = {
    imageProvider: "novelai",
    novelaiAutoGeneration: false,
    novelaiAuxTextLimited: false,
    userSettingsLoaded: true,
    ...overrides,
  };
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  localStorage.clear();
  setState();
});

afterEach(cleanup);

function Location() {
  const location = useLocation();
  return (
    <output data-testid="location">{`${location.pathname}${location.search}`}</output>
  );
}

// 案内の中の「設定を開く」が画面を移るので、ルーターの中で描く
function renderNotice() {
  return render(
    <MemoryRouter initialEntries={["/adventure/run-1"]}>
      <AdventureDrawOnClickNotice />
      <Location />
    </MemoryRouter>,
  );
}

describe("AdventureDrawOnClickNotice", () => {
  it("NovelAI で 1 枚ずつ描くときに一度だけ出す", () => {
    const { unmount } = renderNotice();
    expect(screen.getByText("絵の描き方が変わりました")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "わかりました" }));
    expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
    expect(localStorage.getItem(DRAW_ON_CLICK_NOTICE_SEEN_KEY)).toBe("true");

    // 別の画面で開き直しても出さない
    unmount();
    renderNotice();
    expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
  });

  it("以前の動き・NovelAI 以外・設定の読み込み前は出さない", () => {
    for (const overrides of [
      { novelaiAutoGeneration: true },
      { imageProvider: "selfhost" },
      { userSettingsLoaded: false },
    ]) {
      setState(overrides);
      renderNotice();
      expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
      cleanup();
    }
  });

  it("文章も NovelAI だけのときは、文章生成を 1 回にしたことと設定への入口も出す", () => {
    const link = { name: "設定の「NovelAI の利用」を開く" };
    renderNotice();
    expect(
      screen.queryByText(/手番ごとの文章生成も1回にしています/),
    ).toBeNull();
    // 補助の送り先を変えても絵の描き方は変わらないので、入口は出さない
    expect(screen.queryByRole("button", link)).toBeNull();
    cleanup();

    setState({ novelaiAuxTextLimited: true });
    renderNotice();
    expect(
      screen.getByText(/手番ごとの文章生成も1回にしています/),
    ).toBeTruthy();
    expect(screen.getByText(/「補助の文章生成」で NovelAI 以外/)).toBeTruthy();
    expect(screen.getByRole("button", link)).toBeTruthy();
  });

  it("以前の動きへ戻す設定は案内しない", () => {
    setState({ novelaiAuxTextLimited: true });
    renderNotice();
    expect(
      screen.getByTestId("adventure-draw-on-click-notice").textContent,
    ).not.toContain("以前の動き");
  });

  it("「設定を開く」で案内を閉じ、設定の「NovelAI の利用」へ移る", () => {
    setState({ novelaiAuxTextLimited: true });
    renderNotice();
    fireEvent.click(
      screen.getByRole("button", { name: "設定の「NovelAI の利用」を開く" }),
    );

    expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
    expect(localStorage.getItem(DRAW_ON_CLICK_NOTICE_SEEN_KEY)).toBe("true");
    expect(screen.getByTestId("location").textContent).toBe(
      "/settings?category=novelai",
    );
  });

  it("画像が NovelAI 以外でも、文章が NovelAI だけなら出す", () => {
    setState({ imageProvider: "selfhost", novelaiAuxTextLimited: true });
    renderNotice();
    expect(screen.getByText("絵の描き方が変わりました")).toBeTruthy();
  });
});
