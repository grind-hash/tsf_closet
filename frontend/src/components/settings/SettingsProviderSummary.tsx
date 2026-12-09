/**
 * 設定画面の「いまの構成」。文章と絵をどのプロバイダーで作っているかを、
 * カテゴリを替えても見える位置(ヘッダーのすぐ下)に出す。
 * 値は設定ファイルとサーバーの判定から読むだけで、ここでは変えられない。
 */
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import { PROVIDER_NAME_KEYS, resolveProviderSummary } from "./providerSummary";

export default function SettingsProviderSummary() {
  const { t } = useTranslation();
  const { state } = useSettings();
  const summary = resolveProviderSummary(state);
  if (summary === null) return null;

  const textName = t(PROVIDER_NAME_KEYS[summary.text]);
  return (
    <section
      className="settings-screen__summary"
      aria-label={t("settings.providerSummary.title")}
      data-testid="settings-provider-summary"
    >
      <span className="settings-screen__summary-title" aria-hidden="true">
        {t("settings.providerSummary.title")}
      </span>
      <dl className="settings-screen__summary-list">
        <div className="settings-screen__summary-entry">
          <dt>{t("settings.providerSummary.text")}</dt>
          <dd data-testid="settings-provider-summary-text">
            {summary.aux === null
              ? textName
              : t("settings.providerSummary.withAux", {
                  provider: textName,
                  aux: t(PROVIDER_NAME_KEYS[summary.aux]),
                })}
          </dd>
        </div>
        <div className="settings-screen__summary-entry">
          <dt>{t("settings.providerSummary.image")}</dt>
          <dd data-testid="settings-provider-summary-image">
            {t(PROVIDER_NAME_KEYS[summary.image])}
          </dd>
        </div>
      </dl>
      <p className="settings-screen__summary-note">
        {t("settings.providerSummary.note")}
      </p>
    </section>
  );
}
