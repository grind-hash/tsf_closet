import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { HakoniwaWorld } from "../../apis/hakoniwa";
import { HakoniwaProvider, useHakoniwa } from "../HakoniwaContext";

const mocks = vi.hoisted(() => ({
  confirmImageBatch: vi.fn(async () => true),
  fetchHakoniwaWorld: vi.fn(),
  fetchHakoniwaCatalog: vi.fn(),
  settings: { value: {} as Record<string, unknown> },
}));

vi.mock("../../apis/hakoniwa", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../apis/hakoniwa")>()),
  fetchHakoniwaWorld: mocks.fetchHakoniwaWorld,
  fetchHakoniwaCatalog: mocks.fetchHakoniwaCatalog,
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

function setLanguage(language: "ja" | "en") {
  mocks.settings.value = {
    language,
    imageProvider: "novelai",
    anlasBalance: null,
    userSettingsLoaded: true,
    novelaiAutoGenerationEnabled: false,
    novelaiMainTextLimited: true,
    novelaiAuxTextLimited: true,
  };
}

/** 結果を返すタイミングをテスト側で決められる Promise */
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

async function openWorld() {
  setLanguage("ja");
  mocks.fetchHakoniwaWorld.mockResolvedValueOnce(makeWorld());
  const rendered = renderHook(() => useHakoniwa(), { wrapper });
  await act(async () => {
    await rendered.result.current.openWorld("w1");
  });
  return rendered;
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.fetchHakoniwaCatalog.mockResolvedValue({});
});

afterEach(cleanup);

describe("HakoniwaContext: 言語を切り替えたときの読み直し", () => {
  it("開いたままなら、新しい言語で読み直した世界を反映する", async () => {
    const { result, rerender } = await openWorld();
    mocks.fetchHakoniwaWorld.mockResolvedValueOnce(
      makeWorld({ name: "Stardust House" }),
    );

    setLanguage("en");
    rerender();

    await waitFor(() =>
      expect(result.current.world?.name).toBe("Stardust House"),
    );
    expect(mocks.fetchHakoniwaWorld).toHaveBeenLastCalledWith("w1", "en");
  });

  it("読み直しの途中で世界を閉じたら、遅れて届いた結果で開き直さない", async () => {
    const { result, rerender } = await openWorld();
    const pending = deferred<HakoniwaWorld>();
    mocks.fetchHakoniwaWorld.mockReturnValueOnce(pending.promise);

    setLanguage("en");
    rerender();
    await waitFor(() =>
      expect(mocks.fetchHakoniwaWorld).toHaveBeenLastCalledWith("w1", "en"),
    );

    act(() => {
      result.current.closeWorld();
    });
    await act(async () => {
      pending.resolve(makeWorld({ name: "Stardust House" }));
      await pending.promise;
    });

    expect(result.current.world).toBeNull();
  });

  it("読み直しの途中で別の世界を開いたら、遅れて届いた前の世界で上書きしない", async () => {
    const { result, rerender } = await openWorld();
    const pending = deferred<HakoniwaWorld>();
    mocks.fetchHakoniwaWorld.mockReturnValueOnce(pending.promise);

    setLanguage("en");
    rerender();
    await waitFor(() =>
      expect(mocks.fetchHakoniwaWorld).toHaveBeenLastCalledWith("w1", "en"),
    );

    mocks.fetchHakoniwaWorld.mockResolvedValueOnce(
      makeWorld({ id: "w2", name: "Moonlight House" }),
    );
    await act(async () => {
      await result.current.openWorld("w2");
    });
    await act(async () => {
      pending.resolve(makeWorld({ name: "Stardust House" }));
      await pending.promise;
    });

    expect(result.current.world?.id).toBe("w2");
  });

  it("言語を続けて切り替えたら、前の言語の遅れた結果で上書きしない", async () => {
    const { result, rerender } = await openWorld();
    const english = deferred<HakoniwaWorld>();
    mocks.fetchHakoniwaWorld.mockReturnValueOnce(english.promise);

    setLanguage("en");
    rerender();
    await waitFor(() =>
      expect(mocks.fetchHakoniwaWorld).toHaveBeenLastCalledWith("w1", "en"),
    );

    mocks.fetchHakoniwaWorld.mockResolvedValueOnce(
      makeWorld({ name: "星屑荘(再読込)" }),
    );
    setLanguage("ja");
    rerender();
    await waitFor(() =>
      expect(result.current.world?.name).toBe("星屑荘(再読込)"),
    );

    await act(async () => {
      english.resolve(makeWorld({ name: "Stardust House" }));
      await english.promise;
    });

    expect(result.current.world?.name).toBe("星屑荘(再読込)");
  });

  it("読み直しに失敗しても、開いている世界はそのまま残る", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { result, rerender } = await openWorld();
    mocks.fetchHakoniwaWorld.mockRejectedValueOnce(new Error("network"));

    setLanguage("en");
    rerender();

    await waitFor(() =>
      expect(warn).toHaveBeenCalledWith(
        "Failed to reload the hakoniwa world:",
        expect.any(Error),
      ),
    );
    expect(result.current.world?.name).toBe("星屑荘");
    warn.mockRestore();
  });
});
