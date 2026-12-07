import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import i18n from "../../i18n";
import { useNanogptTextModelNote } from "./NanoGptModelSelect";

const settings = vi.hoisted(() => ({
  value: { state: { imageProvider: "nanogpt" } },
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

function dataWith(textModel: string): NanogptSettingsData {
  return {
    models: {
      text_models: [
        {
          id: "z-ai/glm-5.4",
          label: "GLM 5.4",
          input_multiplier: 2,
          vision: true,
          prompt_usd: 1,
          completion_usd: 1,
        },
        {
          id: "z-ai/glm-4.6",
          label: "GLM 4.6",
          input_multiplier: 1,
          vision: false,
          prompt_usd: 1,
          completion_usd: 1,
        },
      ],
      image_models: [],
      default_text_model: "z-ai/glm-5.4",
      default_image_model: "chroma",
      vision_model: "z-ai/glm-5.4",
    },
    textModel,
    imageModel: "chroma",
    saving: false,
    saveFailed: false,
    selectTextModel: vi.fn(),
    selectImageModel: vi.fn(),
  };
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  settings.value = { state: { imageProvider: "nanogpt" } };
});

afterEach(cleanup);

describe("useNanogptTextModelNote", () => {
  it("画像を NanoGPT で描く構成では、絵を読むモデルを伝える", () => {
    const { result } = renderHook(() =>
      useNanogptTextModelNote(dataWith("z-ai/glm-4.6")),
    );
    expect(result.current).toContain(
      "絵を読める GLM 5.4 を使います（入力トークンは 2 倍で数えます）",
    );
  });

  it("画像を NovelAI で描く構成では絵を読まないので、絵を読むモデルの話を出さない", () => {
    settings.value = { state: { imageProvider: "novelai" } };
    const { result } = renderHook(() =>
      useNanogptTextModelNote(dataWith("z-ai/glm-4.6")),
    );
    expect(result.current).not.toContain("絵を読");
    // 成人向けの扱いの注記は構成によらず出す
    expect(result.current).toContain("成人向けの内容");
  });

  it("絵を読めるモデルを選んでいるときは、入力トークンの倍率だけを伝える", () => {
    const { result } = renderHook(() =>
      useNanogptTextModelNote(dataWith("z-ai/glm-5.4")),
    );
    expect(result.current).toContain("GLM 5.4 は入力トークンを 2 倍で数える");
    expect(result.current).not.toContain("絵を読");
  });
});
