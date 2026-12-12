import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useSSE } from "./useSSE";

function sseResponse(events: [string, unknown][]): Response {
  const text = events
    .map(
      ([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`,
    )
    .join("");
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(text));
      controller.close();
    },
  });
  return { ok: true, status: 200, body } as unknown as Response;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("useSSE: 内容フィルターに止められた本文の合図", () => {
  it("書き直しと中断の合図を、文章の断片と同じ順で渡す", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        sseResponse([
          ["text", { chunk: "途中まで" }],
          ["text_reset", {}],
          ["text", { chunk: "書き直した" }],
          ["text_filtered", { message: "内容フィルターが止めました。" }],
          ["complete", { history_id: "h1", transformation_count: 1 }],
        ]),
      ),
    );
    const calls: string[] = [];
    const { result } = renderHook(() =>
      useSSE({
        onText: (chunk) => calls.push(`text:${chunk}`),
        onTextReset: () => calls.push("reset"),
        onTextFiltered: (message) => calls.push(`filtered:${message}`),
        onComplete: (historyId) => calls.push(`complete:${historyId}`),
      }),
    );

    act(() => {
      result.current.startPostStream("/api/game/play/stream", {});
    });

    await waitFor(() => expect(calls).toContain("complete:h1"));
    expect(calls).toEqual([
      "text:途中まで",
      "reset",
      "text:書き直した",
      "filtered:内容フィルターが止めました。",
      "complete:h1",
    ]);
  });
});
