import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { HakoniwaResident } from "../../apis/hakoniwa";
import i18n from "../../i18n";
import HakoniwaEventComposer from "./HakoniwaEventComposer";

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
    <button type="button" onClick={() => onInsert("夕暮れの海辺")}>
      お気に入りを挿入
    </button>
  ),
}));

const resident = {
  id: "aoi",
  name: "アオイ",
  current_area: "living",
  body_gender: "female",
} as unknown as HakoniwaResident;

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

function setup(auxTextOnClick: boolean) {
  const directEvent = vi.fn();
  state.value = {
    world: { residents: [resident], locations: [] },
    busy: null,
    playbackQueue: [],
    directEvent,
    auxTextOnClick,
  };
  return directEvent;
}

function writeInstruction() {
  fireEvent.change(screen.getByRole("textbox"), {
    target: { value: "庭を散歩する" },
  });
}

describe("HakoniwaEventComposer", () => {
  it("制限の無い構成では「立ち絵も変える」を選んで出来事と一緒に行える", () => {
    const directEvent = setup(false);
    render(<HakoniwaEventComposer resident={resident} />);
    writeInstruction();
    fireEvent.click(screen.getByRole("checkbox", { name: /立ち絵も変える/ }));
    fireEvent.click(screen.getByRole("button", { name: "出来事を起こす" }));
    expect(directEvent).toHaveBeenCalledTimes(1);
    expect(directEvent.mock.calls[0][2]).toBe(true);
  });

  it("補助の文章も NovelAI の構成では切り替えを残し、オンでも同時には変えずに、あとから変える場所を案内する", () => {
    const directEvent = setup(true);
    render(<HakoniwaEventComposer resident={resident} />);
    expect(screen.getByText(/立ち絵は出来事と同時には変えません/)).toBeTruthy();
    writeInstruction();
    const toggle = screen.getByRole("checkbox", {
      name: /立ち絵も変える/,
    }) as HTMLInputElement;
    fireEvent.click(toggle);
    expect(toggle.checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "出来事を起こす" }));
    expect(directEvent.mock.calls[0][2]).toBe(false);
  });

  it("お気に入りプロンプトを、その住民の書きかけの指示へ差し込む", () => {
    setup(false);
    render(<HakoniwaEventComposer resident={resident} />);
    writeInstruction();
    fireEvent.click(screen.getByRole("button", { name: "お気に入りを挿入" }));
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe(
      "庭を散歩する 夕暮れの海辺",
    );
  });

  it("制限の無い構成では、あとから変える案内を出さない", () => {
    setup(false);
    render(<HakoniwaEventComposer resident={resident} />);
    expect(screen.queryByText(/立ち絵は出来事と同時には変えません/)).toBeNull();
  });
});
