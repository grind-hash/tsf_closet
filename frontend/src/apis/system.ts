import { requestJson } from "../utils/http";

/** 画像を生成するプロバイダー(サーバーの IMAGE_PROVIDER) */
export type ImageProvider = "selfhost" | "openrouter" | "novelai" | "nanogpt";

const IMAGE_PROVIDERS: readonly ImageProvider[] = [
  "selfhost",
  "openrouter",
  "novelai",
  "nanogpt",
];

/** サーバーやキャッシュの値を画像プロバイダーとして読む。知らない値は null */
export function parseImageProvider(value: unknown): ImageProvider | null {
  return IMAGE_PROVIDERS.includes(value as ImageProvider)
    ? (value as ImageProvider)
    : null;
}

/** 文章を生成するプロバイダー(サーバーの FEELING_PROVIDER)。指定できる値は画像と同じ */
export type TextProvider = ImageProvider;

/**
 * /health の feeling_provider を文章のプロバイダーとして読む。
 * サーバーは設定ファイルの値をそのまま返すので、前後の空白と大文字小文字をそろえる。
 * 知らない値は null(画面では構成を表示しない)。
 */
export function parseTextProvider(value: unknown): TextProvider | null {
  if (typeof value !== "string") return null;
  return parseImageProvider(value.trim().toLowerCase());
}

/**
 * GET /health の応答。API_BASE の外（ルート直下）にある互換エンドポイントで、
 * 起動時にプロバイダー構成を知るためだけに使う。
 */
export interface HealthStatus {
  status?: string;
  image_provider?: string;
  image_description_provider?: string;
  feeling_provider?: string;
  /** 従量課金の外部 API を使う構成か。未定義なら旧サーバーなのでプロバイダー名から推定する */
  cost_tracking?: boolean;
  /** NanoGPT へ生成を送る構成か(利用状況の表示を出すか) */
  nanogpt_in_use?: boolean;
  judge?: {
    enabled?: boolean;
    transport?: string | null;
    model?: string | null;
    /** 用途(chat / congruence / tags)ごとのモデル。null の用途では呼ばない */
    models?: Record<string, string | null> | null;
  };
  services?: Record<string, unknown>;
}

/**
 * 料金表示を出す構成かどうか。サーバーの判定 (cost_tracking) を優先し、
 * それを返さない旧サーバーではプロバイダー名から推定する。
 * 判定専用モデル (Jev) は生成プロバイダーに現れないため、サーバー側の値が要る。
 */
export function shouldShowCost(health: HealthStatus): boolean {
  return (
    health.cost_tracking ??
    (health.image_provider === "openrouter" ||
      health.image_description_provider === "openrouter" ||
      health.feeling_provider === "openrouter")
  );
}

export async function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/health");
}
