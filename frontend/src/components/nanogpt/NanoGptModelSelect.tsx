/**
 * NanoGPT の文章モデル・画像モデルを選ぶ欄。
 * 設定画面「NanoGPT」と通常プレイの右パネルで共用する。見た目(クラス名)は置く場所が決める。
 */
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import { formatNanogptUnitUsd } from "../../utils/nanogptUsage";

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
      disabled={
        data.saving !== null || data.textModel === null || models.length === 0
      }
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
  compact = false,
}: NanoGptModelSelectProps & {
  /** 幅の狭い場所(右パネル・サロンの設定)向けに、1 枚あたりの料金を短く書きモデル名の直後に置く */
  compact?: boolean;
}) {
  const { t } = useTranslation();
  const models = data.models?.image_models ?? [];

  return (
    <select
      className={className}
      value={data.imageModel ?? ""}
      onChange={(event) => data.selectImageModel(event.target.value)}
      disabled={
        data.saving !== null || data.imageModel === null || models.length === 0
      }
      aria-label={t("settings.nanogpt.imageModel")}
      data-testid={testId}
    >
      {models.length === 0 && (
        <option value={data.imageModel ?? ""}>{data.imageModel ?? ""}</option>
      )}
      {models.map((model) => {
        const marks = [
          model.id === data.models?.default_image_model
            ? t("settings.nanogpt.defaultMark")
            : "",
          model.edit ? t("settings.nanogpt.editMark") : "",
        ];
        // サブスクリプションの枠の中なら請求されないので、従量課金のときの目安として添える
        const price =
          model.usd_per_image > 0
            ? t(
                compact
                  ? "settings.nanogpt.pricePerImageShort"
                  : "settings.nanogpt.pricePerImage",
                { amount: formatNanogptUnitUsd(model.usd_per_image) },
              )
            : "";
        // 狭い欄では閉じた表示の末尾が切れるため、金額が途中で切れないようモデル名の直後に置く
        const parts = compact
          ? [model.label, price, ...marks]
          : [model.label, ...marks, price];
        return (
          <option key={model.id} value={model.id}>
            {parts.filter(Boolean).join(" ")}
          </option>
        );
      })}
    </select>
  );
}

/**
 * モデルの一覧を読めなかったときの知らせと、読み直すボタン(読めていれば何も描画しない)。
 * 一覧が無いと選択欄を操作できないので、選択欄のそばに置く。
 */
export function NanoGptModelsLoadError({
  data,
  className,
  buttonClassName,
  testId,
}: {
  data: NanogptSettingsData;
  className: string;
  buttonClassName: string;
  testId: string;
}) {
  const { t } = useTranslation();
  if (!data.modelsFailed) return null;
  return (
    <div className={className} role="alert" data-testid={testId}>
      <span>{t("settings.nanogpt.modelsLoadFailed")}</span>
      <button
        type="button"
        className={buttonClassName}
        onClick={data.reloadModels}
        disabled={data.modelsLoading}
        aria-busy={data.modelsLoading}
        data-testid={`${testId}-reload`}
      >
        {t(
          data.modelsLoading
            ? "settings.nanogpt.modelsReloading"
            : "settings.nanogpt.modelsReload",
        )}
      </button>
    </div>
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
