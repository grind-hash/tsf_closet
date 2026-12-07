import { useTranslation } from "react-i18next";
import { useSettings } from "../../../contexts/SettingsContext";
import { useNanogptSettings } from "../../../hooks/useNanogptSettings";
import {
  NanoGptImageModelSelect,
  NanoGptTextModelSelect,
  nanogptEditModelLabel,
  useNanogptTextModelNote,
} from "../../nanogpt/NanoGptModelSelect";

/**
 * NanoGPT のモデルの選択(文章か画像を NanoGPT で生成する構成で出す)。
 * 設定画面「NanoGPT」と同じ値を編集し、選んだモデルは次の生成から使う。
 * 画像モデルの欄は、画像を NanoGPT で描く構成のときだけ出す(絵だけ NovelAI で描く構成では出さない)。
 */
export default function NanoGptSettingsSection() {
  const { t } = useTranslation();
  const { state } = useSettings();
  const data = useNanogptSettings();
  const textModelNote = useNanogptTextModelNote(data);
  const drawsImages = state.imageProvider === "nanogpt";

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

      {drawsImages && (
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
      )}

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
