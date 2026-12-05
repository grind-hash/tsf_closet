import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { SalonRun, SalonVisit } from "../../apis/salon";
import i18n from "../../i18n";
import type { HistoryItem, SessionRequestView } from "../../types";
import SalonServing from "./SalonServing";

const mocks = vi.hoisted(() => ({
  salon: {} as Record<string, unknown>,
  game: {} as Record<string, unknown>,
  settings: {} as Record<string, unknown>,
  turnText: {} as Record<string, unknown>,
  submitTransform: vi.fn(),
}));

vi.mock("react-router-dom", () => ({ useNavigate: () => vi.fn() }));
vi.mock("../../contexts/SalonContext", () => ({
  useSalon: () => mocks.salon,
}));
vi.mock("../../contexts/GameContext", () => ({
  useGame: () => ({
    state: mocks.game,
    askRequestQuestion: vi.fn(),
    setError: vi.fn(),
  }),
}));
vi.mock("../../contexts/ChatContext", () => ({
  useChat: () => ({
    state: { inputText: "", messages: [] },
    setInputText: vi.fn(),
  }),
}));
vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => ({ state: mocks.settings, setInpaintSettings: vi.fn() }),
}));
vi.mock("../../hooks/usePlayTurn", () => ({ usePlayTurn: () => vi.fn() }));
vi.mock("../../hooks/useTransformRequest", () => ({
  useTransformRequest: () => ({
    submitTransform: mocks.submitTransform,
    anlasConfirmPending: null,
    usageWarnPending: null,
    confirmAnlas: vi.fn(),
    cancelAnlas: vi.fn(),
    confirmUsage: vi.fn(),
    cancelUsage: vi.fn(),
  }),
}));
vi.mock("../../hooks/useTurnText", () => ({
  useTurnText: () => mocks.turnText,
}));
vi.mock("../../hooks/useAdventureBgm", () => ({
  useAdventureBgm: () => ({}),
}));
vi.mock("../../hooks/usePrefersReducedMotion", () => ({
  usePrefersReducedMotion: () => true,
}));
vi.mock("../layout/MainLayout", () => ({
  default: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));
vi.mock("../favoritePrompts/FavoritePromptButtons", () => ({
  FavoritePromptInsertButton: () => null,
}));
vi.mock("../gallery/ComparisonSliderModal", () => ({ default: () => null }));
vi.mock("../InpaintModal", () => ({ default: () => null }));
vi.mock("../ui/AnlasConfirmDialog", () => ({ default: () => null }));
vi.mock("./SalonBgmControl", () => ({ default: () => null }));
vi.mock("./SalonGenerationSettings", () => ({ default: () => null }));
vi.mock("./SalonPortrait", () => ({
  default: ({ src }: { src: string }) => (
    <img data-testid="portrait" src={src} alt="" />
  ),
}));

const VISIT: SalonVisit = {
  id: "visit-1",
  week: 1,
  slot: 0,
  customer: { source: "template", id: "yuya", name: "水瀬ユウヤ" },
  session_id: "s1",
  status: "serving",
  satisfaction: null,
  fulfilled: false,
  payment: 0,
  reputation_delta: 0,
  review: null,
  visit_number: 1,
  previous_review: null,
  kept_look: false,
  returning_look: false,
  experience_bonus: 0,
  extra_cost: 0,
  tip: 0,
  regular_fee: 0,
};

const RUN = {
  id: "run-1",
  name: "店",
  status: "active",
  week: 1,
  cash: 100_000,
  extra_turn_price: 5000,
  extra_turns_max: 1,
  visits: [VISIT],
} as unknown as SalonRun;

function request(
  overrides: Partial<SessionRequestView> = {},
): SessionRequestView {
  return {
    wish: "舞踏会のお姫様になってみたい",
    status: "active",
    satisfaction: 0,
    previous_satisfaction: null,
    threshold: 70,
    fit: null,
    hint: "",
    focus_preference_id: null,
    preferences: [],
    evaluated_turns: 0,
    turn_limit: 3,
    turns_used: 0,
    turns_remaining: 3,
    question_limit: 2,
    questions: [],
    questions_remaining: 2,
    listening_bonus: 0,
    can_regenerate: true,
    emphasize_hints: false,
    clue_level: "normal",
    sensitive: false,
    experience: "",
    experience_blocked: false,
    sensitive_fallback: false,
    sensitive_fallback_reason: null,
    ...overrides,
  } as SessionRequestView;
}

function history(overrides: Partial<HistoryItem>): HistoryItem {
  return {
    id: "h0",
    imageUrl: "/img/h0.png",
    instruction: "",
    feelingText: "",
    ...overrides,
  } as HistoryItem;
}

function setGame(overrides: Record<string, unknown> = {}) {
  mocks.game = {
    sessionId: "s1",
    currentImage: "/img/current.png",
    isTransforming: false,
    feelingText: "",
    error: null,
    request: null,
    history: [history({ id: "h0" })],
    ...overrides,
  };
}

function setSalon(overrides: Record<string, unknown> = {}) {
  mocks.salon = {
    activeRun: RUN,
    busy: null,
    error: null,
    openRun: vi.fn(async () => RUN),
    startVisit: vi.fn(async () => ({
      session_id: "s1",
      request: null,
      run: RUN,
      cost_usd: null,
    })),
    requestVisit: vi.fn(async () => null),
    requestRetry: null,
    buyExtraTurn: vi.fn(),
    checkoutVisit: vi.fn(),
    sendHomeVisit: vi.fn(),
    soundEffects: { play: vi.fn() },
    ...overrides,
  };
}

function renderServing() {
  return render(<SalonServing runId="run-1" visitId="visit-1" />);
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  mocks.submitTransform.mockReset();
  mocks.settings = {
    language: "ja",
    imageProvider: "novelai",
    novelaiAutoGeneration: false,
    userSettingsLoaded: true,
    novelaiMainTextLimited: true,
    nsfwMode: false,
    showCost: false,
    totalCost: 0,
  };
  mocks.turnText = {
    writeHistoryText: vi.fn(),
    isWriting: false,
    error: null,
    text: "",
  };
  setGame();
  setSalon();
});

afterEach(cleanup);

describe("SalonServing: 依頼を聞く", () => {
  it("NovelAI で文章を作る構成では、開いただけでは依頼を作らず、ボタンで聞く", async () => {
    const asked = request();
    const requestVisit = vi.fn(async () => asked);
    setSalon({ requestVisit });
    renderServing();

    const button = await screen.findByTestId("salon-ask-request");
    expect(button.textContent).toBe("依頼を聞く");
    expect(requestVisit).not.toHaveBeenCalled();
    // 依頼を聞く前から、お客様の姿は見せる
    expect(screen.getByTestId("portrait").getAttribute("src")).toBe(
      "/img/current.png",
    );

    setGame({ request: asked });
    fireEvent.click(button);

    expect(requestVisit).toHaveBeenCalledTimes(1);
    expect(requestVisit).toHaveBeenCalledWith("run-1", "visit-1");
    // 受け取ったらカウンセリングの幕へ進む
    expect(
      await screen.findByText("「舞踏会のお姫様になってみたい」"),
    ).toBeTruthy();
    expect(screen.queryByTestId("salon-ask-request")).toBeNull();
  });

  it("文章の制限が無い構成では、これまでどおり開いた流れで依頼まで伺う", async () => {
    mocks.settings = { ...mocks.settings, novelaiMainTextLimited: false };
    const asked = request();
    const requestVisit = vi.fn(async () => asked);
    setSalon({ requestVisit });
    setGame({ request: asked });
    renderServing();

    expect(
      await screen.findByText("「舞踏会のお姫様になってみたい」"),
    ).toBeTruthy();
    expect(requestVisit).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("salon-ask-request")).toBeNull();
  });

  it("設定の読み込みが済むまでは、制限が無いように見えても自動で伺わない", async () => {
    // 読み込み前の初期値は「制限なし」。ここで自動で伺うと、制限のある構成でも
    // 操作なしに文章を生成してしまう
    mocks.settings = {
      ...mocks.settings,
      userSettingsLoaded: false,
      novelaiMainTextLimited: false,
    };
    const requestVisit = vi.fn(async () => request());
    setSalon({ requestVisit });
    renderServing();

    expect(await screen.findByTestId("salon-ask-request")).toBeTruthy();
    expect(requestVisit).not.toHaveBeenCalled();
  });

  it("伺えなかったときは、聞き直すボタンと、次にどう伺うかを出す", async () => {
    setSalon({
      error: "依頼を受け取れませんでした",
      requestRetry: { visitId: "visit-1", stage: "all_ages" },
    });
    renderServing();

    expect(await screen.findByTestId("salon-ask-request")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toBe(
      "依頼を受け取れませんでした",
    );
    expect(
      screen.getByText(
        "もう一度押すと、今回は全年齢の依頼として伺い直します。",
      ),
    ).toBeTruthy();
  });

  it("依頼を聞いたあとの接客に戻ったら、聞き直さない", async () => {
    const asked = request();
    const requestVisit = vi.fn(async () => asked);
    setSalon({
      requestVisit,
      startVisit: vi.fn(async () => ({
        session_id: "s1",
        request: asked,
        run: RUN,
        cost_usd: null,
      })),
    });
    setGame({ request: asked });
    renderServing();

    expect(
      await screen.findByText("「舞踏会のお姫様になってみたい」"),
    ).toBeTruthy();
    expect(requestVisit).not.toHaveBeenCalled();
  });
});

describe("SalonServing: お客様に見せる", () => {
  const styled = request({ turns_used: 1, turns_remaining: 2 });

  function serveWith(latest: Partial<HistoryItem>) {
    setSalon({
      startVisit: vi.fn(async () => ({
        session_id: "s1",
        request: styled,
        run: RUN,
        cost_usd: null,
      })),
    });
    setGame({
      request: styled,
      history: [
        history({ id: "h0" }),
        history({ id: "h1", instructionType: "dress_up", ...latest }),
      ],
    });
    renderServing();
  }

  it("見せていない施術がある間は、見せる以外の操作を出さない", async () => {
    serveWith({ textPending: "request" });

    const show = await screen.findByTestId("salon-show");
    expect(show.textContent).toBe("お客様に見せる");
    expect(
      screen.getByText("施術が終わりました。お客様はまだ鏡を見ていません。"),
    ).toBeTruthy();
    // 次の施術とお披露目へは進めない
    expect(screen.queryByText("お披露目へ進む")).toBeNull();
    expect(screen.queryByText(/施術する（残り/)).toBeNull();

    fireEvent.click(show);
    expect(mocks.turnText.writeHistoryText).toHaveBeenCalledTimes(1);
    expect(mocks.turnText.writeHistoryText).toHaveBeenCalledWith("h1", "s1");
  });

  it("見せている間は、届いた反応を流し、ボタンを進捗の表示に替える", async () => {
    mocks.turnText = {
      writeHistoryText: vi.fn(),
      isWriting: true,
      error: null,
      text: "鏡の前で、息をのんだ。",
    };
    serveWith({ textPending: "request" });

    expect(await screen.findByText("お客様が鏡を見ています…")).toBeTruthy();
    expect(screen.getByText("鏡の前で、息をのんだ。")).toBeTruthy();
    expect(screen.queryByTestId("salon-show")).toBeNull();
    expect(screen.queryByText("お披露目へ進む")).toBeNull();
  });

  it("見せたあとは、次の施術とお披露目へ進める", async () => {
    serveWith({ feelingText: "鏡の前で、息をのんだ。" });

    expect(await screen.findByText("お披露目へ進む")).toBeTruthy();
    expect(screen.getByText("鏡の前で、息をのんだ。")).toBeTruthy();
    expect(screen.queryByTestId("salon-show")).toBeNull();
  });
});

describe("SalonServing: お披露目の夢", () => {
  const adult = request({
    turns_used: 1,
    turns_remaining: 2,
    sensitive: true,
    experience: "夢の中の舞踏会で踊る",
  });

  function serveWithDream(dream: Partial<HistoryItem>) {
    mocks.settings = { ...mocks.settings, nsfwMode: true };
    setSalon({
      startVisit: vi.fn(async () => ({
        session_id: "s1",
        request: adult,
        run: RUN,
        cost_usd: null,
      })),
    });
    setGame({
      request: adult,
      history: [
        history({ id: "h0" }),
        history({
          id: "h1",
          instructionType: "dress_up",
          feelingText: "鏡の前で、息をのんだ。",
        }),
        history({
          id: "h2",
          instructionType: "action",
          imageUrl: "/img/dream.png",
          ...dream,
        }),
      ],
    });
    renderServing();
  }

  it("絵だけ描いた夢は、様子を聞くボタンで文章を書く", async () => {
    serveWithDream({ textPending: "feeling" });

    const ask = await screen.findByTestId("salon-ask-experience");
    expect(ask.textContent).toBe("夢の様子を聞く");
    // 聞かずに会計もできる
    const checkout = screen.getByRole("button", { name: "会計する" });
    expect((checkout as HTMLButtonElement).disabled).toBe(false);

    fireEvent.click(ask);
    expect(mocks.turnText.writeHistoryText).toHaveBeenCalledWith("h2", "s1");
  });

  it("夢の様子まで書けていれば、ボタンを出さずに文章を見せる", async () => {
    serveWithDream({ feelingText: "夢の中で、くるりと回った。" });

    expect(await screen.findByText("夢の中で、くるりと回った。")).toBeTruthy();
    await waitFor(() =>
      expect(screen.queryByTestId("salon-ask-experience")).toBeNull(),
    );
  });

  it("文章を NovelAI で作る構成では、画像が NovelAI 以外でも夢は自動で描かない", async () => {
    mocks.settings = {
      ...mocks.settings,
      imageProvider: "comfyui",
      nsfwMode: true,
    };
    setSalon({
      startVisit: vi.fn(async () => ({
        session_id: "s1",
        request: adult,
        run: RUN,
        cost_usd: null,
      })),
    });
    setGame({
      request: adult,
      history: [
        history({ id: "h0" }),
        history({
          id: "h1",
          instructionType: "dress_up",
          feelingText: "鏡の前で、息をのんだ。",
        }),
      ],
    });
    renderServing();

    fireEvent.click(await screen.findByText("お披露目へ進む"));

    expect(mocks.submitTransform).not.toHaveBeenCalled();
    const draw = await screen.findByRole("button", { name: "夢を描く" });
    fireEvent.click(draw);
    expect(mocks.submitTransform).toHaveBeenCalledTimes(1);
    expect(mocks.submitTransform.mock.calls[0][0]).toBe("夢の中の舞踏会で踊る");
  });
});
