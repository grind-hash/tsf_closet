/**
 * NanoGPT の利用状況とモデル一覧の API。
 * 利用状況は、週の入力トークン・今日の画像の枠と、このサーバーで生成した分の料金。
 */
import { API_BASE } from "../utils/api";
import { requestJson } from "../utils/http";

/** 枠 1 つ分。読めなかった値は null */
export interface NanogptQuota {
  used: number | null;
  limit: number | null;
  remaining: number | null;
  /** リセットされる時刻(エポックからのミリ秒) */
  reset_at: number | null;
}

/** サーバーが起動してから NanoGPT で生成した分の合計 */
export interface NanogptLedger {
  /** 起動のたびに変わる */
  boot_id: string;
  /** 従量課金に換算した参考額(USD) */
  reference_usd: number;
  /** NanoGPT が実際に請求した額(USD)。サブスクリプションの枠内は 0 */
  charged_usd: number;
  text_requests: number;
  images: number;
}

export interface NanogptUsage {
  /** いまの構成で NanoGPT へ生成を送ることがあるか */
  in_use: boolean;
  /** サーバーに NANOGPT_API_KEY があるか */
  configured: boolean;
  /** サブスクリプションが有効か */
  active: boolean;
  state: string | null;
  weekly_input_tokens: NanogptQuota | null;
  daily_images: NanogptQuota | null;
  billing_mode: string | null;
  /** キーがサブスクリプション専用(残高を使わない)か。分からなければ null */
  subscription_only: boolean | null;
  /**
   * キーが従量課金専用か。分からなければ null。
   * 文章はどのモデルでも毎回残高から支払い、今週の入力トークンの枠を使わない。
   * 画像は、サブスクリプションの対象のモデルなら 1 日の枠を使う
   */
  payg_only?: boolean | null;
  /**
   * 選んでいる画像モデルがサブスクリプションの対象か(省略は対象)。
   * 対象外のモデルの絵は、1 枚ごとに残高から支払われる
   */
  image_model_included?: boolean | null;
  /** 数えられなかった枠がある */
  degraded: boolean;
  /** NanoGPT から読めた時刻(エポック秒)。まだ読めていなければ null */
  fetched_at: number | null;
  /** 直近の問い合わせの失敗の種類。無ければ null */
  error: string | null;
  ledger: NanogptLedger;
}

export interface NanogptTextModel {
  id: string;
  label: string;
  /** サブスクリプションの入力トークンの数え方(2 なら 2 倍で数える) */
  input_multiplier: number;
  /** 画像を読めるか */
  vision: boolean;
  /** 従量課金の単価(USD / 100 万トークン) */
  prompt_usd: number;
  completion_usd: number;
  /**
   * 受け付ける項目を実機で確かめたモデルか(省略は確認済み)。
   * false は NanoGPT の一覧から選んだモデル
   */
  verified?: boolean;
  /** サブスクリプションの対象か(省略は対象)。一覧を読めておらず、分からなければ null */
  included?: boolean | null;
}

export interface NanogptImageModel {
  id: string;
  label: string;
  /** 従量課金の単価(USD / 枚) */
  usd_per_image: number;
  /** いまの絵を入力にして描き変えられるか */
  edit: boolean;
  /** 受け付ける項目を実機で確かめたモデルか(省略は確認済み) */
  verified?: boolean;
  /**
   * サブスクリプションの対象か(省略は対象)。対象外は 1 枚ごとに残高から支払われる。
   * 一覧を読めておらず、分からなければ null
   */
  included?: boolean | null;
}

export interface NanogptModels {
  /** 確認済みのモデル、続けて自分で選んだモデル(verified が false) */
  text_models: NanogptTextModel[];
  image_models: NanogptImageModel[];
  default_text_model: string;
  default_image_model: string;
  /** 絵を読む生成に使うモデルの ID */
  vision_model: string;
}

/** force は「いますぐ NanoGPT へ読み直す」 */
export async function fetchNanogptUsage(force = false): Promise<NanogptUsage> {
  return requestJson<NanogptUsage>(
    `${API_BASE}/nanogpt/usage${force ? "?force=true" : ""}`,
  );
}

/**
 * catalog は「単価と倍率を NanoGPT の一覧から読み直す」。読み直しは API キーを使うので、
 * 同意の前は false にして、バックエンドに内蔵の一覧と単価を返させる
 */
export async function fetchNanogptModels(
  catalog = true,
): Promise<NanogptModels> {
  return requestJson<NanogptModels>(
    `${API_BASE}/nanogpt/models${catalog ? "" : "?catalog=false"}`,
  );
}

export type NanogptCatalogKind = "text" | "image";

/**
 * 自分で選んだモデルを選択欄から消し、残りの一覧を受け取る(NanoGPT へは問い合わせない)。
 * 生成に使うモデルとして選んでいるあいだは、ApiError(409、code は in_use)になる
 */
export async function deleteNanogptCustomModel(
  kind: NanogptCatalogKind,
  id: string,
): Promise<NanogptModels> {
  const params = new URLSearchParams({ kind, model_id: id });
  return requestJson<NanogptModels>(
    `${API_BASE}/nanogpt/models/custom?${params}`,
    { method: "DELETE" },
  );
}

/**
 * 一覧のモデルを選べない理由。
 * price: 単価を読み取れない / sizes: 縦長・横長・正方形の大きさを読み取れない /
 * needs_image: 絵の入力が要る / vector: ベクター画像を返す /
 * not_included: サブスクリプション専用のキーで、対象外のモデル
 */
export type NanogptCatalogReason =
  | "price"
  | "sizes"
  | "needs_image"
  | "vector"
  | "not_included";

/**
 * 選んだモデルを保存できなかった理由(設定の保存が返す detail.code)。
 * not_found: NanoGPT の一覧に無い / list_unavailable: 一覧を読めず確かめられない
 */
export type NanogptModelErrorCode =
  | NanogptCatalogReason
  | "not_found"
  | "list_unavailable";

interface NanogptCatalogRow {
  /** サブスクリプションの対象か */
  included: boolean;
  selectable: boolean;
  /** 選べない理由。選べるなら null */
  reason: NanogptCatalogReason | null;
}

export type NanogptCatalogTextModel = NanogptTextModel & NanogptCatalogRow;
export type NanogptCatalogImageModel = NanogptImageModel & NanogptCatalogRow;

/** NanoGPT のモデル一覧の全件。求めた種類のほうだけが入る */
export interface NanogptCatalog {
  text_models: NanogptCatalogTextModel[];
  image_models: NanogptCatalogImageModel[];
  /** NanoGPT から読めた時刻(エポック秒)。読めていなければ null(確認済みのモデルだけが入る) */
  fetched_at: number | null;
  /** 直近の読み直しに失敗した(fetched_at があれば、前に読めた一覧) */
  failed: boolean;
}

/** refresh は「いますぐ NanoGPT から読み直す」。一覧の取得は API キーを使う */
export async function fetchNanogptCatalog(
  kind: NanogptCatalogKind,
  refresh = false,
): Promise<NanogptCatalog> {
  return requestJson<NanogptCatalog>(
    `${API_BASE}/nanogpt/catalog?kind=${kind}${refresh ? "&refresh=true" : ""}`,
  );
}
