import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useFeelingMessages } from "./useFeelingMessages";

const mocks = vi.hoisted(() => ({
  game: {
    state: {
      sessionId: "s1" as string | null,
      feelingText: "",
      isTransforming: true,
      lastSurroundingsImage: null,
    },
    setLastSurroundingsImage: vi.fn(),
  },
  chat: {
    state: { messages: [] },
    addMessage: vi.fn(),
    updateMessage: vi.fn(),
    setMessageStreaming: vi.fn(),
    attachFeelingMessage: vi.fn(),
    getLatestPendingIdentity: vi.fn(() => ({ tempToken: "t1" })),
  },
}));

vi.mock("../contexts/ChatContext", () => ({ useChat: () => mocks.chat }));
vi.mock("../contexts/GameContext", () => ({ useGame: () => mocks.game }));

function setFeeling(text: string, isTransforming = true) {
  mocks.game.state = { ...mocks.game.state, feelingText: text, isTransforming };
}

beforeEach(() => {
  vi.clearAllMocks();
  setFeeling("");
});

afterEach(() => {
  cleanup();
});

describe("useFeelingMessages: ストリーム中の心境", () => {
  it("最初の断片でメッセージを作り、続きは同じメッセージへ書く", () => {
    const { rerender } = renderHook(() => useFeelingMessages());
    expect(mocks.chat.addMessage).not.toHaveBeenCalled();

    setFeeling("鏡の");
    rerender();
    expect(mocks.chat.addMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        id: "feeling-t1",
        content: "💭 鏡の",
        isStreaming: true,
      }),
    );

    setFeeling("鏡の前で");
    rerender();
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-t1",
      "💭 鏡の前で",
    );
  });

  it("書き直しで文章が空に戻ったら、途中の文章を消して同じメッセージへ書き直す", () => {
    const { rerender } = renderHook(() => useFeelingMessages());
    setFeeling("途中まで書いた");
    rerender();

    setFeeling("");
    rerender();
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-t1",
      "💭 ",
    );

    setFeeling("書き直した");
    rerender();
    expect(mocks.chat.updateMessage).toHaveBeenLastCalledWith(
      "feeling-t1",
      "💭 書き直した",
    );
    // メッセージは増やさない
    expect(mocks.chat.addMessage).toHaveBeenCalledTimes(1);
  });

  it("手番の開始で文章が空のあいだは、何も書かない", () => {
    renderHook(() => useFeelingMessages());
    expect(mocks.chat.updateMessage).not.toHaveBeenCalled();
    expect(mocks.chat.addMessage).not.toHaveBeenCalled();
  });
});
