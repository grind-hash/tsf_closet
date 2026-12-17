/**
 * NanoGPT の文章モデル・画像モデルを選ぶ欄。
 * 設定画面「NanoGPT」と通常プレイの右パネルで共用する。見た目(クラス名)は置く場所が決める。
 */
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import type {
  NanogptModelKind,
  NanogptSettingsData,
} from "../../hooks/useNanogptSettings";
import {
  formatNanogptUnitUsd,
  nanogptHasNoAllowance,
  nanogptModelBlocked,
} from "../../utils/nanogptUsage";
import { nanogptSaveErrorText } from "./nanogptModelReasons";

interface NanoGptModelSelectProps {
  data: NanogptSettingsData;
  className: string;
  testId: string;
}

/**
 * 選択肢を「確認済みのモデル」と「自分で選んだモデル」(NanoGPT の一覧から選んだ、
 * 動作を確かめていないモデル)に分けて並べる。自分で選んだモデルが無ければ分けない。
 * いまのキーでは使えないモデルも、キーを戻せばまた選べるよう、理由を添えて残す。
 */
function ModelOptionGroups<
  Model extends {
    id: string;
    label: string;
    verified?: boolean;
    included?: boolean | null;
  },
>({
  models,
  optionText,
}: {
  models: Model[];
  /** 選べるモデルの選択肢の文言 */
  optionText: (model: Model) => string;
}) {
  const { t } = useTranslation();
  const { nanogpt } = useSettings();
  const renderOption = (model: Model): ReactNode => {
    const blocked = nanogptModelBlocked(model, nanogpt?.usage);
    return (
      <option key={model.id} value={model.id} disabled={blocked}>
        {blocked
          ? `${model.label} ${t("settings.nanogpt.notIncludedMark")}`
          : optionText(model)}
      </option>
    );
  };
  const verified = models.filter((model) => model.verified !== false);
  const custom = models.filter((model) => model.verified === false);
  if (custom.length === 0) return <>{verified.map(renderOption)}</>;
  return (
    <>
      <optgroup label={t("settings.nanogpt.groupVerified")}>
        {verified.map(renderOption)}
      </optgroup>
      <optgroup label={t("settings.nanogpt.groupCustom")}>
        {custom.map(renderOption)}
      </optgroup>
    </>
  );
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
  const { nanogpt } = useSettings();
  // 入力トークンの倍率はサブスクリプションの枠の数え方なので、従量課金専用のキーでは添えない
  const showMultiplier = nanogpt?.usage?.payg_only !== true;
  const models = data.models?.text_models ?? [];

  return (
    <select
      className={className}
      value={data.textModel ?? ""}
      onChange={(event) => data.selectTextModel(event.target.value)}
      disabled={
        data.saving !== null ||
        data.removing !== null ||
        data.textModel === null ||
        models.length === 0
      }
      aria-label={t("settings.nanogpt.textModel")}
      data-testid={testId}
    >
      {models.length === 0 && (
        <option value={data.textModel ?? ""}>{data.textModel ?? ""}</option>
      )}
      <ModelOptionGroups
        models={models}
        optionText={(model) =>
          [
            model.label,
            model.id === data.models?.default_text_model
              ? t("settings.nanogpt.defaultMark")
              : "",
            model.verified === false
              ? t("settings.nanogpt.unverifiedMark")
              : "",
            showMultiplier && model.input_multiplier > 1
              ? t(
                  compact
                    ? "settings.nanogpt.inputMultiplierShort"
                    : "settings.nanogpt.inputMultiplier",
                  { multiplier: model.input_multiplier },
                )
              : "",
          ]
            .filter(Boolean)
            .join(" ")
        }
      />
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
        data.saving !== null ||
        data.removing !== null ||
        data.imageModel === null ||
        models.length === 0
      }
      aria-label={t("settings.nanogpt.imageModel")}
      data-testid={testId}
    >
      {models.length === 0 && (
        <option value={data.imageModel ?? ""}>{data.imageModel ?? ""}</option>
      )}
      <ModelOptionGroups
        models={models}
        optionText={(model) => {
          const marks = [
            model.id === data.models?.default_image_model
              ? t("settings.nanogpt.defaultMark")
              : "",
            model.verified === false
              ? t("settings.nanogpt.unverifiedMark")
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
          return parts.filter(Boolean).join(" ");
        }}
      />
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

/**
 * 選択欄のすぐ下に出す知らせ(どちらも無ければ何も描画しない)。
 * - 選んでいるモデルが、いまのキーでは使えないこと(キーを切り替えたあとに残っている場合)
 * - 選んだモデルを保存できなかったことと、その理由
 */
export function NanoGptModelAlerts({
  data,
  kind,
  warningClassName,
  errorClassName,
  testId,
}: {
  data: NanogptSettingsData;
  kind: NanogptModelKind;
  warningClassName: string;
  errorClassName: string;
  testId: string;
}) {
  const { t } = useTranslation();
  const { nanogpt } = useSettings();
  const models =
    (kind === "text" ? data.models?.text_models : data.models?.image_models) ??
    [];
  const selectedId = kind === "text" ? data.textModel : data.imageModel;
  const selected = models.find((model) => model.id === selectedId);
  const error = data.saveError?.kind === kind ? data.saveError : null;
  return (
    <>
      {selected && nanogptModelBlocked(selected, nanogpt?.usage) && (
        <div className={warningClassName} data-testid={`${testId}-blocked`}>
          {t("settings.nanogpt.notIncludedSelected", { model: selected.label })}
        </div>
      )}
      {error && (
        <div
          className={errorClassName}
          role="alert"
          data-testid={`${testId}-save-error`}
        >
          {nanogptSaveErrorText(
            t,
            error,
            models.find((model) => model.id === error.id)?.label ?? error.id,
          )}
        </div>
      )}
    </>
  );
}

/**
 * 文章モデルの注記(入力トークンの倍率・単価・絵を読むモデル・成人向けの扱い)。
 * 単価は、残高から支払うことのあるキーのときだけ添える。
 */
export function useNanogptTextModelNote(data: NanogptSettingsData): string {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const usage = nanogpt?.usage;
  // 従量課金専用のキーでは、サブスクリプションの枠の数え方は関わらない
  const paygOnly = usage?.payg_only === true;
  const paysFromBalance = paygOnly || usage?.subscription_only === false;
  // いまの絵を読むのは、画像を NanoGPT で描く構成だけ(NovelAI で描く構成では読まない)
  const readsPicture = state.imageProvider === "nanogpt";
  const models = data.models?.text_models ?? [];
  const visionModel = models.find(
    (model) => model.id === data.models?.vision_model,
  );
  const selected = models.find((model) => model.id === data.textModel);

  return [
    selected && selected.verified === false
      ? t("settings.nanogpt.unverifiedNote", { model: selected.label })
      : "",
    selected && selected.input_multiplier > 1 && !paygOnly
      ? t("settings.nanogpt.inputMultiplierNote", {
          model: selected.label,
          multiplier: selected.input_multiplier,
        })
      : "",
    selected && paysFromBalance
      ? t("settings.nanogpt.textPriceNote", {
          model: selected.label,
          prompt: formatNanogptUnitUsd(selected.prompt_usd),
          completion: formatNanogptUnitUsd(selected.completion_usd),
        })
      : "",
    readsPicture && visionModel && selected && !selected.vision
      ? t(
          visionModel.input_multiplier > 1 && !paygOnly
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

/**
 * 画像モデルの選択欄に添える注記。置く場所ごとの説明(base)の前後に、選んでいるモデルが
 * 未確認であること・サブスクリプションの対象外で 1 枚ごとに残高から支払うことと、
 * 選択肢の料金の意味を足す。
 */
export function useNanogptImageModelNote(
  data: NanogptSettingsData,
  base: string,
): string {
  const { t } = useTranslation();
  const { nanogpt } = useSettings();
  const usage = nanogpt?.usage ?? null;
  // サブスクリプションの枠が無いキーでは、どの画像モデルも残高から支払う
  const noAllowance = nanogptHasNoAllowance(usage);
  const selected = data.models?.image_models.find(
    (model) => model.id === data.imageModel,
  );
  // Subscription only のキーでは対象外のモデルを使えないので、残高から支払うことは無い。
  // 対象か分からない(null)ときは、思わぬ支払いを避けるため対象外と同じに扱う
  const notIncluded =
    (selected?.included === false || selected?.included === null) &&
    !noAllowance &&
    usage?.subscription_only !== true;

  return [
    selected && selected.verified === false
      ? t("settings.nanogpt.imageUnverifiedNote", { model: selected.label })
      : "",
    selected && notIncluded
      ? t("settings.nanogpt.imageNotIncludedNote", { model: selected.label })
      : "",
    base,
    t(
      noAllowance
        ? "settings.nanogpt.imagePriceNotePayg"
        : "settings.nanogpt.imagePriceNote",
    ),
  ]
    .filter(Boolean)
    .join(" ");
}

/** いまの絵を元に描き変えられる画像モデルの名前(一覧を読む前は既定の名前) */
export function nanogptEditModelLabel(data: NanogptSettingsData): string {
  const editModel = data.models?.image_models.find((model) => model.edit);
  return editModel?.label ?? "Qwen Image";
}
