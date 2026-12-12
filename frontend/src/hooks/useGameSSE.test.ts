import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useGameSSE } from "./useGameSSE";
import type { UseSSEOptions } from "./useSSE";

const mocks = vi.hoisted(() => ({
  chat: {
    getLatestPendingIdentity: vi.fn(() => null),
    finalizePendingIdentity: vi.fn(),
    setFeelingPending: vi.fn(),
    setStreaming: vi.fn(),
  },
  game: {
    state: { sessionId: "s1" as string | null },
    clearFeelingText: vi.fn(),
    setTransforming: vi.fn(),
    setTransformationCount: vi.fn(),
    restoreActiveSession: vi.fn(async () => {}),
    loadSessionCharacters: vi.fn(async () => {}),
  },
  startPostStream: vi.fn(),
  showNotification: vi.fn(),
  sseOptions: null as UseSSEOptions | null,
}));

vi.mock("../contexts/ChatContext", () => ({ useChat: () => mocks.chat }));
vi.mock("../contexts/GameContext", () => ({ useGame: () => mocks.game }));
vi.mock("../contexts/NotificationContext", () => ({
  useNotification: () => ({
    showNotification: mocks.showNotification,
    showAchievementNotification: vi.fn(),
  }),
}));
vi.mock("../contexts/SettingsContext", () => ({
  useSettings: () => ({
    state: {
      playMemoryEnabled: false,
      enableMultiplePeople: false,
      multiCharacterPanelEnabled: false,
    },
    addTotalCost: vi.fn(),
    setAnlasBalance: vi.fn(),
  }),
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));
vi.mock("./useSSE", () => ({
  useSSE: (options: UseSSEOptions) => {
    mocks.sseOptions = options;
    return { startPostStream: mocks.startPostStream, startStream: vi.fn() };
  },
}));

function complete(historyId: string | null, textPending?: string | null) {
  const options = mocks.sseOptions;
  if (!options) throw new Error("useSSE was not called");
  act(() => options.onComplete?.(historyId, 1, textPending));
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.sseOptions = null;
  mocks.game.state = { sessionId: "s1" };
});

afterEach(() => {
  cleanup();
});

describe("useGameSSE: 手番の完了", () => {
  it("本文を別の操作で書く手番なら、心境の場所に待ちを置く", () => {
    renderHook(() => useGameSSE());
    complete("h1", "feeling");
    expect(mocks.chat.setFeelingPending).toHaveBeenCalledWith(
      "h1",
      "feeling",
      "s1",
    );

    complete("h2", "request");
    expect(mocks.chat.setFeelingPending).toHaveBeenLastCalledWith(
      "h2",
      "request",
      "s1",
    );
  });

  it("本文まで作った手番では、前の手番の待ちを外すだけ", () => {
    renderHook(() => useGameSSE());
    complete("h3", null);
    expect(mocks.chat.setFeelingPending).toHaveBeenCalledWith("h3", null, "s1");
  });

  it("履歴ができなかった手番では、待ちを変えない", () => {
    renderHook(() => useGameSSE());
    complete(null, null);
    expect(mocks.chat.setFeelingPending).not.toHaveBeenCalled();
    expect(mocks.game.setTransforming).toHaveBeenCalledWith(false);
  });
});

describe("useGameSSE: 内容フィルターに止められた本文", () => {
  it("書き直しの合図で、届いた文章を消す", () => {
    renderHook(() => useGameSSE());
    act(() => mocks.sseOptions?.onTextReset?.());
    expect(mocks.game.clearFeelingText).toHaveBeenCalledTimes(1);
    expect(mocks.showNotification).not.toHaveBeenCalled();
  });

  it("書き直しても止められたら、届いた文章を残して理由を知らせる", () => {
    renderHook(() => useGameSSE());
    act(() =>
      mocks.sseOptions?.onTextFiltered?.("内容フィルターが止めました。"),
    );
    expect(mocks.showNotification).toHaveBeenCalledWith(
      "warning",
      "gameplay.textFilteredTitle",
      "内容フィルターが止めました。",
      8000,
    );
    expect(mocks.game.clearFeelingText).not.toHaveBeenCalled();
  });
});
