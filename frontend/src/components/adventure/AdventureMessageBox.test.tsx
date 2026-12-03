import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../../i18n";
import type { AdventureRun, AdventureSim } from "../../apis/adventure";
import i18n from "../../i18n";
import type { AdventureSceneView } from "../../utils/adventureSceneView";
import AdventureMessageBox from "./AdventureMessageBox";

const adventure = vi.hoisted(() => ({
  value: {} as Record<string, unknown>,
}));

vi.mock("../../contexts/AdventureContext", () => ({
  useAdventure: () => adventure.value,
  useAdventureStreamingNarrative: () => "",
}));

// 自由入力欄はお気に入りプロンプトの Context を使うため、ここでは置き換える
vi.mock("./AdventureFreeInput", () => ({
  default: () => <textarea data-testid="free-input" />,
}));

const SIM: AdventureSim = {
  total_days: 7,
  day: 1,
  slot: "day",
  affection: 0,
  stage: "stranger",
  money: 3000,
  partner_name: "サクラ",
  partner_speech_style: "",
  partner_appearance: "long black hair, brown eyes",
  job: { name: "カフェ", wage: 2000 },
  gift_catalog: [],
  given_gift_ids: [],
  confession_available: false,
};

function scene(sim: AdventureSim | null): AdventureSceneView {
  return {
    latestTurn: null,
    isStreamingNarrative: false,
    activeNarrative: sim ? "" : "扉の前に立っている。",
    activeAction: null,
    activeLocation: null,
    availableChoices: sim
      ? []
      : [{ id: "c1", label: "扉を開ける" } as AdventureRun["choices"][number]],
    completedMilestones: new Set(),
    realityRules: [],
    inventory: null,
    inventoryCount: 0,
    realityCosts: null,
    activeRealityCostCount: 0,
    sim,
    cast: [],
    partnerName: sim?.partner_name ?? "",
    partnerClothing: "",
    playerDisplayName: "ユウ",
    inventoryNote: null,
    boundaryNote: null,
    realityCostNote: null,
  };
}

function setAdventure(
  run: Partial<AdventureRun>,
  overrides: Record<string, unknown> = {},
) {
  adventure.value = {
    activeRun: { id: "run-1", status: "active", ...run },
    streaming: false,
    phase: null,
    narrativeSettled: false,
    regenerateChoices: vi.fn(),
    startEpilogue: vi.fn(),
    startOpening: vi.fn(),
    drawNextImage: vi.fn(),
    ...overrides,
  };
}

function renderBox(sim: AdventureSim | null) {
  render(
    <AdventureMessageBox
      scene={scene(sim)}
      hidden={false}
      onHide={() => {}}
      onOpenLog={() => {}}
      voiceReplay={{
        canSpeak: false,
        text: "",
        active: false,
        onToggle: () => {},
      }}
      partnerPortraitNote={null}
      isStageLoading={false}
      quietStage={false}
      controlsProgressVisible={false}
      phaseLabel=""
      viewingPast={false}
      canAct
      input=""
      onInputChange={() => {}}
      onSubmit={() => {}}
      onOpenChat={() => {}}
      onOpenGiftShop={() => {}}
      onOpenAttributes={() => {}}
    />,
  );
}

beforeEach(async () => {
  await i18n.changeLanguage("ja");
});

afterEach(cleanup);

describe("AdventureMessageBox: 開幕がまだ無い恋愛シミュレーション", () => {
  it("攻略対象の紹介と「物語を始める」だけを出す", () => {
    setAdventure({ preset: "romance", opening_pending: true });
    renderBox(SIM);

    const intro = screen.getByTestId("adventure-opening-intro");
    expect(intro.textContent).toContain("サクラとの物語の準備ができました");
    expect(intro.textContent).toContain("long black hair, brown eyes");
    expect(intro.textContent).toContain("カフェ（1回 2,000円）");
    expect(intro.textContent).toContain("7日間");
    // 行動の入口(選択肢・自由入力・恋愛の行動)は出さない
    expect(screen.queryByTestId("free-input")).toBeNull();
    expect(screen.queryByText("バイトする")).toBeNull();

    fireEvent.click(screen.getByTestId("adventure-start-opening"));
    expect(adventure.value.startOpening).toHaveBeenCalledTimes(1);
  });

  it("書いている間は押せない", () => {
    setAdventure(
      { preset: "romance", opening_pending: true },
      { streaming: true, phase: "narrative" },
    );
    renderBox(SIM);

    const button = screen.getByTestId(
      "adventure-start-opening",
    ) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });

  it("開幕ができたあとは、いつもの行動パネルに戻る", () => {
    setAdventure({ preset: "romance", opening_pending: false });
    renderBox(SIM);

    expect(screen.queryByTestId("adventure-opening-intro")).toBeNull();
    expect(screen.queryByTestId("adventure-start-opening")).toBeNull();
    expect(screen.getByTestId("free-input")).toBeTruthy();
    expect(screen.getByText("バイトする")).toBeTruthy();
  });
});

describe("AdventureMessageBox: 絵を描くボタン", () => {
  it("タグがまだ無い絵は、場面を読み取ってから描くと伝える", () => {
    setAdventure({
      preset: "escape",
      pending_image_steps: ["background", "portrait"],
      pending_images_unread: true,
    });
    renderBox(null);

    const button = screen.getByTestId("adventure-draw-pending");
    expect(button.textContent).toBe("場面を読み取って絵を描く");
    expect(button.getAttribute("title")).toContain(
      "何枚描くかはそのとき決まり",
    );
    fireEvent.click(button);
    expect(adventure.value.drawNextImage).toHaveBeenCalledTimes(1);
  });

  it("タグができたあとは、次に描く絵と残りの枚数を出す", () => {
    setAdventure({
      preset: "escape",
      pending_image_steps: ["portrait", "composite"],
      pending_images_unread: false,
    });
    renderBox(null);

    expect(screen.getByTestId("adventure-draw-pending").textContent).toBe(
      "絵を描く：主人公の立ち絵（残り2枚）",
    );
  });
});
