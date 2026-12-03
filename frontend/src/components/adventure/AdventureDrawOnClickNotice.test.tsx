import { cleanup, fireEvent, render, screen } from "@testing-library/react";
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

describe("AdventureDrawOnClickNotice", () => {
  it("NovelAI で 1 枚ずつ描くときに一度だけ出す", () => {
    const { unmount } = render(<AdventureDrawOnClickNotice />);
    expect(screen.getByText("絵の描き方が変わりました")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "わかりました" }));
    expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
    expect(localStorage.getItem(DRAW_ON_CLICK_NOTICE_SEEN_KEY)).toBe("true");

    // 別の画面で開き直しても出さない
    unmount();
    render(<AdventureDrawOnClickNotice />);
    expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
  });

  it("以前の動き・NovelAI 以外・設定の読み込み前は出さない", () => {
    for (const overrides of [
      { novelaiAutoGeneration: true },
      { imageProvider: "selfhost" },
      { userSettingsLoaded: false },
    ]) {
      setState(overrides);
      render(<AdventureDrawOnClickNotice />);
      expect(screen.queryByTestId("adventure-draw-on-click-notice")).toBeNull();
      cleanup();
    }
  });

  it("文章も NovelAI だけのときは、文章生成を 1 回にしたことも伝える", () => {
    render(<AdventureDrawOnClickNotice />);
    expect(
      screen.queryByText(/手番ごとの文章生成も1回にしています/),
    ).toBeNull();
    cleanup();

    setState({ novelaiAuxTextLimited: true });
    render(<AdventureDrawOnClickNotice />);
    expect(
      screen.getByText(/手番ごとの文章生成も1回にしています/),
    ).toBeTruthy();
  });

  it("画像が NovelAI 以外でも、文章が NovelAI だけなら出す", () => {
    setState({ imageProvider: "selfhost", novelaiAuxTextLimited: true });
    render(<AdventureDrawOnClickNotice />);
    expect(screen.getByText("絵の描き方が変わりました")).toBeTruthy();
  });
});
