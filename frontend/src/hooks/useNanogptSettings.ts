/**
 * 設定画面「NanoGPT」の値(選んだモデルと、選べるモデルの一覧)。
 * 選んだモデルはバックエンドの users に保存する。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchNanogptModels, type NanogptModels } from "../apis/nanogpt";
import { fetchUserSettings, updateUserSettings } from "../apis/settings";
import { useSettings } from "../contexts/SettingsContext";

export interface NanogptSettingsData {
  /** 選べるモデル。取得前・取得失敗では null */
  models: NanogptModels | null;
  /** 選んでいる文章モデルの ID。取得前は null */
  textModel: string | null;
  /** 選んでいる画像モデルの ID。取得前は null */
  imageModel: string | null;
  /** 保存している最中 */
  saving: boolean;
  /** 直近の保存が失敗した */
  saveFailed: boolean;
  selectTextModel: (id: string) => void;
  selectImageModel: (id: string) => void;
}

export function useNanogptSettings(): NanogptSettingsData {
  const { syncNanogptStatus } = useSettings();
  const [models, setModels] = useState<NanogptModels | null>(null);
  const [textModel, setTextModel] = useState<string | null>(null);
  const [imageModel, setImageModel] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadModels = useCallback(async () => {
    try {
      const next = await fetchNanogptModels();
      if (mountedRef.current) setModels(next);
    } catch (error) {
      console.warn("Failed to fetch the NanoGPT models:", error);
    }
  }, []);

  useEffect(() => {
    void loadModels();
    void (async () => {
      try {
        const settings = await fetchUserSettings();
        if (!mountedRef.current) return;
        setTextModel(settings.nanogpt_text_model ?? null);
        setImageModel(settings.nanogpt_image_model ?? null);
      } catch (error) {
        console.warn("Failed to fetch the NanoGPT settings:", error);
      }
    })();
  }, [loadModels]);

  const save = useCallback(
    async (
      update: { nanogpt_text_model: string } | { nanogpt_image_model: string },
      revert: () => void,
    ) => {
      setSaving(true);
      setSaveFailed(false);
      try {
        const saved = await updateUserSettings(update);
        // 画像モデルで「いまの絵を元に描き変えられるか」が変わる
        syncNanogptStatus(saved);
        // 絵を読むモデルは、選んだ文章モデルで変わる
        void loadModels();
      } catch (error) {
        console.error("Failed to save the NanoGPT model:", error);
        if (mountedRef.current) {
          revert();
          setSaveFailed(true);
        }
      } finally {
        if (mountedRef.current) setSaving(false);
      }
    },
    [loadModels, syncNanogptStatus],
  );

  const selectTextModel = useCallback(
    (id: string) => {
      const previous = textModel;
      setTextModel(id);
      void save({ nanogpt_text_model: id }, () => setTextModel(previous));
    },
    [save, textModel],
  );

  const selectImageModel = useCallback(
    (id: string) => {
      const previous = imageModel;
      setImageModel(id);
      void save({ nanogpt_image_model: id }, () => setImageModel(previous));
    },
    [imageModel, save],
  );

  return {
    models,
    textModel,
    imageModel,
    saving,
    saveFailed,
    selectTextModel,
    selectImageModel,
  };
}
