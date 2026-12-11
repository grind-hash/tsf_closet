import { useCallback, useState } from "react";
import { fetchAnlasBalance } from "../apis/anlas";
import {
  type ApiKeyConsentScope,
  consentCovers,
  hasApiKeyConsent,
  readApiKeyConsentScope,
} from "../components/apiKeyConsentStorage";
import { useSettings } from "../contexts/SettingsContext";
import type { NovelAISubscriptionResponse } from "../types";
import { readStorageFlag, writeStorageFlag } from "../utils/storage";

// 非 Opus の警告で「続行」を選んだら、以後はプランを確かめ直さない
const NOVELAI_OPUS_CONFIRMED_KEY = "novelai_opus_confirmed";

export interface NovelaiAccountCheck {
  /** 画像の生成元が NovelAI と分かった時点で呼ぶ。同意が無ければ同意ダイアログを出して待つ */
  startCheck: () => Promise<void>;
  checking: boolean;
  showConsent: boolean;
  /** いまの構成で同意が要る範囲(文章を NanoGPT で生成する構成では絵だけ) */
  consentScope: ApiKeyConsentScope;
  /** 絵だけに同意したあとで NovelAI で文章も生成する構成に変わり、同意を取り直している */
  consentReconfirm: boolean;
  consentDeclined: boolean;
  showWarning: boolean;
  acceptConsent: () => Promise<void>;
  declineConsent: () => void;
  continueWithoutOpus: () => void;
  dismissWarning: () => void;
}

/**
 * NovelAI 利用時の確認(API キー利用の同意 → Anlas 残高とプランの取得、非 Opus の警告)。
 * 結果は SettingsContext の anlasBalance / novelaiTier に入る。
 * ダイアログは NovelaiAccountModals で描く。
 * 同意は範囲つきで覚え、絵だけに同意したあとで NovelAI で文章も生成する構成に変わったら、
 * 構成を読み込んだ時点でもう一度確かめる。
 */
export function useNovelaiAccountCheck(): NovelaiAccountCheck {
  const { state, setAnlasBalance, setNovelaiTier } = useSettings();
  const [checking, setChecking] = useState(false);
  const [showConsent, setShowConsent] = useState(false);
  const [started, setStarted] = useState(false);
  const [grantedScope, setGrantedScope] = useState(() =>
    readApiKeyConsentScope("novelai"),
  );
  // 文章を NanoGPT で生成する構成では、NovelAI のキーは絵にだけ使う
  const consentScope: ApiKeyConsentScope = state.nanogptTextInUse
    ? "imageOnly"
    : "all";
  // 構成(バックエンドのユーザー設定)を読み込む前は、範囲を判定しない
  const consentReconfirm =
    started &&
    state.userSettingsLoaded &&
    grantedScope !== null &&
    !consentCovers(grantedScope, consentScope);
  const [consentDeclined, setConsentDeclined] = useState(false);
  const [showWarning, setShowWarning] = useState(false);

  const checkSubscription = useCallback(async () => {
    fetchAnlasBalance().then((balance) => {
      if (balance) {
        setAnlasBalance(balance);
      }
    });

    if (readStorageFlag("local", NOVELAI_OPUS_CONFIRMED_KEY)) {
      return;
    }

    setChecking(true);
    try {
      const subRes = await fetch("/novelai/subscription");
      if (subRes.ok) {
        const subData: NovelAISubscriptionResponse = await subRes.json();
        setNovelaiTier(subData.tier);

        // tier !== 3 (非Opus) の場合、警告を表示
        if (subData.tier !== 3) {
          setShowWarning(true);
        }
      }
    } catch (e) {
      console.warn("Failed to check NovelAI subscription:", e);
    } finally {
      setChecking(false);
    }
  }, [setAnlasBalance, setNovelaiTier]);

  const startCheck = useCallback(async () => {
    setStarted(true);
    if (!hasApiKeyConsent("novelai")) {
      setShowConsent(true);
      return;
    }
    await checkSubscription();
  }, [checkSubscription]);

  const acceptConsent = useCallback(async () => {
    // 同意の画面が保存した範囲を読み直す
    setGrantedScope(readApiKeyConsentScope("novelai"));
    // 範囲の取り直しだけのときは、プランはもう確かめてある
    if (!showConsent) return;
    setShowConsent(false);
    await checkSubscription();
  }, [checkSubscription, showConsent]);

  const declineConsent = useCallback(() => {
    setShowConsent(false);
    setConsentDeclined(true);
  }, []);

  const continueWithoutOpus = useCallback(() => {
    writeStorageFlag("local", NOVELAI_OPUS_CONFIRMED_KEY, true);
    setShowWarning(false);
  }, []);

  // 警告を閉じるだけ(次回起動時に再表示)
  const dismissWarning = useCallback(() => setShowWarning(false), []);

  return {
    startCheck,
    checking,
    showConsent: (showConsent || consentReconfirm) && !consentDeclined,
    consentScope,
    consentReconfirm: consentReconfirm && !showConsent,
    consentDeclined,
    showWarning,
    acceptConsent,
    declineConsent,
    continueWithoutOpus,
    dismissWarning,
  };
}
