import { useTranslation } from "react-i18next";
import { useSettings } from "../../../contexts/SettingsContext";
import { useNanogptSettings } from "../../../hooks/useNanogptSettings";
import NanoGptCustomModels from "../../nanogpt/NanoGptCustomModels";
import NanoGptModelPicker from "../../nanogpt/NanoGptModelPickerModal";
import {
  NanoGptImageModelSelect,
  NanoGptModelAlerts,
  NanoGptModelsLoadError,
  NanoGptTextModelSelect,
  nanogptEditModelLabel,
  useNanogptImageModelNote,
  useNanogptTextModelNote,
} from "../../nanogpt/NanoGptModelSelect";

/**
 * NanoGPT のモデルの選択(文章か画像を NanoGPT で生成する構成で出す)。
 * 設定画面「NanoGPT」と同じ値を編集し、選んだモデルは次の生成から使う。
 * 画像モデルの欄は、画像を NanoGPT で描く構成のときだけ出す(絵だけ NovelAI で描く構成では出さない)。
 * 画像を NanoGPT で描く構成では「NovelAI 画像設定」の欄が出ないので、その理由も添える。
 * サロンの ⚙ でも使う(サロンは NovelAI の設定が効かないことを自前で伝えるので novelaiNote を切る)。
 */
export default function NanoGptSettingsSection({
  novelaiNote = true,
}: {
  /** 画像を NanoGPT で描く構成で、NovelAI 画像設定が使えないことを添えるか */
  novelaiNote?: boolean;
}) {
  const { t } = useTranslation();
  const { state } = useSettings();
  const data = useNanogptSettings();
  const textModelNote = useNanogptTextModelNote(data);
  const imageModelNote = useNanogptImageModelNote(
    data,
    t("rightPanel.nanogptImageModelHint", {
      model: nanogptEditModelLabel(data),
    }),
  );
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
        <NanoGptModelPicker
          kind="text"
          data={data}
          buttonClassName="right-panel__btn-secondary nanogpt-picker-open"
          testId="right-panel-nanogpt-text-picker"
        />
        <NanoGptCustomModels
          kind="text"
          data={data}
          testId="right-panel-nanogpt-text-custom"
        />
        <NanoGptModelAlerts
          data={data}
          kind="text"
          warningClassName="right-panel__hint right-panel__nanogpt-alert"
          errorClassName="right-panel__hint right-panel__nanogpt-alert"
          testId="right-panel-nanogpt-text"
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
            compact
          />
          <NanoGptModelPicker
            kind="image"
            data={data}
            buttonClassName="right-panel__btn-secondary nanogpt-picker-open"
            testId="right-panel-nanogpt-image-picker"
          />
          <NanoGptCustomModels
            kind="image"
            data={data}
            testId="right-panel-nanogpt-image-custom"
          />
          <NanoGptModelAlerts
            data={data}
            kind="image"
            warningClassName="right-panel__hint right-panel__nanogpt-alert"
            errorClassName="right-panel__hint right-panel__nanogpt-alert"
            testId="right-panel-nanogpt-image"
          />
          <small className="right-panel__hint">{imageModelNote}</small>
        </div>
      )}

      <NanoGptModelsLoadError
        data={data}
        className="right-panel__hint right-panel__nanogpt-models-error"
        buttonClassName="right-panel__btn-secondary"
        testId="right-panel-nanogpt-models-error"
      />
      <small className="right-panel__hint">
        {t("rightPanel.nanogptModelsHint")}
      </small>
      {drawsImages && novelaiNote && (
        <small
          className="right-panel__hint"
          data-testid="right-panel-novelai-unavailable"
        >
          {t("rightPanel.novelaiSettingsUnavailable")}
        </small>
      )}
    </section>
  );
}
