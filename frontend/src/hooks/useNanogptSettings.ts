/**
 * NanoGPT のモデルの選択(選んでいるモデルと、選べるモデルの一覧)。
 * 設定画面「NanoGPT」と、通常プレイの右パネルで使う。
 * 選んでいるモデルはバックエンドの users に保存し、SettingsContext の値を正とする。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteNanogptCustomModel,
  fetchNanogptModels,
  type NanogptModels,
} from "../apis/nanogpt";
import { updateUserSettings } from "../apis/settings";
import { useSettings } from "../contexts/SettingsContext";
import { ApiError } from "../utils/http";

/** 保存できなかったモデルと、その理由 */
export interface NanogptSaveError {
  kind: NanogptModelKind;
  /** 選ぼうとしたモデルの ID */
  id: string;
  /** 理由のコード(NanogptModelErrorCode)。通信の失敗などで分からなければ null */
  code: string | null;
}

/** 消せなかったモデルと、その理由 */
export interface NanogptRemoveError {
  kind: NanogptModelKind;
  id: string;
  /** 生成に使うモデルとして選ばれていれば in_use。通信の失敗などで分からなければ null */
  code: string | null;
}

export interface NanogptSettingsData {
  /** 選べるモデル。取得前・取得失敗では null */
  models: NanogptModels | null;
  /** 一覧をまだ一度も読めておらず、直近の読み込みが失敗した */
  modelsFailed: boolean;
  /** 一覧を読み込んでいる最中か */
  modelsLoading: boolean;
  /** 一覧を読み直す */
  reloadModels: () => void;
  /** 選んでいる文章モデルの ID。取得前は null */
  textModel: string | null;
  /** 選んでいる画像モデルの ID。取得前は null */
  imageModel: string | null;
  /**
   * 保存している最中のモデルの種類。保存していなければ null。
   * 保存の応答は両方のモデルを含むので、保存中はどちらの欄も選べないようにする
   */
  saving: NanogptModelKind | null;
  /** 直近の保存の失敗。失敗していなければ null */
  saveError: NanogptSaveError | null;
  /** モデルを選んで保存する。保存できたら true(保存中に重ねた呼び出しは false) */
  selectTextModel: (id: string) => Promise<boolean>;
  selectImageModel: (id: string) => Promise<boolean>;
  /** 選択欄から消している最中のモデル。消していなければ null */
  removing: { kind: NanogptModelKind; id: string } | null;
  /** 直近の、モデルを消す操作の失敗。失敗していなければ null */
  removeError: NanogptRemoveError | null;
  /** 自分で選んだモデルを選択欄から消す。消せたら true(保存中・削除中の呼び出しは false) */
  removeCustomModel: (kind: NanogptModelKind, id: string) => Promise<boolean>;
}

export type NanogptModelKind = "text" | "image";

export function useNanogptSettings(): NanogptSettingsData {
  const { state, syncNanogptStatus, nanogpt } = useSettings();
  const [models, setModels] = useState<NanogptModels | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [modelsLoading, setModelsLoading] = useState(false);
  // 保存の応答が返るまでのあいだ、選んだ値を先に見せる
  const [pending, setPending] = useState<
    Partial<Record<NanogptModelKind, string>>
  >({});
  const [saving, setSaving] = useState<NanogptModelKind | null>(null);
  const [saveError, setSaveError] = useState<NanogptSaveError | null>(null);
  const [removing, setRemoving] =
    useState<NanogptSettingsData["removing"]>(null);
  const [removeError, setRemoveError] = useState<NanogptRemoveError | null>(
    null,
  );
  // モデルを消すたびに増やす。消す前に読み始めた一覧で、消したモデルを戻さないため
  const removalsRef = useRef(0);
  // 同意が要るかは、バックエンドの設定を読み込むまで分からない
  const canLoadModels = state.userSettingsLoaded && !nanogpt.consentRequired;
  // 単価と倍率を NanoGPT から読み直すのは API キーを使うので、同意が済んでから
  const catalog = nanogpt.consentGiven;
  const catalogRef = useRef(catalog);
  catalogRef.current = catalog;
  const savingRef = useRef(false);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadModels = useCallback(async () => {
    setModelsLoading(true);
    try {
      let next: NanogptModels;
      let removals: number;
      do {
        removals = removalsRef.current;
        next = await fetchNanogptModels(catalogRef.current);
      } while (removals !== removalsRef.current);
      if (mountedRef.current) {
        setModels(next);
        setLoadFailed(false);
      }
    } catch (error) {
      console.warn("Failed to fetch the NanoGPT models:", error);
      if (mountedRef.current) setLoadFailed(true);
    } finally {
      if (mountedRef.current) setModelsLoading(false);
    }
  }, []);

  // 同意が済んだら、NanoGPT の一覧の単価と倍率で読み直す
  useEffect(() => {
    if (!canLoadModels) return;
    void catalog;
    void loadModels();
  }, [canLoadModels, catalog, loadModels]);

  const select = useCallback(
    async (kind: NanogptModelKind, id: string): Promise<boolean> => {
      // 保存中に選び直すと、応答の届く順で保存した値と表示が食い違うので受け付けない
      if (savingRef.current) return false;
      savingRef.current = true;
      setPending((current) => ({ ...current, [kind]: id }));
      setSaving(kind);
      setSaveError(null);
      setRemoveError(null);
      let savedOk = false;
      try {
        const saved = await updateUserSettings(
          kind === "text"
            ? { nanogpt_text_model: id }
            : { nanogpt_image_model: id },
        );
        // 選んだモデルと、画像モデルで変わる「いまの絵を元に描き変えられるか」を映す
        syncNanogptStatus(saved);
        savedOk = true;
        // 絵を読むモデルは選んだ文章モデルで変わり、一覧から選んだモデルは選択肢に加わる
        void loadModels();
      } catch (error) {
        console.error("Failed to save the NanoGPT model:", error);
        if (mountedRef.current) {
          const code = error instanceof ApiError ? error.code : null;
          setSaveError({ kind, id, code });
        }
      } finally {
        savingRef.current = false;
        if (mountedRef.current) {
          // 保存できたら SettingsContext の値、できなければ元の値の表示に戻る
          setPending((current) =>
            current[kind] === id ? { ...current, [kind]: undefined } : current,
          );
          setSaving((current) => (current === kind ? null : current));
        }
      }
      return savedOk;
    },
    [loadModels, syncNanogptStatus],
  );

  const removeCustomModel = useCallback(
    async (kind: NanogptModelKind, id: string): Promise<boolean> => {
      // 選んで保存している最中のモデルを消さないよう、保存とは重ねない
      if (savingRef.current) return false;
      savingRef.current = true;
      setRemoving({ kind, id });
      setSaveError(null);
      setRemoveError(null);
      try {
        const next = await deleteNanogptCustomModel(kind, id);
        removalsRef.current += 1;
        if (mountedRef.current) setModels(next);
        return true;
      } catch (error) {
        console.error("Failed to remove the NanoGPT model:", error);
        if (mountedRef.current) {
          const code = error instanceof ApiError ? error.code : null;
          setRemoveError({ kind, id, code });
        }
        return false;
      } finally {
        savingRef.current = false;
        if (mountedRef.current) setRemoving(null);
      }
    },
    [],
  );

  const selectTextModel = useCallback(
    (id: string) => select("text", id),
    [select],
  );
  const selectImageModel = useCallback(
    (id: string) => select("image", id),
    [select],
  );
  const reloadModels = useCallback(() => void loadModels(), [loadModels]);

  return {
    models,
    modelsFailed: models === null && loadFailed,
    modelsLoading,
    reloadModels,
    textModel: pending.text ?? state.nanogptTextModel,
    imageModel: pending.image ?? state.nanogptImageModel,
    saving,
    saveError,
    selectTextModel,
    selectImageModel,
    removing,
    removeError,
    removeCustomModel,
  };
}
