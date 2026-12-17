import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { NanogptModels } from "../apis/nanogpt";
import { ApiError } from "../utils/http";
import { useNanogptSettings } from "./useNanogptSettings";

const api = vi.hoisted(() => ({
  deleteNanogptCustomModel: vi.fn(),
  fetchNanogptModels: vi.fn(),
  updateUserSettings: vi.fn(),
}));

vi.mock("../apis/nanogpt", () => ({
  deleteNanogptCustomModel: api.deleteNanogptCustomModel,
  fetchNanogptModels: api.fetchNanogptModels,
}));

vi.mock("../apis/settings", () => ({
  updateUserSettings: api.updateUserSettings,
}));

function makeSettings() {
  return {
    state: {
      userSettingsLoaded: true,
      nanogptTextModel: "model-a" as string | null,
      nanogptImageModel: "image-a" as string | null,
    },
    nanogpt: { consentRequired: false, consentGiven: true },
    syncNanogptStatus: vi.fn(
      (data: { nanogpt_text_model?: string; nanogpt_image_model?: string }) => {
        if (data.nanogpt_text_model) {
          settings.value.state.nanogptTextModel = data.nanogpt_text_model;
        }
      },
    ),
  };
}

const settings = vi.hoisted(() => ({
  value: null as unknown as ReturnType<typeof makeSettings>,
}));

vi.mock("../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

const MODELS: NanogptModels = {
  text_models: [],
  image_models: [],
  default_text_model: "model-a",
  default_image_model: "image-a",
  vision_model: "model-a",
};

beforeEach(() => {
  settings.value = makeSettings();
  api.fetchNanogptModels.mockReset();
  api.fetchNanogptModels.mockResolvedValue(MODELS);
  api.updateUserSettings.mockReset();
  api.deleteNanogptCustomModel.mockReset();
});

describe("useNanogptSettings", () => {
  it("同意の前は、NanoGPT へ問い合わせない指定で一覧を読む", async () => {
    settings.value.nanogpt.consentGiven = false;
    const { result } = renderHook(() => useNanogptSettings());
    await waitFor(() => expect(result.current.models).not.toBeNull());
    expect(api.fetchNanogptModels).toHaveBeenCalledWith(false);
  });

  it("同意が済んでいれば、NanoGPT の一覧の単価で読む", async () => {
    const { result } = renderHook(() => useNanogptSettings());
    await waitFor(() => expect(result.current.models).not.toBeNull());
    expect(api.fetchNanogptModels).toHaveBeenCalledWith(true);
  });

  it("一覧を読めなかったときは失敗を伝え、読み直せる", async () => {
    api.fetchNanogptModels.mockRejectedValueOnce(new Error("503"));
    const { result } = renderHook(() => useNanogptSettings());
    await waitFor(() => expect(result.current.modelsFailed).toBe(true));
    expect(result.current.models).toBeNull();

    act(() => result.current.reloadModels());
    await waitFor(() => expect(result.current.models).toEqual(MODELS));
    expect(result.current.modelsFailed).toBe(false);
  });

  it("保存できなかったら、どのモデルがなぜ選べなかったかを持ち、次の保存で消す", async () => {
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});
    const { result } = renderHook(() => useNanogptSettings());
    await waitFor(() => expect(result.current.models).not.toBeNull());

    api.updateUserSettings.mockRejectedValueOnce(
      new ApiError("cannot be used", 400, "not_included"),
    );
    await act(async () => {
      await result.current.selectImageModel("image-b");
    });
    expect(result.current.saveError).toEqual({
      kind: "image",
      id: "image-b",
      code: "not_included",
    });
    // 選んでいるモデルは元のまま
    expect(result.current.imageModel).toBe("image-a");

    // 通信の失敗では、理由のコードが無い
    api.updateUserSettings.mockRejectedValueOnce(new TypeError("offline"));
    await act(async () => {
      await result.current.selectTextModel("model-b");
    });
    expect(result.current.saveError).toEqual({
      kind: "text",
      id: "model-b",
      code: null,
    });

    api.updateUserSettings.mockResolvedValueOnce({
      nanogpt_text_model: "model-b",
    });
    await act(async () => {
      await result.current.selectTextModel("model-b");
    });
    expect(result.current.saveError).toBeNull();
    consoleError.mockRestore();
  });

  it("保存しているあいだの選び直しは受け付けない", async () => {
    let finish: (value: unknown) => void = () => {};
    api.updateUserSettings.mockReturnValueOnce(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    const { result } = renderHook(() => useNanogptSettings());
    await waitFor(() => expect(result.current.models).not.toBeNull());

    // 選ぶ関数は保存の結果を Promise で返す。act へ返すと非同期の act になるので返さない
    let first: Promise<boolean> = Promise.resolve(false);
    act(() => {
      first = result.current.selectTextModel("model-b");
    });
    expect(result.current.saving).toBe("text");
    expect(result.current.textModel).toBe("model-b");
    // 保存の最中に、文章・画像のどちらを選び直しても送らない(保存できなかった扱いで返す)
    let overlapped: Promise<boolean>[] = [];
    act(() => {
      overlapped = [
        result.current.selectTextModel("model-a"),
        result.current.selectImageModel("image-b"),
      ];
    });
    expect(await Promise.all(overlapped)).toEqual([false, false]);
    expect(api.updateUserSettings).toHaveBeenCalledTimes(1);
    expect(result.current.textModel).toBe("model-b");
    expect(result.current.imageModel).toBe("image-a");

    await act(async () => {
      finish({ nanogpt_text_model: "model-b" });
    });
    expect(result.current.saving).toBeNull();
    expect(result.current.textModel).toBe("model-b");
    expect(await first).toBe(true);

    // 保存が終われば、また選べる
    api.updateUserSettings.mockResolvedValueOnce({
      nanogpt_text_model: "model-a",
    });
    await act(async () => {
      result.current.selectTextModel("model-a");
    });
    expect(api.updateUserSettings).toHaveBeenCalledTimes(2);
  });

  describe("自分で選んだモデルを消す", () => {
    const REMAINING: NanogptModels = { ...MODELS, vision_model: "model-v" };

    it("消したあとの一覧を映し、消しているあいだの操作は受け付けない", async () => {
      let finish: (value: NanogptModels) => void = () => {};
      api.deleteNanogptCustomModel.mockReturnValueOnce(
        new Promise((resolve) => {
          finish = resolve;
        }),
      );
      const { result } = renderHook(() => useNanogptSettings());
      await waitFor(() => expect(result.current.models).not.toBeNull());

      let first: Promise<boolean> = Promise.resolve(false);
      let overlapped: Promise<boolean>[] = [];
      act(() => {
        first = result.current.removeCustomModel("text", "vendor/x");
        overlapped = [
          result.current.removeCustomModel("text", "vendor/y"),
          result.current.selectTextModel("vendor/x"),
        ];
      });
      expect(result.current.removing).toEqual({ kind: "text", id: "vendor/x" });
      expect(await Promise.all(overlapped)).toEqual([false, false]);
      expect(api.deleteNanogptCustomModel).toHaveBeenCalledTimes(1);
      expect(api.updateUserSettings).not.toHaveBeenCalled();

      await act(async () => finish(REMAINING));
      expect(await first).toBe(true);
      expect(result.current.removing).toBeNull();
      expect(result.current.models).toEqual(REMAINING);
    });

    it("消す前に読み始めた一覧では、消したモデルを戻さない", async () => {
      const { result } = renderHook(() => useNanogptSettings());
      await waitFor(() => expect(result.current.models).not.toBeNull());

      let finishLoad: (value: NanogptModels) => void = () => {};
      api.fetchNanogptModels.mockReturnValueOnce(
        new Promise((resolve) => {
          finishLoad = resolve;
        }),
      );
      act(() => result.current.reloadModels());
      api.deleteNanogptCustomModel.mockResolvedValueOnce(REMAINING);
      await act(async () => {
        await result.current.removeCustomModel("text", "vendor/x");
      });
      api.fetchNanogptModels.mockResolvedValueOnce(REMAINING);
      await act(async () => finishLoad(MODELS));

      expect(result.current.models).toEqual(REMAINING);
      await waitFor(() => expect(result.current.modelsLoading).toBe(false));
    });

    it("消せなかったら一覧はそのままにして、理由を持つ", async () => {
      const consoleError = vi
        .spyOn(console, "error")
        .mockImplementation(() => {});
      const { result } = renderHook(() => useNanogptSettings());
      await waitFor(() => expect(result.current.models).not.toBeNull());

      api.deleteNanogptCustomModel.mockRejectedValueOnce(
        new ApiError("in use", 409, "in_use"),
      );
      await act(async () => {
        expect(await result.current.removeCustomModel("text", "x")).toBe(false);
      });
      expect(result.current.removeError).toEqual({
        kind: "text",
        id: "x",
        code: "in_use",
      });
      expect(result.current.models).toEqual(MODELS);

      // 次に消せたら、前の失敗は消える
      api.deleteNanogptCustomModel.mockResolvedValueOnce(REMAINING);
      await act(async () => {
        await result.current.removeCustomModel("text", "x");
      });
      expect(result.current.removeError).toBeNull();
      consoleError.mockRestore();
    });
  });
});
