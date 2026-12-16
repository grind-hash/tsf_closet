/**
 * NanoGPT のモデルを選べない理由の文言。
 * 「ほかのモデルを探す」の行と、選んだモデルを保存できなかったときの知らせで共用する。
 */
import type { TFunction } from "i18next";
import type { NanogptModelErrorCode } from "../../apis/nanogpt";
import type { NanogptSaveError } from "../../hooks/useNanogptSettings";

export const NANOGPT_REASON_LABELS = {
  price: "settings.nanogpt.picker.reasonPrice",
  sizes: "settings.nanogpt.picker.reasonSizes",
  needs_image: "settings.nanogpt.picker.reasonNeedsImage",
  vector: "settings.nanogpt.picker.reasonVector",
  not_included: "settings.nanogpt.picker.reasonNotIncluded",
  not_found: "settings.nanogpt.reasonNotFound",
  list_unavailable: "settings.nanogpt.reasonListUnavailable",
} as const satisfies Record<NanogptModelErrorCode, string>;

function isModelErrorCode(code: string | null): code is NanogptModelErrorCode {
  return code !== null && Object.hasOwn(NANOGPT_REASON_LABELS, code);
}

/** 保存できなかったことの知らせ。理由が分かれば、モデルの名前と理由を書く */
export function nanogptSaveErrorText(
  t: TFunction,
  error: NanogptSaveError,
  label: string,
): string {
  if (!isModelErrorCode(error.code)) return t("settings.nanogpt.saveFailed");
  return t("settings.nanogpt.saveRejected", {
    model: label,
    reason: t(NANOGPT_REASON_LABELS[error.code]),
  });
}
