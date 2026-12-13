import {
  cleanup,
  fireEvent,
  render,
  renderHook,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import i18n from "../../i18n";
import {
  NanoGptImageModelSelect,
  NanoGptModelsLoadError,
  NanoGptTextModelSelect,
  useNanogptTextModelNote,
} from "./NanoGptModelSelect";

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
    modelsFailed: false,
    modelsLoading: false,
    reloadModels: vi.fn(),
    textModel,
    imageModel: "chroma",
    saving: null,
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

describe("NanoGPT のモデルの選択欄", () => {
  it("どちらかを保存しているあいだは、文章・画像の両方の欄を選べない", () => {
    const data: NanogptSettingsData = {
      ...dataWith("z-ai/glm-4.6"),
      saving: "text",
    };
    data.models?.image_models.push({
      id: "chroma",
      label: "Chroma",
      usd_per_image: 0,
      edit: false,
    });
    render(
      <>
        <NanoGptTextModelSelect data={data} className="" testId="text" />
        <NanoGptImageModelSelect data={data} className="" testId="image" />
      </>,
    );
    expect(screen.getByTestId("text").hasAttribute("disabled")).toBe(true);
    expect(screen.getByTestId("image").hasAttribute("disabled")).toBe(true);
  });

  it("画像モデルの選択肢に、従量課金のときの 1 枚あたりの目安を添える", () => {
    const data = dataWith("z-ai/glm-4.6");
    data.models?.image_models.push(
      { id: "chroma", label: "Chroma", usd_per_image: 0.0255, edit: false },
      {
        id: "qwen-image",
        label: "Qwen Image",
        usd_per_image: 0.02,
        edit: true,
      },
      { id: "unknown", label: "Unknown", usd_per_image: 0, edit: false },
    );
    render(
      <>
        <NanoGptImageModelSelect data={data} className="" testId="full" />
        <NanoGptImageModelSelect
          data={data}
          className=""
          testId="compact"
          compact
        />
      </>,
    );
    const labels = (testId: string) =>
      Array.from(
        screen.getByTestId(testId).querySelectorAll("option"),
        (option) => option.textContent,
      );
    expect(labels("full")).toEqual([
      "Chroma （既定） （従量課金なら 1 枚 約 $0.025）",
      "Qwen Image （いまの絵を元に描き変え） （従量課金なら 1 枚 約 $0.020）",
      // 単価を読めていないモデルには添えない
      "Unknown",
    ]);
    // 狭い欄では閉じた表示の末尾が切れるので、金額をモデル名の直後に置く
    expect(labels("compact")).toEqual([
      "Chroma 約 $0.025/枚 （既定）",
      "Qwen Image 約 $0.020/枚 （いまの絵を元に描き変え）",
      "Unknown",
    ]);
  });

  it("一覧を読めなかったときは知らせ、ボタンで読み直せる", () => {
    const data: NanogptSettingsData = {
      ...dataWith("z-ai/glm-4.6"),
      models: null,
      modelsFailed: true,
    };
    render(
      <NanoGptModelsLoadError
        data={data}
        className=""
        buttonClassName=""
        testId="models-error"
      />,
    );
    expect(screen.getByTestId("models-error").textContent).toContain(
      "モデルの一覧を読み込めませんでした。",
    );
    fireEvent.click(screen.getByRole("button", { name: "一覧を読み直す" }));
    expect(data.reloadModels).toHaveBeenCalledTimes(1);
  });

  it("一覧を読めていれば何も出さない", () => {
    const { container } = render(
      <NanoGptModelsLoadError
        data={dataWith("z-ai/glm-4.6")}
        className=""
        buttonClassName=""
        testId="models-error"
      />,
    );
    expect(container.textContent).toBe("");
  });
});
