import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import {
  fetchAdventureRun,
  startAdventureOpening,
  streamAdventureImage,
} from "../../apis/adventure";
import i18n from "../../i18n";
import {
  AdventureProvider,
  useAdventure,
  useAdventureStreamingNarrative,
} from "../AdventureContext";

type StreamEvent = { type: string; data: Record<string, unknown> };

const streamControl = vi.hoisted(() => ({
  onEvent: null as ((event: StreamEvent) => void) | null,
  finish: null as (() => void) | null,
  bodies: [] as unknown[],
}));

const notification = vi.hoisted(() => ({ show: vi.fn() }));

vi.mock("../NotificationContext", () => ({
  useNotification: () => ({ showNotification: notification.show }),
}));

// AdventureProvider は API 料金の累計加算と Anlas 確認判定のために
// SettingsContext を参照する。Provider 全体を立てずに最小のモックで賄う
const NOVELAI_SETTINGS: Record<string, unknown> = {
  imageProvider: "novelai",
  showCost: false,
  totalCost: 0,
};
const settingsMock = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  confirmImageBatch: vi.fn(async () => true),
}));
vi.mock("../SettingsContext", () => ({
  useSettings: () => ({
    state: settingsMock.state,
    addTotalCost: vi.fn(),
    nanogpt: { confirmImageBatch: settingsMock.confirmImageBatch },
  }),
}));

vi.mock("../../apis/adventure", () => ({
  streamAdventureTurn: vi.fn(
    (_runId: string, request: unknown, onEvent: (event: StreamEvent) => void) =>
      new Promise<void>((resolve) => {
        streamControl.bodies.push(request);
        streamControl.onEvent = onEvent;
        streamControl.finish = resolve;
      }),
  ),
  canActOnRun: (run: { status?: string; epilogue?: boolean } | null) =>
    run?.status === "active" || Boolean(run?.epilogue),
  fetchAdventureRun: vi.fn(async () => ({
    id: "run-1",
    preset: "romance",
    status: "active",
    turn_count: 2,
    turns: [],
    choices: [],
  })),
  fetchAdventureRuns: vi.fn(async () => []),
  fetchAdventureTemplates: vi.fn(async () => []),
  createAdventureRun: vi.fn(),
  deleteAdventureRun: vi.fn(),
  generateAdventureSetup: vi.fn(),
  normalizeAdventureImageUrl: (url: unknown) =>
    typeof url === "string" ? url : null,
  regenerateAdventureChoices: vi.fn(),
  startAdventureOpening: vi.fn(),
  streamAdventureImage: vi.fn(),
  updateAdventureRunSettings: vi.fn(),
}));

function StreamProbe() {
  const {
    activeRun,
    loadRun,
    submitTurn,
    drawNextImage,
    startOpening,
    phase,
    phaseStep,
    narrativeSettled,
  } = useAdventure();
  const streamingNarrative = useAdventureStreamingNarrative();
  return (
    <>
      <div data-testid="run">{activeRun?.id ?? "none"}</div>
      <div data-testid="turn-count">{activeRun?.turn_count ?? "none"}</div>
      <div data-testid="phase">{phase ?? "none"}</div>
      <div data-testid="phase-step">
        {phaseStep
          ? `${phaseStep.step}:${phaseStep.index}/${phaseStep.count}`
          : "none"}
      </div>
      <div data-testid="narrative">{streamingNarrative}</div>
      <div data-testid="narrative-settled">
        {narrativeSettled ? "yes" : "no"}
      </div>
      <div data-testid="pending-steps">
        {(activeRun?.pending_image_steps ?? []).join(",")}
      </div>
      <div data-testid="background">
        {activeRun?.background_image_url ?? "none"}
      </div>
      <button type="button" onClick={drawNextImage}>
        draw
      </button>
      <div data-testid="opening-pending">
        {activeRun?.opening_pending ? "yes" : "no"}
      </div>
      <button type="button" onClick={() => void startOpening()}>
        start
      </button>
      <div data-testid="inventory">
        {(activeRun?.inventory?.items ?? []).map((item) => item.name).join("|")}
      </div>
      <button
        type="button"
        onClick={() =>
          void submitTurn("黒いブラを渡す", "item_action", {
            itemAction: { item_id: "i1", action: "give", target: "美咲" },
          })
        }
      >
        item
      </button>
      <button type="button" onClick={() => void loadRun("run-1")}>
        load
      </button>
      <button
        type="button"
        onClick={() => void submitTurn("観察する", "free_text")}
      >
        submit
      </button>
    </>
  );
}

async function startTurnStream() {
  render(
    <AdventureProvider>
      <StreamProbe />
    </AdventureProvider>,
  );
  act(() => {
    screen.getByRole("button", { name: "load" }).click();
  });
  await waitFor(() =>
    expect(screen.getByTestId("run").textContent).toBe("run-1"),
  );
  act(() => {
    screen.getByRole("button", { name: "submit" }).click();
  });
  await waitFor(() => expect(streamControl.onEvent).not.toBeNull());
}

type LoadedRun = Awaited<ReturnType<typeof fetchAdventureRun>>;

function baseRun(): LoadedRun {
  return {
    id: "run-1",
    preset: "romance",
    status: "active",
    turn_count: 2,
    turns: [],
    choices: [],
  } as unknown as LoadedRun;
}

/** 本文と判定を 1 回で作った手番のあと(絵のタグがまだ無い) */
function unreadRun(): LoadedRun {
  return {
    ...baseRun(),
    pending_image_steps: ["background"],
    pending_images_unread: true,
  };
}

async function loadRunOnly() {
  render(
    <AdventureProvider>
      <StreamProbe />
    </AdventureProvider>,
  );
  act(() => {
    screen.getByRole("button", { name: "load" }).click();
  });
  await waitFor(() =>
    expect(screen.getByTestId("run").textContent).toBe("run-1"),
  );
}

async function finishTurnStream() {
  act(() => {
    streamControl.finish?.();
  });
  await waitFor(() =>
    expect(screen.getByTestId("phase").textContent).toBe("none"),
  );
}

describe("AdventureContext turn stream", () => {
  beforeEach(async () => {
    settingsMock.state = { ...NOVELAI_SETTINGS };
    await i18n.changeLanguage("ja");
    streamControl.onEvent = null;
    streamControl.finish = null;
    streamControl.bodies = [];
    notification.show.mockClear();
    vi.mocked(streamAdventureImage).mockReset();
    vi.mocked(startAdventureOpening).mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("trims leading whitespace only while the narrative is empty", async () => {
    await startTurnStream();

    act(() => {
      streamControl.onEvent?.({
        type: "narrative_chunk",
        data: { chunk: "\n\n扉が開いた。" },
      });
    });
    expect(screen.getByTestId("narrative").textContent).toBe("扉が開いた。");

    // 蓄積後のチャンクは意図的な改行を含めてそのまま連結する
    act(() => {
      streamControl.onEvent?.({
        type: "narrative_chunk",
        data: { chunk: "\n\n続きの文。" },
      });
    });
    expect(screen.getByTestId("narrative").textContent).toBe(
      "扉が開いた。\n\n続きの文。",
    );

    await finishTurnStream();
  });

  it("marks the narrative settled at narrative_done until the stream ends", async () => {
    await startTurnStream();
    const settled = () => screen.getByTestId("narrative-settled").textContent;
    expect(settled()).toBe("no");

    act(() => {
      streamControl.onEvent?.({
        type: "narrative_chunk",
        data: { chunk: "扉が開いた。" },
      });
    });
    expect(settled()).toBe("no");

    // 本文の確定と同じレンダーで settled になる(先読み読み上げが全文を読めるように)
    act(() => {
      streamControl.onEvent?.({
        type: "narrative_done",
        data: { narrative: "扉が開いた。" },
      });
    });
    expect(settled()).toBe("yes");
    expect(screen.getByTestId("narrative").textContent).toBe("扉が開いた。");

    // turn 到着後も保持する(到着時の読み上げが先読み済みを判定できるように)
    act(() => {
      streamControl.onEvent?.({
        type: "turn",
        data: {
          id: "turn-3",
          turn_number: 3,
          user_input: "観察する",
          input_kind: "free_text",
          narrative: "扉が開いた。",
          choices: [],
        },
      });
    });
    expect(settled()).toBe("yes");
    expect(screen.getByTestId("turn-count").textContent).toBe("3");

    await finishTurnStream();
    expect(settled()).toBe("no");
  });

  it("tracks image generation sub-steps from status events", async () => {
    await startTurnStream();

    act(() => {
      streamControl.onEvent?.({
        type: "status",
        data: { phase: "clue_check" },
      });
    });
    expect(screen.getByTestId("phase").textContent).toBe("clue_check");
    expect(screen.getByTestId("phase-step").textContent).toBe("none");

    act(() => {
      streamControl.onEvent?.({
        type: "status",
        data: {
          phase: "image_generation",
          step: "portrait",
          step_index: 1,
          step_count: 2,
        },
      });
    });
    expect(screen.getByTestId("phase-step").textContent).toBe("portrait:1/2");

    act(() => {
      streamControl.onEvent?.({
        type: "status",
        data: {
          phase: "image_generation",
          step: "composite",
          step_index: 2,
          step_count: 2,
        },
      });
    });
    expect(screen.getByTestId("phase-step").textContent).toBe("composite:2/2");

    await finishTurnStream();
  });

  it("merges the inventory from the turn event", async () => {
    await startTurnStream();

    act(() => {
      streamControl.onEvent?.({
        type: "turn",
        data: {
          id: "turn-3",
          turn_number: 3,
          user_input: "観察する",
          input_kind: "free_text",
          narrative: "美咲は黒いブラを差し出した。",
          choices: [],
          inventory: {
            items: [
              {
                id: "i1",
                name: "黒いブラ",
                category: "underwear",
                tags: [],
                quantity: 1,
                worn: false,
                capabilities: ["give", "wear", "discard"],
                obtained_from: "character:美咲",
                obtained_turn: 3,
              },
            ],
            log: [],
          },
          world_events_applied: [],
        },
      });
    });
    expect(screen.getByTestId("inventory").textContent).toBe("黒いブラ");

    await finishTurnStream();
  });

  it("sends item_action with the turn request", async () => {
    render(
      <AdventureProvider>
        <StreamProbe />
      </AdventureProvider>,
    );
    act(() => {
      screen.getByRole("button", { name: "load" }).click();
    });
    await waitFor(() =>
      expect(screen.getByTestId("run").textContent).toBe("run-1"),
    );
    act(() => {
      screen.getByRole("button", { name: "item" }).click();
    });
    await waitFor(() => expect(streamControl.onEvent).not.toBeNull());
    expect(streamControl.bodies[0]).toMatchObject({
      input_kind: "item_action",
      user_input: "黒いブラを渡す",
      item_action: { item_id: "i1", action: "give", target: "美咲" },
    });

    await finishTurnStream();
  });

  it("keeps the partner sub-step (対面会話 mode has no portrait step)", async () => {
    await startTurnStream();

    act(() => {
      streamControl.onEvent?.({
        type: "status",
        data: {
          phase: "image_generation",
          step: "partner",
          step_index: 1,
          step_count: 1,
        },
      });
    });
    expect(screen.getByTestId("phase-step").textContent).toBe("partner:1/1");

    await finishTurnStream();
  });

  it("NovelAI: 手番で残した絵を、描く操作 1 回につき 1 枚ずつ描く", async () => {
    vi.mocked(streamAdventureImage).mockImplementation(
      async (_runId, _options, onEvent) => {
        onEvent({ type: "background_image", data: { image_url: "/bg.png" } });
        onEvent({ type: "images_pending", data: { steps: ["composite"] } });
      },
    );
    await startTurnStream();
    act(() => {
      streamControl.onEvent?.({
        type: "images_pending",
        data: { steps: ["background", "composite", "unknown"] },
      });
    });
    expect(screen.getByTestId("pending-steps").textContent).toBe(
      "background,composite",
    );
    // 手番の後に取り直す run にも、描く順が載っている
    vi.mocked(fetchAdventureRun).mockResolvedValueOnce({
      id: "run-1",
      preset: "romance",
      status: "active",
      turn_count: 3,
      turns: [],
      choices: [],
      pending_image_steps: ["background", "composite"],
    } as unknown as Awaited<ReturnType<typeof fetchAdventureRun>>);
    await finishTurnStream();
    await waitFor(() =>
      expect(screen.getByTestId("turn-count").textContent).toBe("3"),
    );
    expect(screen.getByTestId("pending-steps").textContent).toBe(
      "background,composite",
    );
    const fetchCalls = vi.mocked(fetchAdventureRun).mock.calls.length;

    act(() => {
      screen.getByRole("button", { name: "draw" }).click();
    });
    await waitFor(() =>
      expect(vi.mocked(fetchAdventureRun).mock.calls.length).toBe(
        fetchCalls + 1,
      ),
    );
    expect(vi.mocked(streamAdventureImage)).toHaveBeenCalledTimes(1);
    expect(vi.mocked(streamAdventureImage).mock.calls[0][1]).toEqual({
      redraw_from_reference: false,
      target: "next",
    });
    expect(notification.show).not.toHaveBeenCalled();
  });

  it("タグがまだ無い絵の 1 回目は、場面の読み取りとして進捗を出す", async () => {
    let finishDraw: (() => void) | null = null;
    vi.mocked(streamAdventureImage).mockImplementation(
      (_runId, _options, onEvent) =>
        new Promise<void>((resolve) => {
          // サーバは最初に画像工程の status を送るが、読み取り中の表示は保つ
          onEvent({ type: "status", data: { phase: "image_generation" } });
          finishDraw = resolve;
        }),
    );
    vi.mocked(fetchAdventureRun).mockResolvedValueOnce(unreadRun());
    await loadRunOnly();
    expect(screen.getByTestId("pending-steps").textContent).toBe("background");

    // 読み取った結果、描く絵が無かった(場面が変わっていない)
    vi.mocked(fetchAdventureRun).mockResolvedValueOnce({
      ...unreadRun(),
      pending_image_steps: [],
      pending_images_unread: false,
    });
    act(() => {
      screen.getByRole("button", { name: "draw" }).click();
    });
    await waitFor(() =>
      expect(screen.getByTestId("phase").textContent).toBe("scene_read"),
    );
    act(() => {
      finishDraw?.();
    });
    await waitFor(() =>
      expect(screen.getByTestId("phase").textContent).toBe("none"),
    );
    expect(screen.getByTestId("pending-steps").textContent).toBe("");
    expect(notification.show).toHaveBeenCalledWith(
      "info",
      "場面を読み取りました。この場面で描き直す絵はありませんでした。",
    );
  });

  it("恋愛シミュレーション: 「物語を始める」まで手番を送らず、押すと開幕を作る", async () => {
    vi.mocked(fetchAdventureRun).mockResolvedValueOnce({
      ...baseRun(),
      opening_pending: true,
    });
    vi.mocked(startAdventureOpening).mockResolvedValue({
      ...baseRun(),
      opening_pending: false,
      pending_image_steps: ["background", "portrait", "partner"],
      pending_images_unread: true,
    });
    await loadRunOnly();
    expect(screen.getByTestId("opening-pending").textContent).toBe("yes");

    act(() => {
      screen.getByRole("button", { name: "submit" }).click();
    });
    expect(streamControl.bodies).toHaveLength(0);

    act(() => {
      screen.getByRole("button", { name: "start" }).click();
    });
    await waitFor(() =>
      expect(screen.getByTestId("opening-pending").textContent).toBe("no"),
    );
    expect(vi.mocked(startAdventureOpening)).toHaveBeenCalledTimes(1);
    expect(vi.mocked(startAdventureOpening)).toHaveBeenCalledWith("run-1");
    expect(screen.getByTestId("pending-steps").textContent).toBe(
      "background,portrait,partner",
    );
    expect(screen.getByTestId("phase").textContent).toBe("none");
  });
});

describe("AdventureContext: NanoGPT のまとめて生成する前の確認", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("ja");
    settingsMock.state = { ...NOVELAI_SETTINGS, imageProvider: "nanogpt" };
    settingsMock.confirmImageBatch.mockReset();
    streamControl.onEvent = null;
    streamControl.finish = null;
    streamControl.bodies = [];
    vi.mocked(startAdventureOpening).mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("手番は最大の枚数を確かめてから送り、やめたら送らない", async () => {
    settingsMock.confirmImageBatch.mockResolvedValueOnce(false);
    await loadRunOnly();
    act(() => {
      screen.getByRole("button", { name: "submit" }).click();
    });
    await waitFor(() =>
      expect(settingsMock.confirmImageBatch).toHaveBeenCalledTimes(1),
    );
    // romance: 主人公の立ち絵・攻略対象の立ち絵・背景
    expect(settingsMock.confirmImageBatch).toHaveBeenCalledWith(3, {
      upTo: true,
    });
    expect(streamControl.bodies).toHaveLength(0);

    settingsMock.confirmImageBatch.mockResolvedValueOnce(true);
    act(() => {
      screen.getByRole("button", { name: "submit" }).click();
    });
    await waitFor(() => expect(streamControl.bodies).toHaveLength(1));
    await finishTurnStream();
  });

  it("開幕は最大の枚数を確かめてから始め、やめたら始めない", async () => {
    vi.mocked(fetchAdventureRun).mockResolvedValueOnce({
      ...baseRun(),
      opening_pending: true,
    });
    vi.mocked(startAdventureOpening).mockResolvedValue({
      ...baseRun(),
      opening_pending: false,
    });
    settingsMock.confirmImageBatch.mockResolvedValueOnce(false);
    await loadRunOnly();
    act(() => {
      screen.getByRole("button", { name: "start" }).click();
    });
    await waitFor(() =>
      expect(settingsMock.confirmImageBatch).toHaveBeenCalledWith(3, {
        upTo: true,
      }),
    );
    expect(vi.mocked(startAdventureOpening)).not.toHaveBeenCalled();
    expect(screen.getByTestId("opening-pending").textContent).toBe("yes");

    settingsMock.confirmImageBatch.mockResolvedValueOnce(true);
    act(() => {
      screen.getByRole("button", { name: "start" }).click();
    });
    await waitFor(() =>
      expect(screen.getByTestId("opening-pending").textContent).toBe("no"),
    );
    expect(vi.mocked(startAdventureOpening)).toHaveBeenCalledTimes(1);
  });
});
