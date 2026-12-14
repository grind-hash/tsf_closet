/**
 * NanoGPT のモデル一覧の全件(モデルを探す画面)。
 * 画面を開いたときに読み、読めた一覧は開き直しても使う。バックエンドが 6 時間ごとに
 * 読み直すので、すぐ新しくしたいときだけ reload(いますぐ NanoGPT から読み直す)を使う。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchNanogptCatalog,
  type NanogptCatalog,
  type NanogptCatalogKind,
} from "../apis/nanogpt";

export interface NanogptCatalogData {
  /** 一覧。まだ読めていなければ null */
  catalog: NanogptCatalog | null;
  /** 読み込んでいる最中か */
  loading: boolean;
  /** 直近の読み込みで、このアプリのバックエンドから一覧を受け取れなかった */
  failed: boolean;
  /** いますぐ NanoGPT から読み直す */
  reload: () => void;
}

export function useNanogptCatalog(
  kind: NanogptCatalogKind,
  /** 画面を開いているか。開いたときに読む */
  open: boolean,
): NanogptCatalogData {
  const [catalog, setCatalog] = useState<NanogptCatalog | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  // 応答が前後しても、最後に始めた読み込みの結果だけを映す
  const requestRef = useRef(0);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const load = useCallback(
    async (refresh: boolean) => {
      const request = ++requestRef.current;
      setLoading(true);
      try {
        const next = await fetchNanogptCatalog(kind, refresh);
        if (!mountedRef.current || request !== requestRef.current) return;
        setCatalog(next);
        setFailed(false);
      } catch (error) {
        console.warn("Failed to fetch the NanoGPT catalog:", error);
        if (mountedRef.current && request === requestRef.current) {
          setFailed(true);
        }
      } finally {
        if (mountedRef.current && request === requestRef.current) {
          setLoading(false);
        }
      }
    },
    [kind],
  );

  useEffect(() => {
    if (open) void load(false);
  }, [open, load]);

  const reload = useCallback(() => void load(true), [load]);

  return { catalog, loading, failed, reload };
}
