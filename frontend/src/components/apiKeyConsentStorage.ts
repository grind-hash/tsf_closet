import { readStorage, removeStorage, writeStorage } from "../utils/storage";

/** 同意を確かめる API キー。同意はキーごとに別に覚える */
export type ApiKeyConsentProvider = "novelai" | "nanogpt";

/**
 * API キーを使う範囲。
 * - all: 文章も絵もそのキーで生成する
 * - textOnly: NanoGPT で文章だけを生成する(絵は NovelAI で描く)。画像生成の用途を出さない
 * - auxOnly: NanoGPT を補助の文章生成の送り先にだけ選んでいる。本文と絵は送らないことを伝える
 * - imageOnly: NovelAI で絵だけを描く(文章は NanoGPT で生成する)。テキスト生成の用途を出さない
 */
export type ApiKeyConsentScope = "all" | "textOnly" | "auxOnly" | "imageOnly";

/**
 * 範囲の広さ。NanoGPT は auxOnly < textOnly < all、NovelAI は imageOnly < all の順に広い
 * (キーごとに使う範囲が違うので、別のキーの範囲どうしは比べない)
 */
const SCOPE_RANK: Record<ApiKeyConsentScope, number> = {
  auxOnly: 1,
  imageOnly: 1,
  textOnly: 2,
  all: 3,
};

const CONSENT_STORAGE_KEYS: Record<ApiKeyConsentProvider, string> = {
  novelai: "novelai_api_key_consent",
  nanogpt: "nanogpt_api_key_consent",
};

function isScope(value: string | null): value is ApiKeyConsentScope {
  return value !== null && Object.hasOwn(SCOPE_RANK, value);
}

/**
 * 同意した範囲。同意していなければ null。
 * 範囲を覚える前の同意("true")は、NovelAI は文章も絵も(all)、NanoGPT は範囲が
 * 分からないので最も狭い補助だけ(auxOnly)として読む。
 */
export function readApiKeyConsentScope(
  provider: ApiKeyConsentProvider = "novelai",
): ApiKeyConsentScope | null {
  const raw = readStorage("local", CONSENT_STORAGE_KEYS[provider]);
  if (isScope(raw)) return raw;
  if (raw === "true") return provider === "novelai" ? "all" : "auxOnly";
  return null;
}

/** granted の範囲の同意で、required の範囲まで使えるか */
export function consentCovers(
  granted: ApiKeyConsentScope | null,
  required: ApiKeyConsentScope,
): boolean {
  return granted !== null && SCOPE_RANK[granted] >= SCOPE_RANK[required];
}

/** 同意済みか。scope を渡すと、その範囲まで同意しているかを返す */
export function hasApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
  scope?: ApiKeyConsentScope,
): boolean {
  const granted = readApiKeyConsentScope(provider);
  return scope ? consentCovers(granted, scope) : granted !== null;
}

/** 同意を覚える。前により広い範囲に同意していれば、そちらを残す */
export function saveApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
  scope: ApiKeyConsentScope = "all",
): void {
  const granted = readApiKeyConsentScope(provider);
  const next = consentCovers(granted, scope) && granted ? granted : scope;
  if (!writeStorage("local", CONSENT_STORAGE_KEYS[provider], next)) {
    console.error("Failed to save API key consent");
  }
}

export function clearApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
): void {
  removeStorage("local", CONSENT_STORAGE_KEYS[provider]);
}
