/**
 * NanoGPT の文章モデル・画像モデルを選ぶ欄。
 * 設定画面「NanoGPT」と通常プレイの右パネルで共用する。見た目(クラス名)は置く場所が決める。
 */
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";

interface NanoGptModelSelectProps {
  data: NanogptSettingsData;
  className: string;
  testId: string;
}

export function NanoGptTextModelSelect({
  data,
  className,
  testId,
  compact = false,
}: NanoGptModelSelectProps & {
  /** 幅の狭い場所(右パネル)向けに、入力トークンの倍率を短く書く */
  compact?: boolean;
}) {
  const { t } = useTranslation();
  const models = data.models?.text_models ?? [];

  return (
    <select
      className={className}
      value={data.textModel ?? ""}
      onChange={(event) => data.selectTextModel(event.target.value)}
      disabled={data.textModel === null || models.length === 0}
      aria-label={t("settings.nanogpt.textModel")}
      data-testid={testId}
    >
      {models.length === 0 && (
        <option value={data.textModel ?? ""}>{data.textModel ?? ""}</option>
      )}
      {models.map((model) => (
        <option key={model.id} value={model.id}>
          {[
            model.label,
            model.id === data.models?.default_text_model
              ? t("settings.nanogpt.defaultMark")
              : "",
            model.input_multiplier > 1
              ? t(
                  compact
                    ? "settings.nanogpt.inputMultiplierShort"
                    : "settings.nanogpt.inputMultiplier",
                  { multiplier: model.input_multiplier },
                )
              : "",
          ]
            .filter(Boolean)
            .join(" ")}
        </option>
      ))}
    </select>
  );
}

export function NanoGptImageModelSelect({
  data,
  className,
  testId,
}: NanoGptModelSelectProps) {
  const { t } = useTranslation();
  const models = data.models?.image_models ?? [];

  return (
    <select
      className={className}
      value={data.imageModel ?? ""}
      onChange={(event) => data.selectImageModel(event.target.value)}
      disabled={data.imageModel === null || models.length === 0}
      aria-label={t("settings.nanogpt.imageModel")}
      data-testid={testId}
    >
      {models.length === 0 && (
        <option value={data.imageModel ?? ""}>{data.imageModel ?? ""}</option>
      )}
      {models.map((model) => (
        <option key={model.id} value={model.id}>
          {[
            model.label,
            model.id === data.models?.default_image_model
              ? t("settings.nanogpt.defaultMark")
              : "",
            model.edit ? t("settings.nanogpt.editMark") : "",
          ]
            .filter(Boolean)
            .join(" ")}
        </option>
      ))}
    </select>
  );
}

/** 文章モデルの注記(入力トークンの倍率・絵を読むモデル・成人向けの扱い) */
export function useNanogptTextModelNote(data: NanogptSettingsData): string {
  const { t } = useTranslation();
  const { state } = useSettings();
  // いまの絵を読むのは、画像を NanoGPT で描く構成だけ(NovelAI で描く構成では読まない)
  const readsPicture = state.imageProvider === "nanogpt";
  const models = data.models?.text_models ?? [];
  const visionModel = models.find(
    (model) => model.id === data.models?.vision_model,
  );
  const selected = models.find((model) => model.id === data.textModel);

  return [
    selected && selected.input_multiplier > 1
      ? t("settings.nanogpt.inputMultiplierNote", {
          model: selected.label,
          multiplier: selected.input_multiplier,
        })
      : "",
    readsPicture && visionModel && selected && !selected.vision
      ? t(
          visionModel.input_multiplier > 1
            ? "settings.nanogpt.visionNoteMultiplier"
            : "settings.nanogpt.visionNote",
          {
            model: visionModel.label,
            multiplier: visionModel.input_multiplier,
          },
        )
      : "",
    t("settings.nanogpt.textModelNote"),
  ]
    .filter(Boolean)
    .join(" ")
    .trim();
}

/** いまの絵を元に描き変えられる画像モデルの名前(一覧を読む前は既定の名前) */
export function nanogptEditModelLabel(data: NanogptSettingsData): string {
  const editModel = data.models?.image_models.find((model) => model.edit);
  return editModel?.label ?? "Qwen Image";
}
