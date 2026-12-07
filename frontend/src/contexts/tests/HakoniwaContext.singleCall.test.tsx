import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { HakoniwaEvent, HakoniwaWorld } from "../../apis/hakoniwa";
import { HakoniwaProvider, useHakoniwa } from "../HakoniwaContext";

const mocks = vi.hoisted(() => ({
  confirmImageBatch: vi.fn(async () => true),
  fetchHakoniwaWorld: vi.fn(),
  fetchHakoniwaChat: vi.fn(),
  chatHakoniwaResident: vi.fn(),
  createHakoniwaDirectedEvent: vi.fn(),
  planHakoniwaEventLooks: vi.fn(),
  applyHakoniwaEventLook: vi.fn(),
  continueHakoniwaEvent: vi.fn(),
  generateHakoniwaSceneImage: vi.fn(),
  generateHakoniwaAvatar: vi.fn(),
  updateHakoniwaSettings: vi.fn(),
  planHakoniwaMemoLook: vi.fn(),
  confrontHakoniwaWorld: vi.fn(),
  watchHakoniwaReaction: vi.fn(),
  fuseHakoniwaResidents: vi.fn(),
  releaseHakoniwaFusion: vi.fn(),
  planHakoniwaMemoFusion: vi.fn(),
  applyHakoniwaMemoFusion: vi.fn(),
  settings: { value: {} as Record<string, unknown> },
}));

vi.mock("../../apis/hakoniwa", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../apis/hakoniwa")>()),
  fetchHakoniwaWorld: mocks.fetchHakoniwaWorld,
  fetchHakoniwaChat: mocks.fetchHakoniwaChat,
  chatHakoniwaResident: mocks.chatHakoniwaResident,
  createHakoniwaDirectedEvent: mocks.createHakoniwaDirectedEvent,
  planHakoniwaEventLooks: mocks.planHakoniwaEventLooks,
  applyHakoniwaEventLook: mocks.applyHakoniwaEventLook,
  continueHakoniwaEvent: mocks.continueHakoniwaEvent,
  generateHakoniwaSceneImage: mocks.generateHakoniwaSceneImage,
  generateHakoniwaAvatar: mocks.generateHakoniwaAvatar,
  updateHakoniwaSettings: mocks.updateHakoniwaSettings,
  planHakoniwaMemoLook: mocks.planHakoniwaMemoLook,
  confrontHakoniwaWorld: mocks.confrontHakoniwaWorld,
  watchHakoniwaReaction: mocks.watchHakoniwaReaction,
  fuseHakoniwaResidents: mocks.fuseHakoniwaResidents,
  releaseHakoniwaFusion: mocks.releaseHakoniwaFusion,
  planHakoniwaMemoFusion: mocks.planHakoniwaMemoFusion,
  applyHakoniwaMemoFusion: mocks.applyHakoniwaMemoFusion,
}));
vi.mock("../../apis/anlas", () => ({
  fetchAnlasBalance: vi.fn().mockResolvedValue(null),
}));
vi.mock("../SettingsContext", () => ({
  useSettings: () => ({
    state: mocks.settings.value,
    addTotalCost: vi.fn(),
    setAnlasBalance: vi.fn(),
    nanogpt: { confirmImageBatch: mocks.confirmImageBatch },
  }),
}));
vi.mock("../NotificationContext", () => ({
  useNotification: () => ({
    showNotification: vi.fn(),
    showAchievementNotification: vi.fn(),
  }),
}));

const wrapper = ({ children }: { children: ReactNode }) => (
  <HakoniwaProvider>{children}</HakoniwaProvider>
);

function makeWorld(overrides: Partial<HakoniwaWorld> = {}): HakoniwaWorld {
  return {
    id: "w1",
    name: "星屑荘",
    day: 1,
    residents: [{ id: "aoi", name: "アオイ" }],
    events: [],
    image_model_effective: "nai-diffusion-4-5-full",
    world_memo: "",
    memo_look_planned: false,
    pending_reactions: [],
    ...overrides,
  } as unknown as HakoniwaWorld;
}

function makeEvent(id: string): HakoniwaEvent {
  return { id, title: id, participants: ["aoi"] } as unknown as HakoniwaEvent;
}

/** 文章も絵も NovelAI だけの構成。loaded=false は設定を読み込む前 */
function useSetup({ loaded = true, auxLimited = true } = {}) {
  mocks.settings.value = {
    language: "ja",
    imageProvider: "novelai",
    anlasBalance: null,
    userSettingsLoaded: loaded,
    novelaiAutoGenerationEnabled: false,
    novelaiMainTextLimited: auxLimited,
    novelaiAuxTextLimited: auxLimited,
  };
}

async function openWorld(world: HakoniwaWorld = makeWorld()) {
  mocks.fetchHakoniwaWorld.mockResolvedValue(world);
  const rendered = renderHook(() => useHakoniwa(), { wrapper });
  await act(async () => {
    await rendered.result.current.openWorld(world.id);
  });
  return rendered;
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(cleanup);

describe("HakoniwaContext: 1 回の操作で文章 1 回", () => {
  it("出来事の指示は、立ち絵の変更を同じ操作につなげない", async () => {
    useSetup();
    const { result } = await openWorld();
    const scene = makeEvent("e1");
    mocks.createHakoniwaDirectedEvent.mockResolvedValue({
      world: makeWorld({ events: [scene] }),
      new_events: [scene],
      cost_usd: null,
    });

    act(() => {
      result.current.directEvent(
        "aoi",
        {
          instruction: "散歩する",
          scope: "solo",
          partnerIds: [],
          location: null,
        },
        true,
      );
    });
    await waitFor(() => expect(result.current.advEventId).toBe("e1"));

    expect(mocks.createHakoniwaDirectedEvent).toHaveBeenCalledTimes(1);
    expect(mocks.planHakoniwaEventLooks).not.toHaveBeenCalled();

    // あとから押すと、姿の変化を 1 回だけ決め、描くのは 1 人ずつの順番待ちにする
    mocks.planHakoniwaEventLooks.mockResolvedValue({
      world: makeWorld({ events: [{ ...scene, looks_planned: true }] }),
      changes: [{ resident_id: "aoi", description: "着替えた" }],
      cost_usd: null,
    });
    act(() => {
      result.current.changeLooksAfterEvent("e1");
    });
    await waitFor(() => expect(result.current.drawQueue?.total).toBe(1));
    expect(mocks.planHakoniwaEventLooks).toHaveBeenCalledTimes(1);
  });

  it("設定を読み込む前は、制限があるものとして自動の生成をつなげない", async () => {
    useSetup({ loaded: false, auxLimited: false });
    const { result } = await openWorld();
    expect(result.current.auxTextOnClick).toBe(true);
    const scene = makeEvent("e1");
    mocks.createHakoniwaDirectedEvent.mockResolvedValue({
      world: makeWorld({ events: [scene] }),
      new_events: [scene],
      cost_usd: null,
    });
    mocks.updateHakoniwaSettings.mockResolvedValue(
      makeWorld({ world_memo: "みんな制服" }),
    );

    act(() => {
      result.current.directEvent(
        "aoi",
        {
          instruction: "散歩する",
          scope: "solo",
          partnerIds: [],
          location: null,
        },
        true,
      );
    });
    await waitFor(() => expect(result.current.advEventId).toBe("e1"));
    await act(async () => {
      await result.current.setWorldMemo("みんな制服");
    });

    expect(mocks.planHakoniwaEventLooks).not.toHaveBeenCalled();
    expect(mocks.planHakoniwaMemoLook).not.toHaveBeenCalled();
  });

  it("制限の無い構成では、出来事に続けて姿の変化を決め、メモの保存で姿を確かめる", async () => {
    useSetup({ auxLimited: false });
    mocks.settings.value.imageProvider = "openrouter";
    const { result } = await openWorld();
    expect(result.current.auxTextOnClick).toBe(false);
    const scene = makeEvent("e1");
    mocks.createHakoniwaDirectedEvent.mockResolvedValue({
      world: makeWorld({ events: [scene] }),
      new_events: [scene],
      cost_usd: null,
    });
    mocks.planHakoniwaEventLooks.mockResolvedValue({
      world: makeWorld({ events: [scene] }),
      changes: [],
      cost_usd: null,
    });
    mocks.updateHakoniwaSettings.mockResolvedValue(
      makeWorld({ world_memo: "みんな制服" }),
    );
    mocks.planHakoniwaMemoLook.mockResolvedValue({
      world: makeWorld({ world_memo: "みんな制服", memo_look_planned: true }),
      changes_look: false,
      cost_usd: null,
    });

    act(() => {
      result.current.directEvent(
        "aoi",
        {
          instruction: "散歩する",
          scope: "solo",
          partnerIds: [],
          location: null,
        },
        true,
      );
    });
    await waitFor(() => expect(result.current.advEventId).toBe("e1"));
    await act(async () => {
      await result.current.setWorldMemo("みんな制服");
    });

    expect(mocks.planHakoniwaEventLooks).toHaveBeenCalledTimes(1);
    expect(mocks.planHakoniwaMemoLook).toHaveBeenCalledTimes(1);
  });

  it("融合は 1 回送るだけで、融合した住民を選び、反応は「反応を見る」に残す", async () => {
    useSetup();
    const { result } = await openWorld(
      makeWorld({
        residents: [
          { id: "aoi", name: "アオイ" },
          { id: "ren", name: "レン" },
        ],
      } as Partial<HakoniwaWorld>),
    );
    const fused = makeEvent("f1");
    const pending = {
      id: "r1",
      resident_id: "fusion_1",
      kind: "fusion" as const,
      change_text: "",
    };
    mocks.fuseHakoniwaResidents.mockResolvedValue({
      world: makeWorld({
        residents: [{ id: "fusion_1", name: "アオイ" }],
        former_residents: [
          { id: "aoi", name: "アオイ", avatar_url: null },
          { id: "ren", name: "レン", avatar_url: null },
        ],
        events: [fused],
        pending_reactions: [pending],
      } as Partial<HakoniwaWorld>),
      new_events: [fused],
      resident_id: "fusion_1",
      image_failed: false,
      cost_usd: null,
    });

    act(() => {
      result.current.fuse("aoi", {
        partnerIds: ["ren"],
        instruction: "",
        weights: null,
      });
    });
    await waitFor(() =>
      expect(result.current.selectedResidentId).toBe("fusion_1"),
    );

    expect(mocks.fuseHakoniwaResidents).toHaveBeenCalledTimes(1);
    expect(mocks.watchHakoniwaReaction).not.toHaveBeenCalled();
    expect(result.current.playbackQueue.map((item) => item.id)).toEqual(["f1"]);
    // 融合でいなくなった住民の名前も、年代記や ADV のために引ける
    expect(result.current.residentName("ren")).toBe("レン");
    expect(result.current.residentName("nobody")).toBeNull();
  });

  it("メモの保存: 制限のある構成では融合を読み取らず、制限が無ければ姿の確認より先に 1 回読み取る", async () => {
    const saved = makeWorld({
      world_memo: "アオイとレンは融合している",
      memo_fusion: { planned: false, groups: [] },
    } as Partial<HakoniwaWorld>);
    const read = makeWorld({
      world_memo: "アオイとレンは融合している",
      memo_look_planned: true,
      memo_fusion: { planned: true, groups: [] },
    } as Partial<HakoniwaWorld>);

    useSetup();
    const limited = await openWorld();
    mocks.updateHakoniwaSettings.mockResolvedValue(saved);
    await act(async () => {
      await limited.result.current.setWorldMemo("アオイとレンは融合している");
    });
    expect(mocks.planHakoniwaMemoFusion).not.toHaveBeenCalled();
    limited.unmount();

    useSetup({ auxLimited: false });
    mocks.settings.value.imageProvider = "openrouter";
    const free = await openWorld();
    mocks.planHakoniwaMemoFusion.mockResolvedValue({
      world: read,
      cost_usd: null,
    });
    await act(async () => {
      await free.result.current.setWorldMemo("アオイとレンは融合している");
    });
    expect(mocks.planHakoniwaMemoFusion).toHaveBeenCalledTimes(1);
    // 読み取った世界ではメモの姿も確かめ済みなので、姿の確認は送らない
    expect(mocks.planHakoniwaMemoLook).not.toHaveBeenCalled();
    expect(free.result.current.world?.memo_fusion?.planned).toBe(true);
  });

  it("続きの指示は、場面の絵を同じ操作につなげない", async () => {
    useSetup();
    const first = makeEvent("e1");
    const { result } = await openWorld(makeWorld({ events: [first] }));
    const next = makeEvent("e2");
    mocks.continueHakoniwaEvent.mockResolvedValue({
      world: makeWorld({ events: [first, next] }),
      new_events: [next],
      cost_usd: null,
    });

    act(() => {
      result.current.continueEvent("e1", "そのまま続ける", true);
    });
    await waitFor(() => expect(result.current.advEventId).toBe("e2"));

    expect(mocks.continueHakoniwaEvent).toHaveBeenCalledTimes(1);
    expect(mocks.generateHakoniwaSceneImage).not.toHaveBeenCalled();
  });

  it("返事と同じ生成で変身の依頼と分かったら、返事を残して「描く」で送り直す", async () => {
    useSetup();
    const { result } = await openWorld();
    mocks.fetchHakoniwaChat.mockResolvedValue([]);
    act(() => {
      result.current.openChat("aoi");
    });
    await waitFor(() => expect(mocks.fetchHakoniwaChat).toHaveBeenCalled());

    const replied = [
      { role: "player", text: "メイド服が似合いそう" },
      { role: "resident", text: "着てみようかな" },
    ];
    mocks.chatHakoniwaResident.mockResolvedValueOnce({
      world: makeWorld(),
      reply: "着てみようかな",
      history: replied,
      new_events: [],
      alteration: {
        kind: "transform",
        needs_confirmation: true,
        instruction: "メイド服",
      },
      cost_usd: null,
    });

    await act(async () => {
      await result.current.sendChat("メイド服が似合いそう");
    });

    // 1 回目は絵を描かず、返事を会話に残して「描く」の順番待ちを出す
    expect(mocks.chatHakoniwaResident).toHaveBeenCalledTimes(1);
    expect(result.current.chatHistory).toEqual(replied);
    expect(result.current.drawQueue?.total).toBe(1);

    const pending = {
      id: "r1",
      resident_id: "aoi",
      kind: "transform" as const,
      change_text: "メイド服",
    };
    mocks.chatHakoniwaResident.mockResolvedValueOnce({
      world: makeWorld({ pending_reactions: [pending] }),
      reply: null,
      history: [...replied, { role: "system", text: "アオイは変身した" }],
      new_events: [],
      alteration: { kind: "transform", needs_confirmation: false },
      cost_usd: null,
    });
    await act(async () => {
      await result.current.drawNext();
    });

    // 送り直しでは、発言をもう一度記録させない
    expect(mocks.chatHakoniwaResident).toHaveBeenCalledTimes(2);
    expect(mocks.chatHakoniwaResident.mock.calls[1][2]).toMatchObject({
      confirmed_instruction: "メイド服",
      message_recorded: true,
    });
    expect(result.current.world?.pending_reactions).toEqual([pending]);
  });

  it("反応を見る: 会話中の住民なら会話に足し、出来事は会話を閉じてから再生する", async () => {
    useSetup();
    const pending = {
      id: "r1",
      resident_id: "aoi",
      kind: "transform" as const,
      change_text: "メイド服",
    };
    const { result } = await openWorld(
      makeWorld({ pending_reactions: [pending] }),
    );
    mocks.fetchHakoniwaChat.mockResolvedValue([]);
    act(() => {
      result.current.openChat("aoi");
    });
    await waitFor(() => expect(mocks.fetchHakoniwaChat).toHaveBeenCalled());

    const reaction = makeEvent("e9");
    const history = [
      { role: "resident", kind: "alteration_reaction", text: "えっ…？" },
    ];
    mocks.watchHakoniwaReaction.mockResolvedValue({
      world: makeWorld({ events: [reaction] }),
      new_events: [reaction],
      resident_id: "aoi",
      history,
      cost_usd: null,
    });
    await act(async () => {
      await result.current.watchReaction("r1");
    });

    expect(mocks.watchHakoniwaReaction).toHaveBeenCalledWith("w1", "r1", "ja");
    expect(result.current.chatHistory).toEqual(history);
    expect(result.current.playbackQueue).toEqual([]);
    expect(result.current.world?.pending_reactions).toEqual([]);

    act(() => {
      result.current.closeChat();
    });
    expect(result.current.playbackQueue).toEqual([reaction]);
  });

  it("反応を見る・対面を見る: 部屋では、できた出来事をそのまま再生する", async () => {
    useSetup();
    const { result } = await openWorld();
    const reaction = makeEvent("e9");
    mocks.watchHakoniwaReaction.mockResolvedValue({
      world: makeWorld({ events: [reaction] }),
      new_events: [reaction],
      resident_id: "aoi",
      history: null,
      cost_usd: null,
    });
    await act(async () => {
      await result.current.watchReaction("r1");
    });
    expect(result.current.playbackQueue).toEqual([reaction]);

    const confrontation = makeEvent("e10");
    mocks.confrontHakoniwaWorld.mockResolvedValue({
      world: makeWorld({ events: [reaction, confrontation] }),
      new_events: [confrontation],
      cost_usd: null,
    });
    await act(async () => {
      await result.current.watchConfrontation();
    });
    expect(mocks.confrontHakoniwaWorld).toHaveBeenCalledTimes(1);
    expect(result.current.playbackQueue).toEqual([reaction, confrontation]);
  });

  describe("NanoGPT: まとめて生成する前の確認", () => {
    const residents = [
      { id: "aoi", name: "アオイ" },
      { id: "rin", name: "リン" },
    ];

    beforeEach(() => {
      useSetup({ auxLimited: false });
      mocks.settings.value.imageProvider = "nanogpt";
    });

    /** 2 人の姿が変わる出来事を指示する */
    async function directEventWithTwoLooks() {
      const world = makeWorld({ residents } as Partial<HakoniwaWorld>);
      const rendered = await openWorld(world);
      const scene = makeEvent("e1");
      mocks.createHakoniwaDirectedEvent.mockResolvedValue({
        world: { ...world, events: [scene] },
        new_events: [scene],
        cost_usd: null,
      });
      mocks.planHakoniwaEventLooks.mockResolvedValue({
        world: { ...world, events: [{ ...scene, looks_planned: true }] },
        changes: [
          { resident_id: "aoi", description: "着替えた" },
          { resident_id: "rin", description: "着替えた" },
        ],
        cost_usd: null,
      });
      mocks.applyHakoniwaEventLook.mockResolvedValue({
        world: { ...world, events: [{ ...scene, looks_planned: true }] },
        cost_usd: null,
      });
      act(() => {
        rendered.result.current.directEvent(
          "aoi",
          {
            instruction: "服を交換する",
            scope: "selected",
            partnerIds: ["rin"],
            location: null,
          },
          true,
        );
      });
      return rendered;
    }

    it("続けると、決まった枚数を確かめてから全員ぶんを描いて場面を開く", async () => {
      mocks.confirmImageBatch.mockResolvedValue(true);
      const { result } = await directEventWithTwoLooks();
      await waitFor(() => expect(result.current.advEventId).toBe("e1"));

      expect(mocks.confirmImageBatch).toHaveBeenCalledWith(2);
      expect(mocks.applyHakoniwaEventLook).toHaveBeenCalledTimes(2);
      expect(result.current.drawQueue).toBeNull();
    });

    it("やめると、決めた姿の変化を捨てずに 1 人ずつ描ける順番待ちへ回す", async () => {
      mocks.confirmImageBatch.mockResolvedValue(false);
      const { result } = await directEventWithTwoLooks();
      await waitFor(() => expect(result.current.drawQueue?.total).toBe(2));

      expect(mocks.confirmImageBatch).toHaveBeenCalledWith(2);
      expect(mocks.applyHakoniwaEventLook).not.toHaveBeenCalled();
      // 場面は、描き終えるか閉じてから開く
      expect(result.current.advEventId).toBeNull();
      act(() => {
        result.current.closeDrawQueue();
      });
      expect(result.current.advEventId).toBe("e1");
    });

    it("立ち絵の無い住民をまとめて描く前に、枚数を確かめる", async () => {
      mocks.confirmImageBatch.mockResolvedValue(true);
      const world = makeWorld({ residents } as Partial<HakoniwaWorld>);
      mocks.generateHakoniwaAvatar.mockResolvedValue({ world, cost_usd: null });
      const { result } = await openWorld(world);
      act(() => {
        result.current.generateMissingAvatars();
      });
      await waitFor(() =>
        expect(mocks.generateHakoniwaAvatar).toHaveBeenCalledTimes(2),
      );
      expect(mocks.confirmImageBatch).toHaveBeenCalledWith(2);
    });

    it("呼び出し側のダイアログで枚数と残りを確かめ済みなら、確認を重ねない", async () => {
      const world = makeWorld({ residents } as Partial<HakoniwaWorld>);
      mocks.generateHakoniwaAvatar.mockResolvedValue({ world, cost_usd: null });
      const { result } = await openWorld(world);
      act(() => {
        result.current.generateMissingAvatars({ batchConfirmed: true });
      });
      await waitFor(() =>
        expect(mocks.generateHakoniwaAvatar).toHaveBeenCalledTimes(2),
      );
      expect(mocks.confirmImageBatch).not.toHaveBeenCalled();
    });
  });
});
