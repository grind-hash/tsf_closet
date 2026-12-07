import { useTranslation } from "react-i18next";
import { useNanogptSettings } from "../../../hooks/useNanogptSettings";
import {
  NanoGptImageModelSelect,
  NanoGptTextModelSelect,
  nanogptEditModelLabel,
  useNanogptTextModelNote,
} from "../../nanogpt/NanoGptModelSelect";

/**
 * NanoGPT のモデルの選択(画像の生成元が NanoGPT のときだけ)。
 * 設定画面「NanoGPT」と同じ値を編集し、選んだモデルは次の生成から使う。
 */
export default function NanoGptSettingsSection() {
  const { t } = useTranslation();
  const data = useNanogptSettings();
  const textModelNote = useNanogptTextModelNote(data);

  return (
    <section className="right-panel__section" data-testid="right-panel-nanogpt">
      <h4 className="right-panel__section-title">
        {t("rightPanel.nanogptModels")}
      </h4>

      <div className="right-panel__form-group">
        <label className="right-panel__label">
          {t("settings.nanogpt.textModel")}
        </label>
        <NanoGptTextModelSelect
          data={data}
          className="right-panel__select"
          testId="right-panel-nanogpt-text-model"
          compact
        />
        <small className="right-panel__hint">{textModelNote}</small>
      </div>

      <div className="right-panel__form-group">
        <label className="right-panel__label">
          {t("settings.nanogpt.imageModel")}
        </label>
        <NanoGptImageModelSelect
          data={data}
          className="right-panel__select"
          testId="right-panel-nanogpt-image-model"
        />
        <small className="right-panel__hint">
          {t("rightPanel.nanogptImageModelHint", {
            model: nanogptEditModelLabel(data),
          })}
        </small>
      </div>

      {data.saveFailed && (
        <small
          className="right-panel__hint"
          role="alert"
          style={{ color: "var(--text-warning, #e0a050)" }}
        >
          {t("settings.nanogpt.saveFailed")}
        </small>
      )}
      <small className="right-panel__hint">
        {t("rightPanel.nanogptModelsHint")}
      </small>
    </section>
  );
}
