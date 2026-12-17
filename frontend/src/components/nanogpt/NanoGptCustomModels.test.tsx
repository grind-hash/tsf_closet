import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import i18n from "../../i18n";
import NanoGptCustomModels from "./NanoGptCustomModels";

function textModel(id: string, label: string, verified: boolean) {
  return {
    id,
    label,
    input_multiplier: 1,
    vision: false,
    prompt_usd: 1,
    completion_usd: 1,
    verified,
  };
}

function makeData(
  overrides: Partial<NanogptSettingsData> = {},
): NanogptSettingsData {
  return {
    models: {
      text_models: [
        textModel("z-ai/glm-5.3", "GLM 5.3", true),
        textModel("vendor/alpha", "Alpha", false),
        textModel("vendor/beta", "Beta", false),
      ],
      image_models: [
        { id: "chroma", label: "Chroma", usd_per_image: 0.01, edit: false },
      ],
      default_text_model: "z-ai/glm-5.3",
      default_image_model: "chroma",
      vision_model: "z-ai/glm-5.4",
    },
    modelsFailed: false,
    modelsLoading: false,
    reloadModels: vi.fn(),
    textModel: "vendor/alpha",
    imageModel: "chroma",
    saving: null,
    saveError: null,
    selectTextModel: vi.fn(),
    selectImageModel: vi.fn(),
    removing: null,
    removeError: null,
    removeCustomModel: vi.fn().mockResolvedValue(true),
    ...overrides,
  };
}

const toggle = () => screen.getByTestId("custom-toggle");
const removeButton = (id: string) =>
  screen.getByTestId<HTMLButtonElement>(`custom-remove-${id}`);

function renderOpened(data = makeData()) {
  render(<NanoGptCustomModels kind="text" data={data} testId="custom" />);
  fireEvent.click(toggle());
  return data;
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

describe("NanoGptCustomModels", () => {
  it("自分で選んだモデルが無い種類では、何も出さない", () => {
    const { container } = render(
      <NanoGptCustomModels kind="image" data={makeData()} testId="custom" />,
    );
    expect(container.childElementCount).toBe(0);
  });

  it("はじめは畳んでおき、開くと自分で選んだモデルだけを並べる", () => {
    render(
      <NanoGptCustomModels kind="text" data={makeData()} testId="custom" />,
    );
    expect(toggle().textContent).toContain("自分で選んだモデルを整理（2）");
    expect(toggle().getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("list")).toBeNull();

    fireEvent.click(toggle());
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.queryByText("GLM 5.3")).toBeNull();
  });

  it("削除アイコンを押すと、そのモデルを消してキーボードの位置を開閉ボタンへ戻す", async () => {
    const data = renderOpened();
    const button = removeButton("vendor/beta");
    expect(button.getAttribute("aria-label")).toBe("Beta を選択欄から消す");

    fireEvent.click(button);

    expect(data.removeCustomModel).toHaveBeenCalledWith("text", "vendor/beta");
    await waitFor(() => expect(document.activeElement).toBe(toggle()));
  });

  it("選択中のモデルは消せず、消し方を伝える", () => {
    renderOpened();
    expect(removeButton("vendor/alpha").disabled).toBe(true);
    expect(removeButton("vendor/beta").disabled).toBe(false);
    expect(
      screen.getByText(/選択中のモデルは、ほかのモデルに切り替えると消せます/),
    ).toBeTruthy();
  });

  it("選択中のモデルが確認済みなら、どれも消せて、選択中の話は出さない", () => {
    renderOpened(makeData({ textModel: "z-ai/glm-5.3" }));
    expect(removeButton("vendor/alpha").disabled).toBe(false);
    expect(screen.queryByText(/切り替えると消せます/)).toBeNull();
  });

  it("保存か削除の最中は、どの行も押せない", () => {
    renderOpened(makeData({ saving: "image" }));
    expect(removeButton("vendor/beta").disabled).toBe(true);
    cleanup();
    renderOpened(makeData({ removing: { kind: "text", id: "vendor/beta" } }));
    expect(removeButton("vendor/beta").disabled).toBe(true);
    expect(removeButton("vendor/beta").getAttribute("aria-busy")).toBe("true");
  });

  it("消せなかったら、モデルの名前と理由を知らせる", () => {
    renderOpened(
      makeData({
        removeError: { kind: "text", id: "vendor/beta", code: "in_use" },
      }),
    );
    expect(screen.getByRole("alert").textContent).toContain(
      "Beta は生成に使うモデルとして選ばれているため",
    );
    cleanup();
    renderOpened(
      makeData({
        removeError: { kind: "text", id: "vendor/beta", code: null },
      }),
    );
    expect(screen.getByRole("alert").textContent).toContain(
      "Beta を消せませんでした。TSF Closet のサーバーに",
    );
    cleanup();
    // 画像モデルの失敗は、文章モデルの欄には出さない
    renderOpened(
      makeData({ removeError: { kind: "image", id: "x", code: null } }),
    );
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
