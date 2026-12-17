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
  NanoGptModelAlerts,
  NanoGptModelsLoadError,
  NanoGptTextModelSelect,
  useNanogptImageModelNote,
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
    saveError: null,
    selectTextModel: vi.fn(),
    selectImageModel: vi.fn(),
    removing: null,
    removeError: null,
    removeCustomModel: vi.fn(),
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
  describe("自分で選んだモデル", () => {
    function dataWithCustom(textModel: string): NanogptSettingsData {
      const data = dataWith(textModel);
      data.models?.text_models.push({
        id: "vendor/alpha",
        label: "Alpha",
        input_multiplier: 1,
        vision: false,
        prompt_usd: 3,
        completion_usd: 15,
        verified: false,
      });
      data.models?.image_models.push(
        { id: "chroma", label: "Chroma", usd_per_image: 0.0255, edit: false },
        {
          id: "seed-lite",
          label: "Seed Lite",
          usd_per_image: 0.03,
          edit: false,
          verified: false,
        },
      );
      return data;
    }

    const groups = (testId: string) =>
      Array.from(
        screen.getByTestId(testId).querySelectorAll("optgroup"),
        (group) => [
          group.label,
          Array.from(
            group.querySelectorAll("option"),
            (option) => option.value,
          ),
        ],
      );

    it("確認済みのモデルと分けて並べ、未確認の印を付ける", () => {
      const data = dataWithCustom("vendor/alpha");
      render(
        <>
          <NanoGptTextModelSelect data={data} className="" testId="text" />
          <NanoGptImageModelSelect data={data} className="" testId="image" />
        </>,
      );

      expect(groups("text")).toEqual([
        ["確認済みのモデル", ["z-ai/glm-5.4", "z-ai/glm-4.6"]],
        ["自分で選んだモデル", ["vendor/alpha"]],
      ]);
      expect(groups("image")).toEqual([
        ["確認済みのモデル", ["chroma"]],
        ["自分で選んだモデル", ["seed-lite"]],
      ]);
      expect(
        screen.getByTestId<HTMLSelectElement>("text").selectedOptions[0]
          .textContent,
      ).toBe("Alpha （未確認）");
    });

    it("自分で選んだモデルが無ければ、グループに分けない", () => {
      render(
        <NanoGptTextModelSelect
          data={dataWith("z-ai/glm-4.6")}
          className=""
          testId="text"
        />,
      );
      expect(groups("text")).toEqual([]);
    });

    it("未確認の文章モデルを選んでいるときは、確かめていないことを伝える", () => {
      const { result } = renderHook(() =>
        useNanogptTextModelNote(dataWithCustom("vendor/alpha")),
      );
      expect(result.current).toContain(
        "Alpha は、TSF Closet で動作を確かめていないモデルです",
      );
      // 残高から支払うキーと分かるまでは、単価を書かない
      expect(result.current).not.toContain("単価");
    });

    it("画像モデルの注記は、未確認であることと、料金の意味を添える", () => {
      const data = {
        ...dataWithCustom("z-ai/glm-4.6"),
        imageModel: "seed-lite",
      };
      const subscription = renderHook(() =>
        useNanogptImageModelNote(data, "場所ごとの説明。"),
      );
      expect(subscription.result.current).toBe(
        "Seed Lite は、TSF Closet で動作を確かめていないモデルです。毎回プロンプトから描き、同じ seed での描き直しには使いません。 場所ごとの説明。 選択肢の料金は従量課金のときの目安で、サブスクリプションの枠の中なら請求されません。",
      );

      // 従量課金専用のキーでも、対象の画像モデルは 1 日の枠を使う
      settings.value = {
        state: { imageProvider: "nanogpt" },
        nanogpt: { usage: { payg_only: true, active: true } },
      } as typeof settings.value;
      const payg = renderHook(() =>
        useNanogptImageModelNote(
          { ...data, imageModel: "chroma" },
          "場所ごとの説明。",
        ),
      );
      expect(payg.result.current).toBe(
        "場所ごとの説明。 選択肢の料金は従量課金のときの目安で、サブスクリプションの枠の中なら請求されません。",
      );

      // サブスクリプションが有効でなければ枠が無いので、どのモデルも残高から支払う
      settings.value = {
        state: { imageProvider: "nanogpt" },
        nanogpt: { usage: { payg_only: true, active: false } },
      } as typeof settings.value;
      const noAllowance = renderHook(() =>
        useNanogptImageModelNote(
          { ...data, imageModel: "chroma" },
          "場所ごとの説明。",
        ),
      );
      expect(noAllowance.result.current).toBe(
        "場所ごとの説明。 選択肢の料金は 1 枚あたりの料金で、NanoGPT の残高から支払われます。",
      );
    });

    it("サブスクリプションの対象外の画像モデルを選んでいるときは、1 枚ごとに残高から支払うことを伝える", () => {
      const data = {
        ...dataWithCustom("z-ai/glm-4.6"),
        imageModel: "seed-lite",
      };
      const seedLite = data.models?.image_models.find(
        (model) => model.id === "seed-lite",
      );
      if (seedLite) seedLite.included = false;
      const text =
        "Seed Lite はサブスクリプションの対象外のモデルです。1 枚ごとに NanoGPT の残高から支払われ、今日の画像の枠は使いません。";

      settings.value = {
        state: { imageProvider: "nanogpt" },
        nanogpt: { usage: { subscription_only: false, active: true } },
      } as typeof settings.value;
      const overflow = renderHook(() =>
        useNanogptImageModelNote(data, "場所ごとの説明。"),
      );
      expect(overflow.result.current).toContain(text);

      // 対象のモデルには添えない
      const included = renderHook(() =>
        useNanogptImageModelNote(
          { ...data, imageModel: "chroma" },
          "場所ごとの説明。",
        ),
      );
      expect(included.result.current).not.toContain("対象外");
    });

    describe("サブスクリプションの対象外のモデル", () => {
      function excludedData(
        overrides: Partial<NanogptSettingsData> = {},
      ): NanogptSettingsData {
        const data = dataWithCustom("z-ai/glm-4.6");
        for (const model of [
          ...(data.models?.text_models ?? []),
          ...(data.models?.image_models ?? []),
        ]) {
          model.included = model.verified !== false;
        }
        return { ...data, ...overrides };
      }

      function useKey(usage: object | null) {
        settings.value = {
          state: { imageProvider: "nanogpt" },
          nanogpt: { usage },
        } as typeof settings.value;
      }

      function renderSelects(data: NanogptSettingsData) {
        render(
          <>
            <NanoGptTextModelSelect data={data} className="" testId="text" />
            <NanoGptImageModelSelect data={data} className="" testId="image" />
          </>,
        );
      }

      function renderAlerts(data: NanogptSettingsData) {
        render(
          <>
            <NanoGptModelAlerts
              data={data}
              kind="text"
              warningClassName=""
              errorClassName=""
              testId="text-alert"
            />
            <NanoGptModelAlerts
              data={data}
              kind="image"
              warningClassName=""
              errorClassName=""
              testId="image-alert"
            />
          </>,
        );
      }

      const option = (testId: string, id: string) => {
        const found = Array.from(
          screen.getByTestId<HTMLSelectElement>(testId).options,
        ).find((item) => item.value === id);
        return [found?.textContent, found?.disabled];
      };

      it("Subscription only のキーでは、理由を添えて選べなくする", () => {
        useKey({ subscription_only: true, active: true });
        renderSelects(excludedData());
        expect(option("text", "vendor/alpha")).toEqual([
          "Alpha （サブスクリプション対象外）",
          true,
        ]);
        expect(option("image", "seed-lite")).toEqual([
          "Seed Lite （サブスクリプション対象外）",
          true,
        ]);
        expect(option("text", "z-ai/glm-4.6")).toEqual(["GLM 4.6", false]);
      });

      it.each([
        ["残高からも支払うキー", { subscription_only: false, active: true }],
        ["キーの種類が分からないあいだ", null],
      ])("%sでは選べる", (_name, usage) => {
        useKey(usage);
        renderSelects(excludedData());
        expect(option("text", "vendor/alpha")).toEqual([
          "Alpha （未確認）",
          false,
        ]);
        expect(option("image", "seed-lite")[1]).toBe(false);
      });

      it("対象かどうかが分からないモデルは、選べるままにする", () => {
        useKey({ subscription_only: true, active: true });
        const data = excludedData();
        for (const model of data.models?.text_models ?? []) {
          if (model.verified === false) model.included = null;
        }
        renderSelects(data);
        expect(option("text", "vendor/alpha")).toEqual([
          "Alpha （未確認）",
          false,
        ]);
      });

      it("選んだままのモデルが使えないときは、その欄だけに知らせる", () => {
        useKey({ subscription_only: true, active: true });
        renderAlerts(excludedData({ textModel: "vendor/alpha" }));
        expect(screen.getByTestId("text-alert-blocked").textContent).toBe(
          "Alpha はサブスクリプションの対象外のため、いまの API キー（Subscription only）では使えません。ほかのモデルを選んでください。",
        );
        expect(screen.queryByTestId("image-alert-blocked")).toBeNull();
      });

      it("残高から支払えるキーでは、選んだままでも知らせない", () => {
        useKey({ subscription_only: false, active: true });
        renderAlerts(excludedData({ textModel: "vendor/alpha" }));
        expect(screen.queryByTestId("text-alert-blocked")).toBeNull();
      });

      it.each([
        [
          "not_included",
          "Seed Lite を選べませんでした。サブスクリプションの対象外です。Subscription only の API キーでは使えません。",
        ],
        [
          "not_found",
          "Seed Lite を選べませんでした。NanoGPT の一覧に見つかりません。提供が終わった可能性があります。",
        ],
        [null, "保存できませんでした。"],
        // 知らないコードでも、コードをそのまま見せない
        ["something_new", "保存できませんでした。"],
      ])("保存できなかった理由(%s)を、選んだ欄だけに出す", (code, text) => {
        renderAlerts(
          excludedData({ saveError: { kind: "image", id: "seed-lite", code } }),
        );
        expect(screen.getAllByRole("alert")).toHaveLength(1);
        expect(
          screen.getByTestId("image-alert-save-error").textContent,
        ).toContain(text);
      });
    });

    it("従量課金専用のキーでは、選択肢に入力トークンの倍率を添えない", () => {
      const labels = () =>
        Array.from(
          screen.getByTestId("text").querySelectorAll("option"),
          (option) => option.textContent,
        );
      const { unmount } = render(
        <NanoGptTextModelSelect
          data={dataWith("z-ai/glm-4.6")}
          className=""
          testId="text"
        />,
      );
      expect(labels()).toEqual([
        "GLM 5.4 （既定） （入力トークン 2 倍）",
        "GLM 4.6",
      ]);
      unmount();

      settings.value = {
        state: { imageProvider: "nanogpt" },
        nanogpt: { usage: { payg_only: true } },
      } as typeof settings.value;
      render(
        <NanoGptTextModelSelect
          data={dataWith("z-ai/glm-4.6")}
          className=""
          testId="text"
        />,
      );
      expect(labels()).toEqual(["GLM 5.4 （既定）", "GLM 4.6"]);
    });

    it("残高から支払うキーでは、選んでいる文章モデルの単価を伝える", () => {
      settings.value = {
        state: { imageProvider: "nanogpt" },
        nanogpt: { usage: { payg_only: true } },
      } as typeof settings.value;
      const { result } = renderHook(() =>
        useNanogptTextModelNote(dataWithCustom("z-ai/glm-5.4")),
      );
      expect(result.current).toContain(
        "GLM 5.4 の単価は、100 万トークンあたり入力",
      );
      // 従量課金専用のキーでは、サブスクリプションの枠の数え方は関わらない
      expect(result.current).not.toContain("2 倍で数える");
    });
  });
});
