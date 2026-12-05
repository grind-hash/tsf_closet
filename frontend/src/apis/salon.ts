/**
 * サロン経営モード API
 *
 * 接客の手番は通常の /game/play/stream と依頼の API で進め、ここでは開店・予約・
 * 接客の開始・依頼を聞く・会計・週の締めを扱う。数値はすべてバックエンドが決める。
 */

import type { SessionRequestView } from "../types";
import { API_BASE } from "../utils/api";
import { extractErrorMessage, jsonInit, requestJson } from "../utils/http";

export type SalonDifficulty = "easy" | "normal" | "hard";
/** 1 期の長さ(short=4 週 / standard=12 週) */
export type SalonSeasonLength = "short" | "standard";

/** 来客の種類: お客様の性別(元の性別)。any は絞らない */
export type SalonCustomerGender = "any" | "man" | "woman";
/** 来客の種類: お客様が願う体。any は TSF への態度から生成が選ぶ */
export type SalonDesiredBody = "any" | "female" | "male";

export interface SalonCustomerType {
  customer_gender: SalonCustomerGender;
  desired_body: SalonDesiredBody;
}

/** 来客の種類で選べるお客様の人数(性別ごと) */
export type SalonCustomerCounts = Record<SalonCustomerGender, number>;
export type SalonRunStatus = "active" | "completed" | "bankrupt";
export type SalonVisitStatus = "booked" | "serving" | "done" | "declined";

export interface SalonCustomer {
  /** template(同梱) / custom(保存済みカスタム) / preset(キャラクター画面のキャラ) */
  source: "template" | "custom" | "preset";
  id: string;
  name: string;
}

export interface SalonVisit {
  id: string;
  week: number;
  slot: number;
  customer: SalonCustomer;
  session_id: string | null;
  status: SalonVisitStatus;
  satisfaction: number | null;
  fulfilled: boolean;
  payment: number;
  reputation_delta: number;
  review: string | null;
  /** このお客様の何回目の来店か */
  visit_number: number;
  previous_review: string | null;
  /** 願いを叶え、施術した姿のまま帰った(翌週もこの姿で来る) */
  kept_look: boolean;
  /** 前回持ち帰った姿のまま来店する予約 */
  returning_look: boolean;
  /** 過激施術のお披露目で体験まで描けたときの満足度への加点(satisfaction に含む) */
  experience_bonus: number;
  /** 資金で足した施術の代金(購入時に現金から引いている) */
  extra_cost: number;
  /** 評判に応じたチップ(payment に含む。古い来店には無い) */
  tip?: number;
  /** 姿を持ち越して続けて来た常連の指名料(payment に含む。古い来店には無い) */
  regular_fee?: number;
}

/** 締めた週の収支 */
export interface SalonWeek {
  week: number;
  revenue: number;
  /** 追加施術の代金の合計(古い週には無い) */
  extra_cost?: number;
  salary: number;
  fixed_cost: number;
  served: number;
  declined: number;
  cash_end: number;
  reputation_end: number;
}

export interface SalonResult {
  outcome: "success" | "partial" | "bankrupt";
  cash: number;
  /** 期の黒字(期末 − 期首の現金) */
  profit?: number | null;
  /** 何期目の決算か */
  season?: number;
  /** 期首の現金(成功の線) */
  start_cash?: number | null;
}

export interface SalonRun {
  id: string;
  name: string;
  /** completed は期の決算済み(次の期へ進める) */
  status: SalonRunStatus;
  /** 開店からの通しの週 */
  week: number;
  /** 今の期の最終週(通しの週) */
  total_weeks: number;
  cash: number;
  reputation: number;
  difficulty: SalonDifficulty;
  initial_cash: number;
  season_length: SalonSeasonLength;
  /** 1 期の週数 */
  season_weeks: number;
  /** 今の期(1 から) */
  season: number;
  /** 今の期の最初の週(通しの週) */
  season_start_week: number;
  /** 期首の現金。今の期の成功の線 */
  season_start_cash: number;
  /** 決算を終えた期の結果(古い順) */
  seasons: SalonResult[];
  /** 過激施術(成人向けの依頼)。NSFW モードが OFF の間は効かない */
  sensitive: boolean;
  /** 来客の種類。性別は次の週の予約から、願う体は次の接客から効く */
  customer_gender: SalonCustomerGender;
  desired_body: SalonDesiredBody;
  weekly_fixed_cost: number;
  weekly_salary: number;
  base_price: number;
  turn_limit: number;
  question_limit: number;
  /** 資金で足す施術1手の値段と、来店1回につき足せる手数 */
  extra_turn_price: number;
  extra_turns_max: number;
  visits: SalonVisit[];
  weeks: SalonWeek[];
  result: SalonResult | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface SalonVisitStart {
  session_id: string;
  /** 依頼をまだ聞いていなければ null */
  request: SessionRequestView | null;
  run: SalonRun;
  cost_usd: number | null;
}

/**
 * 成人向けの依頼を作れなかったあとに試す段階
 * (self=願いの動機を変えた成人向け / all_ages=全年齢)。最初の段階は指定しない。
 */
export type SalonRequestStage = "self" | "all_ages";

export interface SalonVisitRequest {
  request: SessionRequestView;
  run: SalonRun;
  cost_usd: number | null;
}

/**
 * 依頼を聞けなかったときのエラー。
 * nextStage があれば、次の操作ではその段階で聞き直す(null なら同じ段階をもう一度試す)。
 */
export class SalonRequestError extends Error {
  readonly nextStage: SalonRequestStage | null;

  constructor(message: string, nextStage: SalonRequestStage | null) {
    super(message);
    this.name = "SalonRequestError";
    this.nextStage = nextStage;
  }
}

const REQUEST_STAGES: readonly string[] = ["self", "all_ages"];

function nextStageOf(payload: unknown): SalonRequestStage | null {
  if (!payload || typeof payload !== "object" || !("detail" in payload)) {
    return null;
  }
  const detail = (payload as { detail: unknown }).detail;
  if (!detail || typeof detail !== "object") return null;
  const stage = (detail as { next_stage?: unknown }).next_stage;
  return typeof stage === "string" && REQUEST_STAGES.includes(stage)
    ? (stage as SalonRequestStage)
    : null;
}

export interface SalonExtraTurn {
  run: SalonRun;
  request: SessionRequestView | null;
}

export interface SalonCheckout {
  run: SalonRun;
  visit: SalonVisit;
  cost_usd: number | null;
}

/** 決算で解除された実績(手番の achievement イベントと同じ形) */
export interface SalonAchievementUnlocked {
  achievement_id: string;
  name: string;
  description: string;
  icon: string;
  category: string;
}

export interface SalonCloseWeek {
  run: SalonRun;
  achievements: SalonAchievementUnlocked[];
}

const BASE = `${API_BASE}/salon/runs`;

export async function fetchSalonRuns(): Promise<SalonRun[]> {
  const data = await requestJson<{ runs?: SalonRun[] }>(BASE, undefined, {
    fallbackMessage: "サロンの一覧を取得できませんでした",
  });
  return data.runs ?? [];
}

export function createSalonRun(
  name: string,
  difficulty: SalonDifficulty,
  sensitive: boolean,
  seasonLength: SalonSeasonLength,
  customerType: SalonCustomerType,
): Promise<SalonRun> {
  return requestJson<SalonRun>(
    BASE,
    jsonInit("POST", {
      name,
      difficulty,
      sensitive,
      season_length: seasonLength,
      ...customerType,
    }),
    { fallbackMessage: "開店できませんでした" },
  );
}

export function fetchSalonRun(runId: string): Promise<SalonRun> {
  return requestJson<SalonRun>(`${BASE}/${runId}`, undefined, {
    fallbackMessage: "サロンを取得できませんでした",
  });
}

/** オーナー室の設定を変える(指定した項目だけ) */
export type SalonRunSettings = Partial<
  { sensitive: boolean } & SalonCustomerType
>;

/** オーナー室の設定を変える。依頼は接客の開始時、予約は週の初めに作る */
export function updateSalonRunSettings(
  runId: string,
  settings: SalonRunSettings,
): Promise<SalonRun> {
  return requestJson<SalonRun>(
    `${BASE}/${runId}/settings`,
    jsonInit("PATCH", settings),
    { fallbackMessage: "設定を変更できませんでした" },
  );
}

export function fetchSalonCustomerCounts(): Promise<SalonCustomerCounts> {
  return requestJson<SalonCustomerCounts>(
    `${API_BASE}/salon/customer-counts`,
    undefined,
    { fallbackMessage: "お客様の人数を取得できませんでした" },
  );
}

export async function deleteSalonRun(runId: string): Promise<void> {
  await requestJson<void>(`${BASE}/${runId}`, jsonInit("DELETE"), {
    fallbackMessage: "サロンを削除できませんでした",
  });
}

/** 資金を払って施術を1手足す(手数を使い切った接客中の来店だけ) */
export function buySalonExtraTurn(
  runId: string,
  visitId: string,
): Promise<SalonExtraTurn> {
  return requestJson<SalonExtraTurn>(
    `${BASE}/${runId}/visits/${visitId}/extra-turn`,
    jsonInit("POST"),
    { fallbackMessage: "追加の施術を始められませんでした" },
  );
}

export function startSalonVisit(
  runId: string,
  visitId: string,
  language: string,
): Promise<SalonVisitStart> {
  return requestJson<SalonVisitStart>(
    `${BASE}/${runId}/visits/${visitId}/start`,
    jsonInit("POST", { language }),
    { fallbackMessage: "接客を始められませんでした" },
  );
}

/**
 * 接客中のお客様の依頼を聞く(依頼の生成を 1 回だけ試す)。
 * 失敗は SalonRequestError で、次に試す段階があれば nextStage に入る。
 */
export async function requestSalonVisit(
  runId: string,
  visitId: string,
  language: string,
  stage: SalonRequestStage | null = null,
): Promise<SalonVisitRequest> {
  const response = await fetch(
    `${BASE}/${runId}/visits/${visitId}/request`,
    jsonInit("POST", { language, stage }),
  );
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    throw new SalonRequestError(
      extractErrorMessage(payload, "依頼を伺えませんでした"),
      nextStageOf(payload),
    );
  }
  return (await response.json()) as SalonVisitRequest;
}

export function checkoutSalonVisit(
  runId: string,
  visitId: string,
  language: string,
): Promise<SalonCheckout> {
  return requestJson<SalonCheckout>(
    `${BASE}/${runId}/visits/${visitId}/checkout`,
    jsonInit("POST", { language }),
    { fallbackMessage: "会計できませんでした" },
  );
}

/** 予約か、接客を始めてまだ施術していないお客様にお帰りいただく */
export function declineSalonVisit(
  runId: string,
  visitId: string,
): Promise<SalonRun> {
  return requestJson<SalonRun>(
    `${BASE}/${runId}/visits/${visitId}/decline`,
    jsonInit("POST"),
    { fallbackMessage: "予約を断れませんでした" },
  );
}

/**
 * 週を締める。接客中のお客様は、施術前ならお帰りいただき、施術していれば
 * 今の満足度で会計する(口コミは language で書く)。
 */
export function closeSalonWeek(
  runId: string,
  language: string,
): Promise<SalonCloseWeek> {
  return requestJson<SalonCloseWeek>(
    `${BASE}/${runId}/close-week`,
    jsonInit("POST", { language }),
    { fallbackMessage: "週を締められませんでした" },
  );
}

/** 決算を終えたサロンで、現金と評判を持ち越して次の期を始める */
export function startNextSalonSeason(runId: string): Promise<SalonRun> {
  return requestJson<SalonRun>(
    `${BASE}/${runId}/next-season`,
    jsonInit("POST"),
    { fallbackMessage: "次の期を始められませんでした" },
  );
}
