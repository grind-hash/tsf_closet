/**
 * 「自分で選んだモデル」を選択欄から消すための一覧。
 * 選択欄はブラウザ標準の select で、選択肢の行に削除ボタンを置けないため、欄の下に置く。
 * 設定画面「NanoGPT」と通常プレイの右パネルで共用する。
 */
import { useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type {
  NanogptModelKind,
  NanogptSettingsData,
} from "../../hooks/useNanogptSettings";
import TrashIcon from "../characters/TrashIcon";
import "./NanoGptCustomModels.css";

interface NanoGptCustomModelsProps {
  kind: NanogptModelKind;
  data: NanogptSettingsData;
  testId: string;
}

/** 自分で選んだモデルが無ければ何も描画しない */
export default function NanoGptCustomModels({
  kind,
  data,
  testId,
}: NanoGptCustomModelsProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const listId = useId();
  const models =
    (kind === "text" ? data.models?.text_models : data.models?.image_models) ??
    [];
  const custom = models.filter((model) => model.verified === false);
  const selectedId = kind === "text" ? data.textModel : data.imageModel;
  const error = data.removeError?.kind === kind ? data.removeError : null;

  if (custom.length === 0) return null;

  const remove = async (id: string) => {
    // 押したボタンは行ごと消えるので、キーボードの位置を開閉ボタンへ戻す
    if (await data.removeCustomModel(kind, id)) toggleRef.current?.focus();
  };

  return (
    <div className="nanogpt-custom" data-testid={testId}>
      <button
        ref={toggleRef}
        type="button"
        className="nanogpt-custom__toggle"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        data-testid={`${testId}-toggle`}
      >
        <span className="nanogpt-custom__chevron" aria-hidden="true">
          {open ? "▾" : "▸"}
        </span>
        {t("settings.nanogpt.manageCustom", { count: custom.length })}
      </button>
      {open && (
        <div id={listId} className="nanogpt-custom__body">
          <ul className="nanogpt-custom__list">
            {custom.map((model) => {
              const selected = model.id === selectedId;
              const removing =
                data.removing?.kind === kind && data.removing.id === model.id;
              const label = t("settings.nanogpt.removeCustom", {
                model: model.label,
              });
              return (
                <li key={model.id} className="nanogpt-custom__row">
                  <span className="nanogpt-custom__name" title={model.id}>
                    {model.label}
                  </span>
                  {selected && (
                    <span className="nanogpt-custom__selected">
                      {t("settings.nanogpt.picker.current")}
                    </span>
                  )}
                  <button
                    type="button"
                    className="nanogpt-custom__delete"
                    onClick={() => void remove(model.id)}
                    disabled={
                      selected || data.saving !== null || data.removing !== null
                    }
                    aria-busy={removing}
                    aria-label={label}
                    title={
                      selected ? t("settings.nanogpt.removeCustomInUse") : label
                    }
                    data-testid={`${testId}-remove-${model.id}`}
                  >
                    <TrashIcon />
                  </button>
                </li>
              );
            })}
          </ul>
          <p className="nanogpt-custom__note">
            {[
              t("settings.nanogpt.removeCustomNote"),
              custom.some((model) => model.id === selectedId)
                ? t("settings.nanogpt.removeCustomInUse")
                : "",
            ]
              .filter(Boolean)
              .join(" ")}
          </p>
          {error && (
            <p className="nanogpt-custom__error" role="alert">
              {t(
                error.code === "in_use"
                  ? "settings.nanogpt.removeCustomRejected"
                  : "settings.nanogpt.removeCustomFailed",
                {
                  model:
                    custom.find((model) => model.id === error.id)?.label ??
                    error.id,
                },
              )}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
