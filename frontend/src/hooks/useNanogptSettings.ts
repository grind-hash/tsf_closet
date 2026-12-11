/**
 * NanoGPT のモデルの選択(選んでいるモデルと、選べるモデルの一覧)。
 * 設定画面「NanoGPT」と、通常プレイの右パネルで使う。
 * 選んでいるモデルはバックエンドの users に保存し、SettingsContext の値を正とする。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchNanogptModels, type NanogptModels } from "../apis/nanogpt";
import { updateUserSettings } from "../apis/settings";
import { useSettings } from "../contexts/SettingsContext";

export interface NanogptSettingsData {
  /** 選べるモデル。取得前・取得失敗では null */
  models: NanogptModels | null;
  /** 選んでいる文章モデルの ID。取得前は null */
  textModel: string | null;
  /** 選んでいる画像モデルの ID。取得前は null */
  imageModel: string | null;
  /** 保存している最中のモデルの種類。保存していなければ null */
  saving: NanogptModelKind | null;
  /** 直近の保存が失敗した */
  saveFailed: boolean;
  selectTextModel: (id: string) => void;
  selectImageModel: (id: string) => void;
}

export type NanogptModelKind = "text" | "image";

export function useNanogptSettings(): NanogptSettingsData {
  const { state, syncNanogptStatus, nanogpt } = useSettings();
  const [models, setModels] = useState<NanogptModels | null>(null);
  // 保存の応答が返るまでのあいだ、選んだ値を先に見せる
  const [pending, setPending] = useState<
    Partial<Record<NanogptModelKind, string>>
  >({});
  const [saving, setSaving] = useState<NanogptModelKind | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);
  // 同意が要るかは、バックエンドの設定を読み込むまで分からない
  const canLoadModels = state.userSettingsLoaded && !nanogpt.consentRequired;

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

  // 一覧の単価と倍率はバックエンドが NanoGPT から読むので、API キー利用の同意が済むまで読まない
  useEffect(() => {
    if (!canLoadModels) return;
    void loadModels();
  }, [canLoadModels, loadModels]);

  const select = useCallback(
    async (kind: NanogptModelKind, id: string) => {
      setPending((current) => ({ ...current, [kind]: id }));
      setSaving(kind);
      setSaveFailed(false);
      try {
        const saved = await updateUserSettings(
          kind === "text"
            ? { nanogpt_text_model: id }
            : { nanogpt_image_model: id },
        );
        // 選んだモデルと、画像モデルで変わる「いまの絵を元に描き変えられるか」を映す
        syncNanogptStatus(saved);
        // 絵を読むモデルは、選んだ文章モデルで変わる
        void loadModels();
      } catch (error) {
        console.error("Failed to save the NanoGPT model:", error);
        if (mountedRef.current) setSaveFailed(true);
      } finally {
        if (mountedRef.current) {
          // 保存できたら SettingsContext の値、できなければ元の値の表示に戻る
          setPending((current) =>
            current[kind] === id ? { ...current, [kind]: undefined } : current,
          );
          setSaving((current) => (current === kind ? null : current));
        }
      }
    },
    [loadModels, syncNanogptStatus],
  );

  const selectTextModel = useCallback(
    (id: string) => void select("text", id),
    [select],
  );
  const selectImageModel = useCallback(
    (id: string) => void select("image", id),
    [select],
  );

  return {
    models,
    textModel: pending.text ?? state.nanogptTextModel,
    imageModel: pending.image ?? state.nanogptImageModel,
    saving,
    saveFailed,
    selectTextModel,
    selectImageModel,
  };
}
