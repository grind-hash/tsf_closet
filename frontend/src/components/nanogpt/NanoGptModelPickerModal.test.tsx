import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type {
  NanogptCatalog,
  NanogptCatalogImageModel,
  NanogptCatalogTextModel,
} from "../../apis/nanogpt";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import i18n from "../../i18n";
import NanoGptModelPicker from "./NanoGptModelPickerModal";

function textRow(
  overrides: Partial<NanogptCatalogTextModel> & { id: string; label: string },
): NanogptCatalogTextModel {
  return {
    input_multiplier: 1,
    vision: false,
    prompt_usd: 1,
    completion_usd: 2,
    verified: false,
    included: true,
    selectable: true,
    reason: null,
    ...overrides,
  };
}

function imageRow(
  overrides: Partial<NanogptCatalogImageModel> & { id: string; label: string },
): NanogptCatalogImageModel {
  return {
    usd_per_image: 0.01,
    edit: false,
    verified: false,
    included: false,
    selectable: true,
    reason: null,
    ...overrides,
  };
}

const TEXT_ROWS = [
  textRow({
    id: "z-ai/glm-5.3",
    label: "GLM 5.3",
    verified: true,
    prompt_usd: 0.6,
  }),
  textRow({
    id: "z-ai/glm-5.4",
    label: "GLM 5.4",
    verified: true,
    input_multiplier: 2,
    prompt_usd: 1.2,
  }),
  textRow({
    id: "vendor/alpha-large",
    label: "Alpha Large",
    included: false,
    prompt_usd: 30,
    completion_usd: 75,
  }),
  textRow({
    id: "vendor/beta-mini",
    label: "Beta Mini",
    prompt_usd: 0.1,
    completion_usd: 0.3,
  }),
  textRow({
    id: "vendor/free",
    label: "Gamma Free",
    prompt_usd: 0,
    completion_usd: 0,
    selectable: false,
    reason: "price",
  }),
];

const IMAGE_ROWS = [
  imageRow({ id: "chroma", label: "Chroma", verified: true, included: true }),
  imageRow({ id: "seed-lite", label: "Seed Lite", usd_per_image: 0.03 }),
  imageRow({
    id: "auto-only",
    label: "Auto Only",
    selectable: false,
    reason: "sizes",
  }),
];

function catalogOf(
  rows: Partial<Pick<NanogptCatalog, "text_models" | "image_models">>,
): NanogptCatalog {
  return {
    text_models: [],
    image_models: [],
    fetched_at: 1_800_000_000,
    failed: false,
    ...rows,
  };
}

const api = vi.hoisted(() => ({ fetchNanogptCatalog: vi.fn() }));

const settings = vi.hoisted(() => ({
  value: {
    state: { nanogptConfigured: true },
    nanogpt: {
      consentGiven: true,
      usage: null as {
        payg_only?: boolean;
        subscription_only?: boolean;
        active?: boolean;
      } | null,
    },
  },
}));

vi.mock("../../apis/nanogpt", () => ({
  fetchNanogptCatalog: api.fetchNanogptCatalog,
}));

vi.mock("../../contexts/SettingsContext", () => ({
  useSettings: () => settings.value,
}));

function makeData(
  overrides: Partial<NanogptSettingsData> = {},
): NanogptSettingsData {
  return {
    models: {
      text_models: [],
      image_models: [],
      default_text_model: "z-ai/glm-5.3",
      default_image_model: "chroma",
      vision_model: "z-ai/glm-5.4",
    },
    modelsFailed: false,
    modelsLoading: false,
    reloadModels: vi.fn(),
    textModel: "z-ai/glm-5.3",
    imageModel: "chroma",
    saving: null,
    saveError: null,
    selectTextModel: vi.fn().mockResolvedValue(true),
    selectImageModel: vi.fn().mockResolvedValue(true),
    removing: null,
    removeError: null,
    removeCustomModel: vi.fn().mockResolvedValue(true),
    ...overrides,
  };
}

function renderPicker(kind: "text" | "image", data = makeData()) {
  render(
    <NanoGptModelPicker
      kind={kind}
      data={data}
      buttonClassName="picker-button"
      testId="picker-open"
    />,
  );
  return data;
}

async function openPicker(kind: "text" | "image", data = makeData()) {
  renderPicker(kind, data);
  fireEvent.click(screen.getByTestId("picker-open"));
  await screen.findByTestId("nanogpt-picker-list");
  return data;
}

function rowIds(): string[] {
  return Array.from(
    screen
      .getByTestId("nanogpt-picker-list")
      .querySelectorAll<HTMLElement>("[data-testid^='nanogpt-picker-row-']"),
  ).map((row) => (row.dataset.testid ?? "").replace("nanogpt-picker-row-", ""));
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
  api.fetchNanogptCatalog.mockReset();
  api.fetchNanogptCatalog.mockImplementation(async (kind: string) =>
    kind === "text"
      ? catalogOf({ text_models: TEXT_ROWS })
      : catalogOf({ image_models: IMAGE_ROWS }),
  );
  settings.value.state.nanogptConfigured = true;
  settings.value.nanogpt.consentGiven = true;
  settings.value.nanogpt.usage = null;
});

afterEach(() => {
  cleanup();
});

describe("NanoGptModelPicker", () => {
  it("API キーが未設定のあいだは開けず、一覧も読まない", () => {
    settings.value.state.nanogptConfigured = false;
    renderPicker("text");

    const button = screen.getByTestId<HTMLButtonElement>("picker-open");
    expect(button.disabled).toBe(true);
    expect(button.title).toContain("API キー");
    expect(api.fetchNanogptCatalog).not.toHaveBeenCalled();
  });

  it("利用の同意の前は開けない", () => {
    settings.value.nanogpt.consentGiven = false;
    renderPicker("text");

    expect(screen.getByTestId<HTMLButtonElement>("picker-open").disabled).toBe(
      true,
    );
  });

  it("開くと一覧を読み、選択中のモデルを先頭に固定して出す", async () => {
    await openPicker("text");

    expect(api.fetchNanogptCatalog).toHaveBeenCalledWith("text", false);
    expect(screen.getByTestId("nanogpt-picker-current").textContent).toContain(
      "GLM 5.3",
    );
    // 名前順
    expect(rowIds()).toEqual([
      "vendor/alpha-large",
      "vendor/beta-mini",
      "vendor/free",
      "z-ai/glm-5.3",
      "z-ai/glm-5.4",
    ]);
    expect(
      screen.getByTestId("nanogpt-picker-filter-all").textContent,
    ).toContain("5");
    expect(
      screen.getByTestId("nanogpt-picker-filter-verified").textContent,
    ).toContain("2");
    expect(
      screen.getByTestId("nanogpt-picker-filter-included").textContent,
    ).toContain("4");
  });

  it("名前と ID のどちらでも検索でき、件数も絞り込んだ結果に合わせる", async () => {
    await openPicker("text");

    fireEvent.change(screen.getByTestId("nanogpt-picker-search"), {
      target: { value: "vendor mini" },
    });
    expect(rowIds()).toEqual(["vendor/beta-mini"]);
    expect(
      screen.getByTestId("nanogpt-picker-filter-all").textContent,
    ).toContain("1");

    fireEvent.change(screen.getByTestId("nanogpt-picker-search"), {
      target: { value: "gamma" },
    });
    expect(rowIds()).toEqual(["vendor/free"]);

    fireEvent.change(screen.getByTestId("nanogpt-picker-search"), {
      target: { value: "no-such-model" },
    });
    expect(screen.queryByTestId("nanogpt-picker-list")).toBeNull();
  });

  it("単価が安い順に並べ替えられ、単価を読めない行は末尾に来る", async () => {
    await openPicker("text");

    fireEvent.change(screen.getByTestId("nanogpt-picker-sort"), {
      target: { value: "price" },
    });
    expect(rowIds()).toEqual([
      "vendor/beta-mini",
      "z-ai/glm-5.3",
      "z-ai/glm-5.4",
      "vendor/alpha-large",
      "vendor/free",
    ]);

    // 後のテストへ並び順を持ち越さない
    fireEvent.change(screen.getByTestId("nanogpt-picker-sort"), {
      target: { value: "name" },
    });
  });

  it("選べない行は理由を出して押せなくする", async () => {
    await openPicker("text");

    const row = screen.getByTestId<HTMLButtonElement>(
      "nanogpt-picker-row-vendor/free",
    );
    expect(row.disabled).toBe(true);
    expect(row.textContent).toContain("単価を読み取れない");
  });

  it("行を押すとそのモデルを保存して閉じる", async () => {
    const data = await openPicker("text");

    fireEvent.click(screen.getByTestId("nanogpt-picker-row-vendor/beta-mini"));

    expect(data.selectTextModel).toHaveBeenCalledWith("vendor/beta-mini");
    await waitFor(() =>
      expect(screen.queryByTestId("nanogpt-picker-text")).toBeNull(),
    );
  });

  it("保存できなかったら閉じずに、モデルの名前と理由を知らせる", async () => {
    const data = makeData({
      selectTextModel: vi.fn().mockResolvedValue(false),
      saveError: {
        kind: "text",
        id: "vendor/beta-mini",
        code: "not_included",
      },
    });
    await openPicker("text", data);

    fireEvent.click(screen.getByTestId("nanogpt-picker-row-vendor/beta-mini"));

    expect((await screen.findByRole("alert")).textContent).toBe(
      "Beta Mini を選べませんでした。サブスクリプションの対象外です。Subscription only の API キーでは使えません。",
    );
    expect(screen.getByTestId("nanogpt-picker-text")).toBeTruthy();
  });

  it("選択中の行を押したら保存せずに閉じる", async () => {
    const data = await openPicker("text");

    fireEvent.click(screen.getByTestId("nanogpt-picker-row-z-ai/glm-5.3"));

    expect(data.selectTextModel).not.toHaveBeenCalled();
    expect(screen.queryByTestId("nanogpt-picker-text")).toBeNull();
  });

  it("「一覧を読み直す」は NanoGPT から読み直す", async () => {
    await openPicker("text");

    fireEvent.click(screen.getByTestId("nanogpt-picker-reload"));

    await waitFor(() =>
      expect(api.fetchNanogptCatalog).toHaveBeenLastCalledWith("text", true),
    );
  });

  it("Esc で閉じる", async () => {
    await openPicker("text");

    fireEvent.keyDown(screen.getByTestId("nanogpt-picker-text"), {
      key: "Escape",
    });

    expect(screen.queryByTestId("nanogpt-picker-text")).toBeNull();
  });

  it("残高からも支払うキーでは、対象外のモデルに支払いの札を出す", async () => {
    settings.value.nanogpt.usage = { subscription_only: false };
    await openPicker("text");

    expect(
      screen.getByTestId("nanogpt-picker-row-vendor/alpha-large").textContent,
    ).toContain("残高から支払い");
    expect(
      screen.getByTestId("nanogpt-picker-row-z-ai/glm-5.4").textContent,
    ).toContain("入力 2 倍");
  });

  it("従量課金専用のキーでは、サブスクリプションの絞り込みと入力倍率を出さない", async () => {
    settings.value.nanogpt.usage = { payg_only: true };
    await openPicker("text");

    expect(screen.queryByTestId("nanogpt-picker-filter-included")).toBeNull();
    expect(
      screen.getByTestId("nanogpt-picker-row-z-ai/glm-5.4").textContent,
    ).not.toContain("入力 2 倍");
    expect(
      screen.getByTestId("nanogpt-picker-row-vendor/alpha-large").textContent,
    ).not.toContain("残高から支払い");
  });

  it("従量課金専用のキーでも、画像は対象外のモデルにだけ支払いの札を出す", async () => {
    // 対象の画像モデルは、サブスクリプションが有効なら 1 日の枠を使う
    settings.value.nanogpt.usage = { payg_only: true, active: true };
    await openPicker("image");

    expect(
      screen.getByTestId("nanogpt-picker-row-seed-lite").textContent,
    ).toContain("残高から支払い");
    expect(
      screen.getByTestId("nanogpt-picker-row-chroma").textContent,
    ).not.toContain("残高から支払い");
    expect(screen.getByTestId("nanogpt-picker-image").textContent).toContain(
      "サブスクリプションの枠の中なら請求されません。",
    );
    cleanup();

    // サブスクリプションが有効でなければ、どのモデルも残高から支払うので札を出さない
    settings.value.nanogpt.usage = { payg_only: true, active: false };
    await openPicker("image");
    expect(
      screen.getByTestId("nanogpt-picker-row-seed-lite").textContent,
    ).not.toContain("残高から支払い");
    expect(
      screen.getByTestId("nanogpt-picker-image").textContent,
    ).not.toContain("サブスクリプションの枠の中なら請求されません。");
  });

  it("一覧を読めなかったときは、そのことを知らせる", async () => {
    api.fetchNanogptCatalog.mockResolvedValue({
      ...catalogOf({ text_models: TEXT_ROWS.slice(0, 2) }),
      fetched_at: null,
      failed: true,
    });
    await openPicker("text");

    expect(screen.getByRole("alert").textContent).toContain(
      "読み込めませんでした",
    );
  });

  it("100 件を超える一覧は 100 件ずつ描く", async () => {
    const many = Array.from({ length: 130 }, (_, index) =>
      textRow({
        id: `vendor/model-${String(index).padStart(3, "0")}`,
        label: `Model ${String(index).padStart(3, "0")}`,
      }),
    );
    api.fetchNanogptCatalog.mockResolvedValue(catalogOf({ text_models: many }));
    await openPicker("text");

    expect(rowIds()).toHaveLength(100);
    fireEvent.click(screen.getByTestId("nanogpt-picker-more"));
    expect(rowIds()).toHaveLength(130);
    expect(screen.queryByTestId("nanogpt-picker-more")).toBeNull();
  });

  it("画像は選べるモデルだけを最初に出し、選んだ絞り込みを開き直しても戻す", async () => {
    const data = await openPicker("image");

    expect(api.fetchNanogptCatalog).toHaveBeenCalledWith("image", false);
    expect(rowIds()).toEqual(["chroma", "seed-lite"]);

    fireEvent.click(screen.getByTestId("nanogpt-picker-filter-all"));
    expect(rowIds()).toEqual(["auto-only", "chroma", "seed-lite"]);
    expect(
      screen.getByTestId<HTMLButtonElement>("nanogpt-picker-row-auto-only")
        .disabled,
    ).toBe(true);

    fireEvent.click(screen.getByTestId("nanogpt-picker-row-seed-lite"));
    expect(data.selectImageModel).toHaveBeenCalledWith("seed-lite");
    await waitFor(() =>
      expect(screen.queryByTestId("nanogpt-picker-image")).toBeNull(),
    );

    fireEvent.click(screen.getByTestId("picker-open"));
    await screen.findByTestId("nanogpt-picker-list");
    expect(
      screen
        .getByTestId("nanogpt-picker-filter-all")
        .getAttribute("aria-pressed"),
    ).toBe("true");
  });
});
