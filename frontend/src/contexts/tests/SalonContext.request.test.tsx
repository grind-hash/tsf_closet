import { act, cleanup, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SalonProvider, useSalon } from "../SalonContext";

const mocks = vi.hoisted(() => ({
  requestSalonVisit: vi.fn(),
  applyRequestView: vi.fn(),
  addTotalCost: vi.fn(),
}));

vi.mock("../../apis/salon", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../apis/salon")>()),
  requestSalonVisit: mocks.requestSalonVisit,
}));
vi.mock("../SettingsContext", () => ({
  useSettings: () => ({
    state: { language: "ja", experimentalSalonEnabled: true },
    addTotalCost: mocks.addTotalCost,
  }),
}));
vi.mock("../GameContext", () => ({
  useGame: () => ({
    restoreSessionById: vi.fn(),
    clearSession: vi.fn(),
    applyRequestView: mocks.applyRequestView,
  }),
}));
vi.mock("../ChatContext", () => ({
  useChat: () => ({ clearMessages: vi.fn(), setInputText: vi.fn() }),
}));
vi.mock("../NotificationContext", () => ({
  useNotification: () => ({ showAchievementNotification: vi.fn() }),
}));
vi.mock("../../hooks/useSalonSoundEffects", () => ({
  useSalonSoundEffects: () => ({ play: vi.fn() }),
}));

const wrapper = ({ children }: { children: ReactNode }) => (
  <SalonProvider>{children}</SalonProvider>
);

async function failure(message: string, nextStage: "self" | "all_ages" | null) {
  const { SalonRequestError } = await import("../../apis/salon");
  return new SalonRequestError(message, nextStage);
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(cleanup);

describe("SalonContext: 依頼を聞く", () => {
  it("失敗で返った段階を覚え、次の操作でその段階から聞き直す", async () => {
    const { result } = renderHook(() => useSalon(), { wrapper });
    const request = { wish: "願い" };
    const run = { id: "run-1", visits: [] };
    mocks.requestSalonVisit
      .mockRejectedValueOnce(
        await failure("依頼を受け取れませんでした", "self"),
      )
      // 段階の無い失敗は、同じ段階をもう一度試す
      .mockRejectedValueOnce(await failure("依頼を受け取れませんでした", null))
      .mockRejectedValueOnce(
        await failure("依頼を受け取れませんでした", "all_ages"),
      )
      .mockResolvedValueOnce({ request, run, cost_usd: 0.002 });

    let asked: unknown = "unset";
    await act(async () => {
      asked = await result.current.requestVisit("run-1", "visit-1");
    });
    expect(asked).toBeNull();
    expect(result.current.error).toBe("依頼を受け取れませんでした");
    expect(result.current.requestRetry).toEqual({
      visitId: "visit-1",
      stage: "self",
    });

    await act(async () => {
      await result.current.requestVisit("run-1", "visit-1");
    });
    expect(result.current.requestRetry).toEqual({
      visitId: "visit-1",
      stage: "self",
    });

    await act(async () => {
      await result.current.requestVisit("run-1", "visit-1");
    });
    expect(result.current.requestRetry).toEqual({
      visitId: "visit-1",
      stage: "all_ages",
    });

    await act(async () => {
      asked = await result.current.requestVisit("run-1", "visit-1");
    });
    // 1 回の操作で送るのは 1 回。段階は 指定なし → self → self → all_ages
    expect(mocks.requestSalonVisit.mock.calls.map((call) => call[3])).toEqual([
      null,
      "self",
      "self",
      "all_ages",
    ]);
    expect(asked).toEqual(request);
    expect(result.current.requestRetry).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.activeRun).toEqual(run);
    expect(mocks.applyRequestView).toHaveBeenCalledWith(request);
    expect(mocks.addTotalCost).toHaveBeenCalledWith(0.002);
  });

  it("別のお客様の失敗の段階は持ち込まない", async () => {
    const { result } = renderHook(() => useSalon(), { wrapper });
    mocks.requestSalonVisit
      .mockRejectedValueOnce(await failure("失敗", "all_ages"))
      .mockResolvedValueOnce({
        request: { wish: "願い" },
        run: { id: "run-1", visits: [] },
        cost_usd: null,
      });

    await act(async () => {
      await result.current.requestVisit("run-1", "visit-1");
    });
    await act(async () => {
      await result.current.requestVisit("run-1", "visit-2");
    });

    expect(
      mocks.requestSalonVisit.mock.calls.map((call) => [call[1], call[3]]),
    ).toEqual([
      ["visit-1", null],
      ["visit-2", null],
    ]);
    expect(mocks.addTotalCost).not.toHaveBeenCalled();
  });
});
