import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatMessage } from "../types";
import type { UseSSEOptions } from "./useSSE";
import { useTurnText } from "./useTurnText";

const mocks = vi.hoisted(() => ({
  chat: {
    state: { messages: [] as ChatMessage[] },
    updateMessage: vi.fn(),
    setStreaming: vi.fn(),
    setFeelingPending: vi.fn(),
  },
  game: {
    restoreActiveSession: vi.fn(async () => {}),
    applyRequestView: vi.fn(),
  },
  showNotification: vi.fn(),
  startPostStream: vi.fn(),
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
  useSettings: () => ({ addTotalCost: vi.fn(), setAnlasBalance: vi.fn() }),
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));
vi.mock("./useSSE", () => ({
  useSSE: (options: UseSSEOptions) => {
    mocks.sseOptions = options;
    return { startPostStream: mocks.startPostStream };
  },
}));

const pending: ChatMessage = {
  id: "feeling-h1",
  sessionId: "s1",
  role: "system",
  content: "",
  createdAt: "2026-12-01T00:00:00.000Z",
  isFeelingText: true,
  relatedHistoryId: "h1",
  feelingPending: "feeling",
};

function sse(): UseSSEOptions {
  if (!mocks.sseOptions) throw new Error("useSSE was not called");
  return mocks.sseOptions;
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.sseOptions = null;
  mocks.chat.state.messages = [];
});

afterEach(() => {
  cleanup();
});

describe("useTurnText", () => {
  it("1回の呼び出しで、その手番の本文のストリームを1回だけ始める", () => {
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeText(pending));
    // 書いている間の押し直しは送らない
    act(() => result.current.writeText(pending));

    expect(mocks.startPostStream).toHaveBeenCalledTimes(1);
    expect(mocks.startPostStream.mock.calls[0][0]).toMatch(
      /\/game\/history\/h1\/feeling\/stream$/,
    );
    expect(mocks.chat.setStreaming).toHaveBeenCalledWith(true);
    expect(result.current.isWriting).toBe(true);
  });

  it("届いた本文を心境メッセージへ流し、終わったら待ちの印を外す", async () => {
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeText(pending));
    act(() => {
      sse().onText?.("どき");
      sse().onText?.("どきする");
    });
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h1",
      "💭 どきどきする",
      { isStreaming: true },
    );

    expect(result.current.text).toBe("どきどきする");

    // 履歴の読み直しが済むまでは「書いている」のまま(待ちの印が残った履歴で押し直させない)
    let finishRestore: () => void = () => {};
    mocks.game.restoreActiveSession.mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          finishRestore = resolve;
        }),
    );
    act(() => sse().onComplete?.("h1", 3));
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h1",
      "💭 どきどきする",
      { isStreaming: false, feelingPending: undefined },
    );
    expect(mocks.chat.setStreaming).toHaveBeenLastCalledWith(false);
    expect(mocks.game.restoreActiveSession).toHaveBeenCalledTimes(1);
    expect(result.current.isWriting).toBe(true);

    await act(async () => finishRestore());
    expect(result.current.isWriting).toBe(false);
    expect(result.current.text).toBe("");
  });

  it("押す前からあった文(臨界点のセリフ)は本文の後ろに残す", () => {
    const { result } = renderHook(() => useTurnText());
    act(() =>
      result.current.writeText({
        ...pending,
        content: "💭 \n\n【臨界点】\nセリフ",
      }),
    );
    act(() => sse().onText?.("うれしい"));
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h1",
      "💭 うれしい\n\n【臨界点】\nセリフ",
      { isStreaming: true },
    );
  });

  it("失敗したら押す前の表示へ戻し、ボタンを残して理由を出す", () => {
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeText(pending));
    act(() => {
      sse().onText?.("途中まで");
      sse().onError?.("本文を受け取れませんでした", "text_empty");
    });

    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h1",
      "",
      { isStreaming: false },
    );
    expect(mocks.chat.setFeelingPending).not.toHaveBeenCalled();
    expect(result.current.error).toBe("本文を受け取れませんでした");
    expect(result.current.isWriting).toBe(false);

    // もう一度押せる
    act(() => result.current.writeText(pending));
    expect(mocks.startPostStream).toHaveBeenCalledTimes(2);
    expect(result.current.error).toBeNull();
  });

  it("もう本文を待っていない手番なら、ボタンを片づけて知らせる", () => {
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeText(pending));
    act(() =>
      sse().onError?.("この手番の本文はもう書かれています", "text_not_pending"),
    );

    expect(mocks.chat.setFeelingPending).toHaveBeenCalledWith("h1", null, "s1");
    expect(mocks.showNotification).toHaveBeenCalledWith(
      "info",
      "この手番の本文はもう書かれています",
    );
    expect(result.current.error).toBeNull();
    // 履歴に残った待ちの印も読み直す
    expect(mocks.game.restoreActiveSession).toHaveBeenCalledTimes(1);
  });

  it("手番の ID だけでも書ける(チャットに心境メッセージが無い画面)", () => {
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeHistoryText("h9", "s1"));

    expect(mocks.startPostStream).toHaveBeenCalledTimes(1);
    expect(mocks.startPostStream.mock.calls[0][0]).toMatch(
      /\/game\/history\/h9\/feeling\/stream$/,
    );
    act(() => sse().onText?.("鏡の前で"));
    expect(result.current.text).toBe("鏡の前で");
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h9",
      "💭 鏡の前で",
      { isStreaming: true },
    );
  });

  it("チャットに心境メッセージがあれば、もとの文を残して書く", () => {
    mocks.chat.state.messages = [
      {
        ...pending,
        id: "feeling-h9",
        relatedHistoryId: "h9",
        content: "💭 \n\n【臨界点】\nセリフ",
      },
    ];
    const { result } = renderHook(() => useTurnText());
    act(() => result.current.writeHistoryText("h9", "s1"));
    act(() => sse().onText?.("うれしい"));

    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-h9",
      "💭 うれしい\n\n【臨界点】\nセリフ",
      { isStreaming: true },
    );
  });
});
