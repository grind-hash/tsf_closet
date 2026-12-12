/**
 * NovelAI の API キー利用の同意(どの範囲まで同意したか)。
 *
 * SettingsProvider が 1 つだけ持ち、useSettings().novelaiConsent で渡す。
 * 同意の画面(ApiKeyConsentGate)と、同意を待ってプランを確かめる処理(useNovelaiAccountCheck)が
 * 同じ値を見る。いまの構成でどの範囲の同意が要るかは novelaiConsentScope で決める。
 */
import { useCallback, useMemo, useState } from "react";
import {
  type ApiKeyConsentScope,
  readApiKeyConsentScope,
  saveApiKeyConsent,
} from "../components/apiKeyConsentStorage";

export interface NovelaiConsentStatus {
  /** 同意した範囲。同意していなければ null */
  grantedScope: ApiKeyConsentScope | null;
  /** 同意を覚える。前により広い範囲に同意していれば、そちらを残す */
  accept: (scope: ApiKeyConsentScope) => void;
}

export function useNovelaiConsent(): NovelaiConsentStatus {
  const [grantedScope, setGrantedScope] = useState(() =>
    readApiKeyConsentScope("novelai"),
  );
  const accept = useCallback((scope: ApiKeyConsentScope) => {
    saveApiKeyConsent("novelai", scope);
    setGrantedScope(readApiKeyConsentScope("novelai"));
  }, []);
  return useMemo(() => ({ grantedScope, accept }), [grantedScope, accept]);
}

/**
 * いまの構成と画面で、NovelAI の同意が要る範囲。NovelAI のキーを使わなければ null。
 * - Prompt Expander は文章も絵も NovelAI で作るので、構成によらず all
 * - 絵を NovelAI で描く構成は、文章を NanoGPT で作るなら絵だけ(imageOnly)、ほかは all
 */
export function novelaiConsentScope(
  state: { imageProvider: string; nanogptTextInUse: boolean },
  pathname: string,
): ApiKeyConsentScope | null {
  if (pathname.startsWith("/prompt-expander")) return "all";
  if (state.imageProvider !== "novelai") return null;
  return state.nanogptTextInUse ? "imageOnly" : "all";
}
