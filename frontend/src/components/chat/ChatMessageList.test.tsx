import { act, cleanup, render } from "@testing-library/react";
import { forwardRef, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import { ChatProvider, useChat } from "../../contexts/ChatContext";
import type { ChatMessage } from "../../types";
import ChatMessageList from "./ChatMessageList";

// 1 件ずつの表示は Game・Settings などに依存するため、スクロールの確認では素の要素に差し替える
vi.mock("./ChatMessage", () => ({
  default: forwardRef<HTMLDivElement, { message: ChatMessage }>(
    function MockMessage({ message }, ref) {
      return (
        <div ref={ref} data-testid={`message-${message.id}`}>
          {message.content}
        </div>
      );
    },
  ),
}));

function message(id: string): ChatMessage {
  return {
    id,
    sessionId: "s1",
    role: "user",
    content: `${id} の本文`,
    createdAt: "2026-12-11T10:00:00",
  };
}

let chat: ReturnType<typeof useChat> | null = null;
function CaptureChat({ children }: { children: ReactNode }) {
  chat = useChat();
  return <>{children}</>;
}

function renderList(messages: ChatMessage[]) {
  const view = render(
    <ChatProvider>
      <CaptureChat>
        <ChatMessageList messages={messages} highlightedMessageId={null} />
      </CaptureChat>
    </ChatProvider>,
  );
  return {
    ...view,
    update: (next: ChatMessage[]) =>
      view.rerender(
        <ChatProvider>
          <CaptureChat>
            <ChatMessageList messages={next} highlightedMessageId={null} />
          </CaptureChat>
        </ChatProvider>,
      ),
  };
}

describe("ChatMessageList の自動スクロール", () => {
  const scrollIntoView = vi.fn();

  beforeEach(() => {
    scrollIntoView.mockReset();
    Element.prototype.scrollIntoView = scrollIntoView;
  });

  afterEach(() => {
    cleanup();
    chat = null;
    vi.useRealTimers();
  });

  it("表示した時点でメッセージがあれば末尾へ寄せる", () => {
    renderList([message("a"), message("b")]);

    expect(scrollIntoView).toHaveBeenCalledTimes(1);
  });

  it("メッセージが増えたら末尾へ寄せる", () => {
    const view = renderList([message("a")]);
    scrollIntoView.mockReset();

    view.update([message("a"), message("b")]);

    expect(scrollIntoView).toHaveBeenCalledTimes(1);
  });

  it("削除でメッセージが減っても、読んでいる位置から動かさない", () => {
    const view = renderList([message("a"), message("b"), message("c")]);
    scrollIntoView.mockReset();

    view.update([message("a"), message("c")]);

    expect(scrollIntoView).not.toHaveBeenCalled();
  });

  it("指定した位置の寄せ方で、メッセージへ寄せる", () => {
    vi.useFakeTimers();
    const view = renderList([message("a"), message("b")]);
    scrollIntoView.mockReset();

    act(() => chat?.scrollToMessage("a", "nearest"));

    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    expect(scrollIntoView).toHaveBeenCalledWith({
      behavior: "smooth",
      block: "nearest",
    });
    expect(scrollIntoView.mock.contexts[0]).toBe(view.getByTestId("message-a"));
  });

  it("寄せ方を省くと中央へ寄せる", () => {
    vi.useFakeTimers();
    renderList([message("a"), message("b")]);
    scrollIntoView.mockReset();

    act(() => chat?.scrollToMessage("b"));

    expect(scrollIntoView).toHaveBeenCalledWith({
      behavior: "smooth",
      block: "center",
    });
  });
});
