import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { HakoniwaResident } from "../../apis/hakoniwa";
import i18n from "../../i18n";
import HakoniwaFusionComposer from "./HakoniwaFusionComposer";

const state = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/HakoniwaContext", () => ({
  useHakoniwa: () => state.value,
}));
// 一覧のダイアログは開かず、押すと決まった文を差し込む代役にする
vi.mock("../favoritePrompts/FavoritePromptButtons", () => ({
  FavoritePromptInsertButton: ({
    onInsert,
  }: {
    onInsert: (content: string) => void;
  }) => (
    <button type="button" onClick={() => onInsert("銀色の長い髪")}>
      お気に入りを挿入
    </button>
  ),
}));

function resident(
  id: string,
  name: string,
  extra: Record<string, unknown> = {},
): HakoniwaResident {
  return {
    id,
    name,
    swapped_with: null,
    display_avatar_url: null,
    fusion: null,
    ...extra,
  } as unknown as HakoniwaResident;
}

const aoi = resident("aoi", "アオイ");
const ren = resident("ren", "レン");
const shiori = resident("shiori", "シオリ");
const tamako = resident("tamako", "タマコ");

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function setup(
  residents: HakoniwaResident[],
  { auxTextOnClick = false, day = 2 } = {},
) {
  const fuse = vi.fn();
  const releaseFusion = vi.fn();
  state.value = {
    world: { residents, day },
    busy: null,
    playbackQueue: [],
    auxTextOnClick,
    fuse,
    releaseFusion,
  };
  return { fuse, releaseFusion };
}

const chip = (name: string) =>
  within(screen.getByRole("group", { name: /融合する相手/ })).getByRole(
    "button",
    { name },
  ) as HTMLButtonElement;
const runButton = () =>
  screen.getByRole("button", { name: "融合させる" }) as HTMLButtonElement;

describe("HakoniwaFusionComposer", () => {
  it("相手を選ぶまでは実行できず、選ぶと名前を引き継ぐ住民を示して均等に融合させる", () => {
    const { fuse } = setup([aoi, ren, shiori]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    expect(runButton().disabled).toBe(true);

    fireEvent.click(chip("レン"));
    expect(screen.getByText(/名前は「アオイ」になります/)).toBeTruthy();
    fireEvent.click(runButton());

    expect(fuse).toHaveBeenCalledWith("aoi", {
      partnerIds: ["ren"],
      instruction: "",
      weights: null,
    });
  });

  it("相手は2人まで。3人目のチップは押せない", () => {
    setup([aoi, ren, shiori, tamako]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    fireEvent.click(chip("レン"));
    fireEvent.click(chip("シオリ"));
    expect(chip("タマコ").disabled).toBe(true);
    // 選んだ相手は外せる
    expect(chip("レン").disabled).toBe(false);
  });

  it("割合を指定すると、合計 100 に直した値を見せ、名前の引き継ぎも割合に従う", () => {
    const { fuse } = setup([aoi, ren]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    fireEvent.click(chip("レン"));
    expect(screen.queryByRole("slider")).toBeNull();

    fireEvent.click(screen.getByRole("checkbox", { name: /割合を指定する/ }));
    fireEvent.change(screen.getByRole("slider", { name: "アオイの割合" }), {
      target: { value: "20" },
    });
    fireEvent.change(screen.getByRole("slider", { name: "レンの割合" }), {
      target: { value: "80" },
    });
    expect(screen.getByText("20%")).toBeTruthy();
    expect(screen.getByText("80%")).toBeTruthy();
    expect(screen.getByText(/名前は「レン」になります/)).toBeTruthy();
    expect(screen.getByText(/割合は目安です/)).toBeTruthy();

    fireEvent.click(runButton());
    expect(fuse.mock.calls[0][1].weights).toEqual({ aoi: 20, ren: 80 });
  });

  it("入れ替わりの最中の住民は相手に選べず、理由を出す", () => {
    setup([aoi, resident("ren", "レン", { swapped_with: "shiori" }), shiori]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    expect(chip("レン").disabled).toBe(true);
    expect(
      screen.getByText(/レンは入れ替わりの最中のため、相手に選べません/),
    ).toBeTruthy();
  });

  it("ほかの住民がいない世界でも欄を出し、融合できない理由を書く", () => {
    setup([aoi]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    expect(screen.getByText(/ほかの住民がいないため/)).toBeTruthy();
    expect(runButton().disabled).toBe(true);
  });

  it("融合した住民にさらに相手を足すときも、確認なしでそのまま融合させる", () => {
    const fused = resident("fusion_1", "タマコ", {
      fusion: {
        day: 3,
        origin: "event",
        story: "",
        memo_missing: false,
        sources: [
          { id: "aoi", name: "アオイ", weight: 20, fused_day: 1, members: [] },
          {
            id: "tamako",
            name: "タマコ",
            weight: 30,
            fused_day: 1,
            members: [],
          },
          { id: "ren", name: "レン", weight: 50, fused_day: 3, members: [] },
        ],
      },
    });
    const { fuse } = setup([fused, shiori], { day: 5 });
    render(<HakoniwaFusionComposer resident={fused} />);
    fireEvent.click(chip("シオリ"));
    expect(screen.getByText(/融合を重ねたときは、1つ前の姿へ/)).toBeTruthy();

    fireEvent.click(runButton());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(fuse).toHaveBeenCalledWith("fusion_1", {
      partnerIds: ["shiori"],
      instruction: "",
      weights: null,
    });
  });

  it("融合した住民は元の住民の一覧を出し、確かめてから元に戻す", () => {
    const fused = resident("fusion_1", "アオイ", {
      fusion: {
        day: 2,
        origin: "memo",
        story: "カフェで働きながら大学に通っている",
        memo_missing: true,
        sources: [
          { id: "aoi", name: "アオイ", weight: 60, fused_day: 2, members: [] },
          { id: "ren", name: "レン", weight: 40, fused_day: 2, members: [] },
        ],
      },
    });
    const { releaseFusion } = setup([fused, shiori]);
    render(<HakoniwaFusionComposer resident={fused} />);

    const sources = screen.getByRole("list", { name: "融合する前の住民" });
    expect(within(sources).getByText("レン")).toBeTruthy();
    expect(within(sources).getByText("40%")).toBeTruthy();
    expect(within(sources).getAllByText("2日目の姿")).toHaveLength(2);
    expect(screen.getByText(/カフェで働きながら/)).toBeTruthy();
    expect(
      screen.getByText(/メモから融合の記述がなくなっています/),
    ).toBeTruthy();

    // 重ねていない融合は、戻し方が1つだけ
    expect(
      screen.queryByRole("button", { name: "1つ前の姿に戻す" }),
    ).toBeNull();
    expect(
      screen.queryByRole("button", { name: "全員を元の住民に戻す" }),
    ).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "元の住民に戻す" }));
    expect(releaseFusion).not.toHaveBeenCalled();
    const dialog = screen.getByRole("dialog");
    expect(
      within(dialog).getByText(/会話・好感度・変身・記録は残りません/),
    ).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "戻す" }));
    expect(releaseFusion).toHaveBeenCalledWith("fusion_1", false);
  });

  it("重ねた融合は、1つ前の姿へ戻すか、全員を元の住民へ戻すかを選べる", () => {
    const fused = resident("fusion_2", "アオイ", {
      fusion: {
        day: 5,
        origin: "event",
        story: "",
        memo_missing: false,
        sources: [
          {
            id: "fusion_1",
            name: "アオイ",
            weight: 60,
            fused_day: 5,
            members: ["アオイ", "タマコ"],
          },
          { id: "ren", name: "レン", weight: 40, fused_day: 5, members: [] },
        ],
      },
    });
    const { releaseFusion } = setup([fused, shiori], { day: 6 });
    render(<HakoniwaFusionComposer resident={fused} />);

    // 控えている融合した住民は、中にいる元の住民を省略せずに出す
    const sources = screen.getByRole("list", { name: "融合する前の住民" });
    expect(within(sources).getAllByRole("listitem")).toHaveLength(2);
    expect(
      within(sources).getByText("融合した住民（アオイ、タマコ）"),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "元の住民に戻す" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "1つ前の姿に戻す" }));
    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("1つ前の姿に戻しますか？")).toBeTruthy();
    expect(
      within(dialog).getByText(
        /アオイ、レンを融合したときの状態に戻します。アオイは融合した姿のまま戻り/,
      ),
    ).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "戻す" }));
    expect(releaseFusion).toHaveBeenLastCalledWith("fusion_2", false);

    fireEvent.click(
      screen.getByRole("button", { name: "全員を元の住民に戻す" }),
    );
    dialog = screen.getByRole("dialog");
    expect(
      within(dialog).getByText("全員を元の住民に戻しますか？"),
    ).toBeTruthy();
    expect(
      within(dialog).getByText(
        /アオイ、タマコ、レンをそれぞれが融合したときの状態に戻します/,
      ),
    ).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "戻す" }));
    expect(releaseFusion).toHaveBeenLastCalledWith("fusion_2", true);
  });

  it("補助の文章も NovelAI の構成では、反応の場面をあとから作ると案内する", () => {
    setup([aoi, ren], { auxTextOnClick: true });
    render(<HakoniwaFusionComposer resident={aoi} />);
    expect(screen.getByText(/融合のあと「反応を見る」で作れます/)).toBeTruthy();
  });

  it("お気に入りプロンプトを、その住民の書きかけの指示へ差し込む", () => {
    const { fuse } = setup([aoi, ren]);
    render(<HakoniwaFusionComposer resident={aoi} />);
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "落ち着いた口調" },
    });
    fireEvent.click(screen.getByRole("button", { name: "お気に入りを挿入" }));
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe(
      "落ち着いた口調 銀色の長い髪",
    );
    fireEvent.click(chip("レン"));
    fireEvent.click(runButton());
    expect(fuse.mock.calls[0][1].instruction).toBe(
      "落ち着いた口調 銀色の長い髪",
    );
  });
});
