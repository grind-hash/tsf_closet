/**
 * NanoGPT の利用状況・料金と、まとめて生成する前の確認。
 *
 * SettingsProvider が 1 つだけ持ち、useSettings().nanogpt で渡す。
 * 利用状況は NanoGPT を使う構成のあいだ、読み込み時・ウィンドウへ戻ったとき・
 * 10 秒ごと(タブ表示中)に読む。NanoGPT へ問い合わせ直すかはバックエンドが決める。
 * API キー利用の同意を確かめる構成(文章か画像を NanoGPT で生成する、または補助の文章生成の
 * 送り先にだけ NanoGPT を選んでいる)では、同意が済むまで読まない。同意は範囲つきで覚え、
 * 前に同意した範囲より広く使う構成に変わったら、もう一度確かめる。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchNanogptUsage, type NanogptUsage } from "../apis/nanogpt";
import type { ImageProvider } from "../apis/system";
import {
  type ApiKeyConsentScope,
  consentCovers,
  readApiKeyConsentScope,
  saveApiKeyConsent,
} from "../components/apiKeyConsentStorage";
import {
  accumulateNanogptCost,
  clearNanogptCost,
  IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY,
  loadNanogptCostTotals,
  type NanogptCostTotals,
  nanogptImagesPaidFromBalance,
  nanogptImagesRemaining,
  saveNanogptCostTotals,
} from "../utils/nanogptUsage";
import { readStorageFlag, writeStorageFlag } from "../utils/storage";

const POLL_INTERVAL_MS = 10_000;

/** まとめて生成する前の確認 1 件 */
export interface ImageBatchRequest {
  /** 生成する枚数 */
  count: number;
  /** count が上限(実際はそれより少ないことがある)か */
  upTo: boolean;
  /** 今日の残りの枚数。読めていないときは null */
  remaining: number | null;
}

export interface ImageBatchOptions {
  /** 枚数が幅でしか分からないとき、count を「最大」として出す */
  upTo?: boolean;
}

/** 利用状況を読み直した結果 */
export interface NanogptRefreshResult {
  /** 読めた利用状況。読めなかったときは前に読めたもの(無ければ null) */
  usage: NanogptUsage | null;
  /** 今回の読み込みで、NanoGPT の新しい数字を読めたか */
  fresh: boolean;
}

export interface NanogptStatus {
  /** 利用状況。まだ読めていない・NanoGPT を使わない構成では null */
  usage: NanogptUsage | null;
  /** 直近の読み込みで、このアプリのバックエンドから利用状況を受け取れなかった */
  fetchFailed: boolean;
  /** 従量課金に換算した参考額の合計(USD) */
  referenceUsd: number;
  /** 実際に請求された額の合計(USD) */
  chargedUsd: number;
  /** いまの構成で同意が要る範囲。同意を確かめない構成では null */
  consentScope: ApiKeyConsentScope | null;
  /** 同意を確かめる構成で、その範囲の同意がまだ済んでいない(同意の画面を出す) */
  consentRequired: boolean;
  /** 前に同意した範囲より広く使う構成になったため、同意を取り直している */
  consentReconfirm: boolean;
  /** このブラウザで NanoGPT の API キー利用に同意済みか(範囲・構成によらない) */
  consentGiven: boolean;
  /** API キー利用に同意した。いまの構成の範囲で同意を覚え、利用状況を読み始める */
  acceptConsent: () => void;
  /** 利用状況を読み直す。force は「いますぐ NanoGPT へ読み直す」。同意の前は読まない */
  refresh: (force?: boolean) => Promise<NanogptRefreshResult>;
  /** 料金の合計を 0 に戻す */
  resetCost: () => void;
  /**
   * 1 回の操作で画像を何枚も生成する前に確かめる。続けてよければ true。
   * 画像が NanoGPT で 2 枚以上のときだけ確認を出す。「ブラウザを閉じるまで表示しない」に
   * していても、今日の残りを読み直せなかったとき・枚数が残りを超えるときは出す。
   */
  confirmImageBatch: (
    count: number,
    options?: ImageBatchOptions,
  ) => Promise<boolean>;
  /** 出している確認(無ければ null) */
  pendingImageBatch: ImageBatchRequest | null;
  /** 確認に答える。suppress は「ブラウザを閉じるまで表示しない」 */
  resolveImageBatch: (proceed: boolean, suppress: boolean) => void;
}

/** NanoGPT から新しい数字を読めた結果か(読み直しに失敗した結果には error が付く) */
function isFresh(usage: NanogptUsage | null): boolean {
  return usage !== null && usage.fetched_at !== null && !usage.error;
}

function sameTotals(a: NanogptCostTotals, b: NanogptCostTotals): boolean {
  return (
    a.bootId === b.bootId &&
    a.referenceUsd === b.referenceUsd &&
    a.chargedUsd === b.chargedUsd &&
    a.seenReferenceUsd === b.seenReferenceUsd &&
    a.seenChargedUsd === b.seenChargedUsd
  );
}

export function useNanogptStatus(
  inUse: boolean,
  imageProvider: ImageProvider,
  /**
   * API キー利用の同意が要る範囲。文章か画像を NanoGPT で生成する構成と、
   * 補助の文章生成の送り先にだけ NanoGPT を選んでいる構成で渡す(SettingsProvider が決める)。
   * 同意を確かめない構成では null
   */
  consentScope: ApiKeyConsentScope | null = null,
): NanogptStatus {
  const [grantedScope, setGrantedScope] = useState(() =>
    readApiKeyConsentScope("nanogpt"),
  );
  const consentGiven = grantedScope !== null;
  // 同意の前は、キーを使う通信(利用状況の読み込み)をしない
  const consentRequired =
    consentScope !== null && !consentCovers(grantedScope, consentScope);
  const consentRequiredRef = useRef(consentRequired);
  consentRequiredRef.current = consentRequired;
  const consentScopeRef = useRef(consentScope);
  consentScopeRef.current = consentScope;
  const active = inUse && !consentRequired;
  const [usage, setUsage] = useState<NanogptUsage | null>(null);
  const [fetchFailed, setFetchFailed] = useState(false);
  // 読み込みが前後して届いたとき、後から始めた読み込みの結果を古い結果で戻さない
  const requestSeqRef = useRef(0);
  const appliedSeqRef = useRef(0);
  const [totals, setTotals] = useState<NanogptCostTotals>(
    loadNanogptCostTotals,
  );
  const [pendingImageBatch, setPendingImageBatch] =
    useState<ImageBatchRequest | null>(null);
  const usageRef = useRef<NanogptUsage | null>(null);
  const resolverRef = useRef<((proceed: boolean) => void) | null>(null);

  const apply = useCallback((next: NanogptUsage) => {
    usageRef.current = next;
    // 10 秒ごとに読むので、中身が同じなら描き直さない
    setUsage((current) =>
      current && JSON.stringify(current) === JSON.stringify(next)
        ? current
        : next,
    );
    // 別のタブが先に積んでいることがあるので、保存してある値に足す
    const stored = loadNanogptCostTotals();
    const merged = accumulateNanogptCost(stored, next.ledger);
    if (merged !== stored) saveNanogptCostTotals(merged);
    setTotals((current) => (sameTotals(current, merged) ? current : merged));
  }, []);

  const refresh = useCallback(
    async (force = false): Promise<NanogptRefreshResult> => {
      if (consentRequiredRef.current) {
        return { usage: usageRef.current, fresh: false };
      }
      const seq = ++requestSeqRef.current;
      let next: NanogptUsage | null = null;
      try {
        next = await fetchNanogptUsage(force);
      } catch (error) {
        console.warn("Failed to fetch the NanoGPT usage:", error);
      }
      if (seq > appliedSeqRef.current) {
        appliedSeqRef.current = seq;
        if (next) apply(next);
        setFetchFailed(next === null);
      }
      // 呼び出し元には、追い越された読み込みでもその読み込みの結果を返す
      return { usage: next ?? usageRef.current, fresh: isFresh(next) };
    },
    [apply],
  );

  useEffect(() => {
    if (!active) {
      // 使わない構成になる前に始めた読み込みの結果は映さない
      appliedSeqRef.current = requestSeqRef.current;
      usageRef.current = null;
      setUsage(null);
      setFetchFailed(false);
      return;
    }
    void refresh();
    const tick = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    const timer = window.setInterval(tick, POLL_INTERVAL_MS);
    window.addEventListener("focus", tick);
    document.addEventListener("visibilitychange", tick);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", tick);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [active, refresh]);

  const acceptConsent = useCallback(() => {
    saveApiKeyConsent("nanogpt", consentScopeRef.current ?? "auxOnly");
    consentRequiredRef.current = false;
    setGrantedScope(readApiKeyConsentScope("nanogpt"));
  }, []);

  const resetCost = useCallback(() => {
    const cleared = clearNanogptCost(loadNanogptCostTotals());
    saveNanogptCostTotals(cleared);
    setTotals(cleared);
  }, []);

  const confirmImageBatch = useCallback(
    async (count: number, options?: ImageBatchOptions) => {
      if (imageProvider !== "nanogpt" || count < 2) return true;
      // 残りは確認の文面に出すので、ほかのアプリで使った分も含めた新しい値にする。
      // 読み直せなかったときの古い数字は出さず、残りが分からないものとして確かめる
      const latest = await refresh(true);
      const remaining = latest.fresh
        ? nanogptImagesRemaining(latest.usage)
        : null;
      // 1 枚ごとに残高から支払う画像モデルは枠を使わないので、残りと比べない
      const withinRemaining =
        nanogptImagesPaidFromBalance(latest.usage) ||
        (remaining !== null && count <= remaining);
      if (
        withinRemaining &&
        readStorageFlag("session", IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY)
      ) {
        return true;
      }
      // 前の確認が残っていたら、取りやめたものとして閉じる
      resolverRef.current?.(false);
      return new Promise<boolean>((resolve) => {
        resolverRef.current = resolve;
        setPendingImageBatch({
          count,
          upTo: options?.upTo ?? false,
          remaining,
        });
      });
    },
    [imageProvider, refresh],
  );

  const resolveImageBatch = useCallback(
    (proceed: boolean, suppress: boolean) => {
      if (proceed && suppress) {
        writeStorageFlag("session", IMAGE_BATCH_CONFIRM_SUPPRESSED_KEY, true);
      }
      const resolve = resolverRef.current;
      resolverRef.current = null;
      setPendingImageBatch(null);
      resolve?.(proceed);
    },
    [],
  );

  return useMemo(
    () => ({
      usage,
      fetchFailed,
      referenceUsd: totals.referenceUsd,
      chargedUsd: totals.chargedUsd,
      consentScope,
      consentRequired,
      consentReconfirm: consentRequired && consentGiven,
      consentGiven,
      acceptConsent,
      refresh,
      resetCost,
      confirmImageBatch,
      pendingImageBatch,
      resolveImageBatch,
    }),
    [
      consentScope,
      consentRequired,
      consentGiven,
      acceptConsent,
      usage,
      fetchFailed,
      totals.referenceUsd,
      totals.chargedUsd,
      refresh,
      resetCost,
      confirmImageBatch,
      pendingImageBatch,
      resolveImageBatch,
    ],
  );
}
