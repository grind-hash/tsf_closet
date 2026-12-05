import { describe, expect, it } from "vitest";
import type { ChatMessage } from "../types";
import {
  applyFeelingPending,
  composeFeelingContent,
  feelingSuffix,
  toFeelingPendingKind,
} from "./feelingPending";

function message(overrides: Partial<ChatMessage>): ChatMessage {
  return {
    id: "m",
    sessionId: "s1",
    role: "system",
    content: "",
    createdAt: "2026-12-01T00:00:00.000Z",
    ...overrides,
  };
}

const change = {
  historyId: "h2",
  sessionId: "s1",
  createdAt: "2026-12-02T00:00:00.000Z",
};

describe("toFeelingPendingKind", () => {
  it("知っている種類だけを通す", () => {
    expect(toFeelingPendingKind("feeling")).toBe("feeling");
    expect(toFeelingPendingKind("request")).toBe("request");
    expect(toFeelingPendingKind(null)).toBeUndefined();
    expect(toFeelingPendingKind("other")).toBeUndefined();
  });
});

describe("applyFeelingPending", () => {
  it("本文を待つ手番に、心境の場所のメッセージを足す", () => {
    const messages = [
      message({ id: "user-h2", role: "user", content: "着て" }),
    ];
    const next = applyFeelingPending(messages, { ...change, kind: "feeling" });
    expect(next).toHaveLength(2);
    expect(next[1]).toMatchObject({
      id: "feeling-h2",
      sessionId: "s1",
      role: "system",
      content: "",
      isFeelingText: true,
      relatedHistoryId: "h2",
      feelingPending: "feeling",
    });
  });

  it("その手番の心境メッセージがもうあれば、足さずに印を付ける", () => {
    const messages = [
      message({
        id: "feeling-h2",
        content: "💭 \n\n【臨界点】\nセリフ",
        isFeelingText: true,
        relatedHistoryId: "h2",
      }),
    ];
    const next = applyFeelingPending(messages, { ...change, kind: "request" });
    expect(next).toHaveLength(1);
    expect(next[0].feelingPending).toBe("request");
    expect(next[0].content).toBe("💭 \n\n【臨界点】\nセリフ");
  });

  it("待てるのは最新の手番だけ。前の手番の待ちは外し、中身が無ければ消す", () => {
    const messages = [
      message({
        id: "feeling-h0",
        content: "💭 【臨界点】",
        isFeelingText: true,
        relatedHistoryId: "h0",
        feelingPending: "feeling",
      }),
      message({
        id: "feeling-h1",
        isFeelingText: true,
        relatedHistoryId: "h1",
        feelingPending: "feeling",
      }),
    ];
    const next = applyFeelingPending(messages, { ...change, kind: "feeling" });
    expect(next.map((m) => m.id)).toEqual(["feeling-h0", "feeling-h2"]);
    expect(next[0].feelingPending).toBeUndefined();
    expect(next[1].feelingPending).toBe("feeling");
  });

  it("kind が null なら、その手番の待ちも外す", () => {
    const messages = [
      message({ id: "user-h2", role: "user", content: "着て" }),
      message({
        id: "feeling-h2",
        isFeelingText: true,
        relatedHistoryId: "h2",
        feelingPending: "feeling",
      }),
    ];
    const next = applyFeelingPending(messages, { ...change, kind: null });
    expect(next.map((m) => m.id)).toEqual(["user-h2"]);
  });

  it("待ちの無い新しい手番では、ほかのメッセージを変えない", () => {
    const messages = [
      message({ id: "user-h1", role: "user", content: "着て" }),
      message({
        id: "feeling-h1",
        content: "💭 うれしい",
        isFeelingText: true,
        relatedHistoryId: "h1",
      }),
    ];
    expect(applyFeelingPending(messages, { ...change, kind: null })).toEqual(
      messages,
    );
  });
});

describe("feelingSuffix / composeFeelingContent", () => {
  it("押す前からあった文の前に本文を置く", () => {
    const suffix = feelingSuffix("💭 \n\n【臨界点】\nセリフ");
    expect(suffix).toBe("\n\n【臨界点】\nセリフ");
    expect(composeFeelingContent("どきどきする", suffix)).toBe(
      "💭 どきどきする\n\n【臨界点】\nセリフ",
    );
  });

  it("中身の無いメッセージには何も足さない", () => {
    expect(feelingSuffix("")).toBe("");
    expect(feelingSuffix("💭 ")).toBe("");
    expect(composeFeelingContent("こんにちは", "")).toBe("💭 こんにちは");
  });

  it("ヒントの目印は取り除く", () => {
    expect(composeFeelingContent("〔もう少し甘い色〕がいいな", "")).toBe(
      "💭 もう少し甘い色がいいな",
    );
  });
});
