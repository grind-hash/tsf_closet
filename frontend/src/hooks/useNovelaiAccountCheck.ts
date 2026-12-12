import { useCallback, useEffect, useRef, useState } from "react";
import { fetchAnlasBalance } from "../apis/anlas";
import { useSettings } from "../contexts/SettingsContext";
import type { NovelAISubscriptionResponse } from "../types";
import { readStorageFlag, writeStorageFlag } from "../utils/storage";

// 非 Opus の警告で「続行」を選んだら、以後はプランを確かめ直さない
const NOVELAI_OPUS_CONFIRMED_KEY = "novelai_opus_confirmed";

export interface NovelaiAccountCheck {
  /**
   * 画像の生成元が NovelAI と分かった時点で呼ぶ。API キー利用の同意が済んでいれば
   * すぐに、済んでいなければ同意を待ってからプランを確かめる
   */
  startCheck: () => Promise<void>;
  checking: boolean;
  showWarning: boolean;
  continueWithoutOpus: () => void;
  dismissWarning: () => void;
}

/**
 * NovelAI 利用時の確認(Anlas 残高とプランの取得、非 Opus の警告)。
 * 結果は SettingsContext の anlasBalance / novelaiTier に入る。
 * ダイアログは NovelaiAccountModals で描く。API キー利用の同意は ApiKeyConsentGate が
 * アプリに 1 つだけ出すので、ここでは同意が済むのを待つ(範囲は問わない。プランと残高の
 * 取得はどの範囲の同意にも含まれる)。
 */
export function useNovelaiAccountCheck(): NovelaiAccountCheck {
  const { novelaiConsent, setAnlasBalance, setNovelaiTier } = useSettings();
  const [checking, setChecking] = useState(false);
  const [started, setStarted] = useState(false);
  const [showWarning, setShowWarning] = useState(false);
  const checkedRef = useRef(false);
  const consentGiven = novelaiConsent.grantedScope !== null;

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

  // 確認を頼まれていて、同意が済んだら 1 回だけ確かめる
  useEffect(() => {
    if (!started || !consentGiven || checkedRef.current) return;
    checkedRef.current = true;
    void checkSubscription();
  }, [started, consentGiven, checkSubscription]);

  const startCheck = useCallback(async () => {
    setStarted(true);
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
    showWarning,
    continueWithoutOpus,
    dismissWarning,
  };
}
