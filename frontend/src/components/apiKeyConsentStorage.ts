import {
  readStorageFlag,
  removeStorage,
  writeStorageFlag,
} from "../utils/storage";

/** 同意を確かめる API キー。同意はキーごとに別に覚える */
export type ApiKeyConsentProvider = "novelai" | "nanogpt";

const CONSENT_STORAGE_KEYS: Record<ApiKeyConsentProvider, string> = {
  novelai: "novelai_api_key_consent",
  nanogpt: "nanogpt_api_key_consent",
};

export function hasApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
): boolean {
  return readStorageFlag("local", CONSENT_STORAGE_KEYS[provider]);
}

export function saveApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
): void {
  if (!writeStorageFlag("local", CONSENT_STORAGE_KEYS[provider], true)) {
    console.error("Failed to save API key consent");
  }
}

export function clearApiKeyConsent(
  provider: ApiKeyConsentProvider = "novelai",
): void {
  removeStorage("local", CONSENT_STORAGE_KEYS[provider]);
}
