import { describe, expect, it } from "vitest";
import type { HistoryItem } from "../../types";
import { API_BASE } from "../../utils/api";
import { defaultGameState, type GameState, gameReducer } from "../GameContext";

const imageUrl = (id: string) => `${API_BASE}/history/images/${id}`;

function entry(id: string): HistoryItem {
  return {
    id,
    instruction: `${id} の指示`,
    imageUrl: imageUrl(id),
    feelingText: "",
    beforeDescription: "",
    afterDescription: "",
    timestamp: "2026-12-11T10:00:00",
    relatedMessageId: `user-${id}`,
  };
}

/** h1..h5 の履歴があり、selected 番目(0 始まり)を表示している状態 */
function stateSelecting(selected: number): GameState {
  const history = ["h1", "h2", "h3", "h4", "h5"].map(entry);
  return {
    ...defaultGameState,
    history,
    currentHistoryIndex: selected,
    currentImage: history[selected].imageUrl,
    transformationCount: 4,
  };
}

function remove(state: GameState, historyId: string, restored: string) {
  return gameReducer(state, {
    type: "REMOVE_HISTORY_ENTRY",
    payload: { historyId, restoredHistoryId: restored },
  });
}

describe("REMOVE_HISTORY_ENTRY", () => {
  it("最新を選んだまま最新を消すと、残った最新へ番号と画像が移る", () => {
    const next = remove(stateSelecting(4), "h5", "h4");

    expect(next.history.map((h) => h.id)).toEqual(["h1", "h2", "h3", "h4"]);
    expect(next.currentHistoryIndex).toBe(3);
    expect(next.currentImage).toBe(imageUrl("h4"));
    expect(next.transformationCount).toBe(3);
  });

  it("過去の画像を選んだまま最新を消すと、選んでいた画像のまま残る", () => {
    const next = remove(stateSelecting(2), "h5", "h4");

    expect(next.currentHistoryIndex).toBe(2);
    expect(next.history[next.currentHistoryIndex].id).toBe("h3");
    expect(next.currentImage).toBe(imageUrl("h3"));
  });

  it("選んでいる画像より前の履歴を消すと、番号だけ詰めて同じ画像を選び続ける", () => {
    const next = remove(stateSelecting(3), "h2", "h5");

    expect(next.currentHistoryIndex).toBe(2);
    expect(next.history[next.currentHistoryIndex].id).toBe("h4");
    expect(next.currentImage).toBe(imageUrl("h4"));
  });

  it("選んでいる途中の画像そのものを消すと、残った最新へ移る", () => {
    const next = remove(stateSelecting(1), "h2", "h5");

    expect(next.history[next.currentHistoryIndex].id).toBe("h5");
    expect(next.currentImage).toBe(imageUrl("h5"));
  });

  it("サーバーが戻した履歴が手元に無ければ、末尾へ移る", () => {
    const next = remove(stateSelecting(4), "h5", "");

    expect(next.currentHistoryIndex).toBe(3);
    expect(next.currentImage).toBe(imageUrl("h4"));
  });

  it("手元の履歴に無い履歴を消しても、選択は動かない", () => {
    const state = stateSelecting(2);
    const next = remove(state, "unknown", "h5");

    expect(next.history).toBe(state.history);
    expect(next.currentHistoryIndex).toBe(2);
    expect(next.currentImage).toBe(imageUrl("h3"));
  });

  it("手元に無い履歴の画像を表示していたら、残った最新の画像へ替える", () => {
    const state = { ...stateSelecting(4), currentImage: imageUrl("h6") };
    const next = remove(state, "h6", "h5");

    expect(next.currentHistoryIndex).toBe(4);
    expect(next.currentImage).toBe(imageUrl("h5"));
  });

  it("最後の 1 件を消すと、選択なしになる", () => {
    const state = {
      ...defaultGameState,
      history: [entry("h1")],
      currentHistoryIndex: 0,
      currentImage: imageUrl("h1"),
    };
    const next = remove(state, "h1", "");

    expect(next.history).toEqual([]);
    expect(next.currentHistoryIndex).toBe(-1);
  });
});
