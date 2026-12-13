import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../../i18n";
import i18n from "../../../i18n";
import NanoGptSettingsSection from "./NanoGptSettingsSection";

const MODELS = {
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
  image_models: [
    { id: "chroma", label: "Chroma", usd_per_image: 0.01, edit: false },
    { id: "qwen-image", label: "Qwen Image", usd_per_image: 0.02, edit: true },
  ],
  default_text_model: "z-ai/glm-5.4",
  default_image_model: "chroma",
  vision_model: "z-ai/glm-5.4",
};

interface SavedSettings {
  nanogpt_text_model: string;
  nanogpt_image_model: string;
}

const api = vi.hoisted(() => ({
  fetchNanogptModels: vi.fn(),
  updateUserSettings: vi.fn(),
}));

const settings = vi.hoisted(() => ({
  value: {
    state: {
      imageProvider: "nanogpt",
      userSettingsLoaded: true,
      nanogptTextModel: "z-ai/glm-5.4" as string | null,
      nanogptImageModel: "chroma" as string | null,
    },
    syncNanogptStatus: vi.fn(),
    nanogpt: { consentRequired: false },
  },
}));

vi.mock("../../../apis/nanogpt", () => ({
  fetchNanogptModels: api.fetchNanogptModels,
}));

vi.mock("../../../apis/settings", () => ({
  updateUserSettings: api.updateUserSettings,
}));

vi.mock("../../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  api.fetchNanogptModels.mockReset();
  api.fetchNanogptModels.mockResolvedValue(MODELS);
  api.updateUserSettings.mockReset();
  settings.value = {
    state: {
      imageProvider: "nanogpt",
      userSettingsLoaded: true,
      nanogptTextModel: "z-ai/glm-5.4",
      nanogptImageModel: "chroma",
    },
    // SettingsContext と同じく、保存後の設定から選んでいるモデルを映す
    syncNanogptStatus: vi.fn((saved: SavedSettings) => {
      settings.value.state = {
        imageProvider: "nanogpt",
        userSettingsLoaded: true,
        nanogptTextModel: saved.nanogpt_text_model,
        nanogptImageModel: saved.nanogpt_image_model,
      };
    }),
    nanogpt: { consentRequired: false },
  };
});

afterEach(cleanup);

function textSelect(): HTMLSelectElement {
  return screen.getByTestId<HTMLSelectElement>(
    "right-panel-nanogpt-text-model",
  );
}

function imageSelect(): HTMLSelectElement {
  return screen.getByTestId<HTMLSelectElement>(
    "right-panel-nanogpt-image-model",
  );
}

async function renderLoaded(): Promise<void> {
  render(<NanoGptSettingsSection />);
  await waitFor(() => expect(imageSelect().disabled).toBe(false));
}

describe("NanoGptSettingsSection", () => {
  it("選んでいる文章モデルと画像モデルを出し、一覧から選べる", async () => {
    await renderLoaded();

    expect(screen.getByText("NanoGPT のモデル")).toBeTruthy();
    expect(textSelect().value).toBe("z-ai/glm-5.4");
    expect(imageSelect().value).toBe("chroma");
    expect(
      Array.from(textSelect().options).map((option) => option.textContent),
    ).toEqual(["GLM 5.4 （既定） （入力 2 倍）", "GLM 4.6"]);
    expect(
      Array.from(imageSelect().options).map((option) => option.textContent),
    ).toEqual([
      "Chroma 約 $0.010/枚 （既定）",
      "Qwen Image 約 $0.020/枚 （いまの絵を元に描き変え）",
    ]);
    // 枠の減り方と、描き変えられるモデルを欄のそばで伝える
    const section = screen.getByTestId("right-panel-nanogpt");
    expect(section.textContent).toContain(
      "GLM 5.4 は入力トークンを 2 倍で数える",
    );
    expect(section.textContent).toContain(
      "いまの絵を元に描き変えられるのは Qwen Image だけです。",
    );
    expect(section.textContent).toContain(
      "選択肢の料金は従量課金のときの目安で、サブスクリプションの枠の中なら請求されません。",
    );
    expect(section.textContent).toContain("次の生成から使います");
    // NovelAI 画像設定の欄が出ない理由を添える
    expect(
      screen.getByTestId("right-panel-novelai-unavailable").textContent,
    ).toContain("NovelAI で絵を描く構成で使えます");
  });

  it("画像モデルを選ぶと保存し、保存後の設定を SettingsContext へ映す", async () => {
    const saved = {
      nanogpt_text_model: "z-ai/glm-5.4",
      nanogpt_image_model: "qwen-image",
    };
    api.updateUserSettings.mockResolvedValue(saved);
    await renderLoaded();

    fireEvent.change(imageSelect(), { target: { value: "qwen-image" } });
    // 応答を待たずに、選んだ値を見せる
    expect(imageSelect().value).toBe("qwen-image");

    await waitFor(() =>
      expect(settings.value.syncNanogptStatus).toHaveBeenCalledWith(saved),
    );
    expect(api.updateUserSettings).toHaveBeenCalledWith({
      nanogpt_image_model: "qwen-image",
    });
    await waitFor(() =>
      expect(api.fetchNanogptModels).toHaveBeenCalledTimes(2),
    );
    expect(imageSelect().value).toBe("qwen-image");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("文章モデルを選ぶと保存し、絵を読むモデルの注記に切り替わる", async () => {
    api.updateUserSettings.mockResolvedValue({
      nanogpt_text_model: "z-ai/glm-4.6",
      nanogpt_image_model: "chroma",
    });
    await renderLoaded();

    fireEvent.change(textSelect(), { target: { value: "z-ai/glm-4.6" } });

    await waitFor(() =>
      expect(api.updateUserSettings).toHaveBeenCalledWith({
        nanogpt_text_model: "z-ai/glm-4.6",
      }),
    );
    await waitFor(() => expect(textSelect().value).toBe("z-ai/glm-4.6"));
    const section = screen.getByTestId("right-panel-nanogpt");
    expect(section.textContent).toContain("絵を読める GLM 5.4 を使います");
    expect(section.textContent).not.toContain("GLM 4.6 は入力トークンを");
  });

  it("保存できなかったら元のモデルの表示に戻し、失敗を伝える", async () => {
    api.updateUserSettings.mockRejectedValue(new Error("save failed"));
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});
    await renderLoaded();

    fireEvent.change(imageSelect(), { target: { value: "qwen-image" } });

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("保存できませんでした");
    expect(imageSelect().value).toBe("chroma");
    expect(settings.value.syncNanogptStatus).not.toHaveBeenCalled();
    consoleError.mockRestore();
  });

  it("絵だけ NovelAI で描く構成では、文章モデルの欄だけを出す", async () => {
    settings.value.state.imageProvider = "novelai";
    render(<NanoGptSettingsSection />);
    await waitFor(() => expect(textSelect().disabled).toBe(false));

    expect(textSelect().value).toBe("z-ai/glm-5.4");
    expect(screen.queryByTestId("right-panel-nanogpt-image-model")).toBeNull();
    const section = screen.getByTestId("right-panel-nanogpt");
    // 絵は NovelAI で描くので、描き変えや絵を読む話は出さない
    expect(section.textContent).not.toContain("描き変えられるのは");
    expect(section.textContent).not.toContain("絵を読");
    expect(section.textContent).toContain("次の生成から使います");
    expect(screen.queryByTestId("right-panel-novelai-unavailable")).toBeNull();
  });

  it("バックエンドの設定を読み込むまで、モデルの一覧を読まない", async () => {
    // 同意が要るかどうかは、設定を読み込むまで分からない
    settings.value.state = {
      imageProvider: "nanogpt",
      userSettingsLoaded: false,
      nanogptTextModel: null,
      nanogptImageModel: null,
    };
    const view = render(<NanoGptSettingsSection />);

    await Promise.resolve();
    expect(api.fetchNanogptModels).not.toHaveBeenCalled();
    expect(imageSelect().disabled).toBe(true);

    // 読み込みが済み、同意も要らなければ読む
    settings.value.state = {
      imageProvider: "nanogpt",
      userSettingsLoaded: true,
      nanogptTextModel: "z-ai/glm-5.4",
      nanogptImageModel: "chroma",
    };
    view.rerender(<NanoGptSettingsSection />);
    await waitFor(() => expect(imageSelect().disabled).toBe(false));
    expect(api.fetchNanogptModels).toHaveBeenCalledTimes(1);
  });

  it("API キー利用の同意が済むまで、モデルの一覧を読まない", async () => {
    settings.value.nanogpt.consentRequired = true;
    render(<NanoGptSettingsSection />);

    await Promise.resolve();
    expect(api.fetchNanogptModels).not.toHaveBeenCalled();
    // 一覧が無いあいだは、選んでいるモデルだけを出して選ばせない
    expect(imageSelect().disabled).toBe(true);
    expect(imageSelect().value).toBe("chroma");
  });
});
