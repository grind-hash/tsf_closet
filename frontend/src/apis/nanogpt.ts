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
}

export interface NanogptImageModel {
  id: string;
  label: string;
  /** 従量課金の単価(USD / 枚) */
  usd_per_image: number;
  /** いまの絵を入力にして描き変えられるか */
  edit: boolean;
}

export interface NanogptModels {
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
