/**
 * LM Studio の準備の API(設定画面「補助の文章生成」)。
 * 失敗は ApiError で、code(lmstudio_*)から画面の文言を選ぶ。
 */
import { API_BASE } from "../utils/api";
import { jsonInit, requestJson } from "../utils/http";
import type { LmStudioMode } from "./settings";

export interface LmStudioModelInfo {
  id: string;
  display_name: string;
  loaded: boolean;
  /** 読み込み済みのときのコンテキスト長 */
  context_length: number | null;
  max_context_length: number | null;
  size_bytes: number | null;
}

export interface LmStudioDownload {
  model: string;
  /** downloading / paused / completed / failed */
  status: string;
  downloaded_bytes: number | null;
  total_size_bytes: number | null;
}

export type LmStudioServerState =
  | "ok"
  | "unreachable"
  | "timeout"
  | "unauthorized"
  | "error"
  | "not_configured";

export interface LmStudioStatus {
  mode: LmStudioMode;
  platform: "windows" | "linux" | "other";
  /** いまのつなぎ先。「LAN 内の別の PC」で未入力なら空文字 */
  base_url: string;
  /** LM Studio の CLI が見つかったか(「この PC」のときだけ。それ以外は null) */
  cli_found: boolean | null;
  server: LmStudioServerState;
  /** サーバーにあるモデル(ダウンロード済みのもの) */
  models: LmStudioModelInfo[];
  /** ダウンロードと読み込みをここから行えるか */
  manageable: boolean;
  recommended_model: string;
  /** 準備で決めたモデル。空なら準備が済んでいない */
  model: string;
  context_length_target: number;
  download: LmStudioDownload | null;
  api_key_source: "settings" | "env" | "none";
  /** 補助の生成に使える状態か */
  ready: boolean;
  download_page_url: string;
}

export interface LmStudioLoadResult {
  /** loaded / already_loaded / skipped */
  status: string;
  context_length: number | null;
  /** 目安より短いコンテキスト長で読み込んだか */
  reduced: boolean;
}

export async function getLmStudioStatus(): Promise<LmStudioStatus> {
  return requestJson<LmStudioStatus>(`${API_BASE}/lmstudio/status`);
}

export async function startLmStudioServer(): Promise<{ status: string }> {
  return requestJson<{ status: string }>(
    `${API_BASE}/lmstudio/start-server`,
    jsonInit("POST"),
  );
}

export async function downloadLmStudioModel(
  model: string,
): Promise<{ status: string }> {
  return requestJson<{ status: string }>(
    `${API_BASE}/lmstudio/download-model`,
    jsonInit("POST", { model }),
  );
}

export async function loadLmStudioModel(
  model: string,
): Promise<LmStudioLoadResult> {
  return requestJson<LmStudioLoadResult>(
    `${API_BASE}/lmstudio/load-model`,
    jsonInit("POST", { model }),
  );
}

/** 確認の生成。通ると、そのモデルがサーバー側に保存される */
export async function testLmStudioGeneration(
  model: string,
): Promise<{ status: string; model: string; seconds: number }> {
  return requestJson<{ status: string; model: string; seconds: number }>(
    `${API_BASE}/lmstudio/test`,
    jsonInit("POST", { model }),
  );
}
