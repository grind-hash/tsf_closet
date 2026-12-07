/**
 * 設定画面「補助の文章生成」の中の、設定ファイルで準備する送り先
 * (OpenRouter・自分のサーバー・NanoGPT)の欄。
 *
 * 設定ファイルに書き足す内容をコピーできる形で出し、起動し直すよう案内する。
 * 設定済みかどうかはサーバーの設定から決まり、ここからは変えられない。
 */
import { useTranslation } from "react-i18next";
import type { AuxTextProviderDetails } from "../../apis/settings";
import CommandLine from "./CommandLine";
import SetupSection, { type SetupChoice } from "./SetupSection";

export type ConfigFileProvider = "openrouter" | "selfhost" | "nanogpt";

/** 設定ファイルに書き足す内容。モデル名は例で、利用者が書き換える */
const CONFIG_LINES: Record<ConfigFileProvider, string> = {
  openrouter: [
    "OPENROUTER_API_KEY=",
    "OPENROUTER_LLM_MODEL=x-ai/grok-4.3",
    "OPENROUTER_LLM_TIMEOUT=120",
  ].join("\n"),
  selfhost: [
    "LITELLM_BASE_URL=http://127.0.0.1:4000",
    "LITELLM_API_KEY=your_api_key_here",
    "LITELLM_LLM_MODEL=ministral-3:3b-instruct-2512-q4_K_M",
    "LITELLM_FEELING_MODEL=ministral-3:3b-instruct-2512-q4_K_M",
    "LITELLM_REQUEST_TIMEOUT=1800",
  ].join("\n"),
  nanogpt: "NANOGPT_API_KEY=",
};

/** API キーを作るページ(キーを自分で用意する送り先だけ) */
const KEY_PAGE_URLS: Partial<Record<ConfigFileProvider, string>> = {
  openrouter: "https://openrouter.ai/keys",
  nanogpt: "https://nano-gpt.com/api",
};

interface ConfigFileSetupProps {
  provider: ConfigFileProvider;
  /** 一覧の行としての送り先(選んでいるあいだは準備の欄を開く) */
  choice: SetupChoice;
  /** サーバーの設定ファイルに設定があるか */
  configured: boolean;
  details?: AuxTextProviderDetails;
}

export default function ConfigFileSetup({
  provider,
  choice,
  configured,
  details,
}: ConfigFileSetupProps) {
  const { t } = useTranslation();
  const statusText = t(
    configured
      ? "settings.configSetup.statusReady"
      : "settings.configSetup.statusUnset",
  );
  const models = (details?.models ?? []).filter(Boolean);
  const readyDesc = [
    provider === "selfhost" && details?.base_url
      ? t("settings.configSetup.baseUrl", { url: details.base_url })
      : "",
    models.length > 0
      ? t("settings.configSetup.models", { models: models.join("・") })
      : "",
    choice.selected ? "" : t("settings.configSetup.readyNotSelected"),
  ]
    .filter(Boolean)
    .join(" ");
  const variant = configured ? "ready" : "idle";
  const keyPageUrl = KEY_PAGE_URLS[provider];

  return (
    <SetupSection
      choice={choice}
      setupTitle={t(`settings.configSetup.${provider}.title` as const)}
      status={statusText}
      variant={variant}
    >
      <p className="setup-section__text">
        {t(`settings.configSetup.${provider}.intro` as const)}
      </p>

      <div
        className={`speech-settings__banner speech-settings__banner--${variant}`}
        role="status"
      >
        <span className="speech-settings__banner-indicator" aria-hidden="true">
          <span className="speech-settings__banner-dot" />
        </span>
        <span className="speech-settings__banner-body">
          <span className="speech-settings__banner-title">{statusText}</span>
          <span className="speech-settings__banner-sub">
            {configured ? readyDesc : t("settings.configSetup.unsetDesc")}
          </span>
        </span>
      </div>

      <ol className="setup-section__steps">
        {keyPageUrl && provider !== "selfhost" && (
          <li>
            {t(`settings.configSetup.${provider}.keyStep` as const)}
            <div>
              <a
                className="speech-settings__button setup-section__link"
                href={keyPageUrl}
                target="_blank"
                rel="noreferrer"
              >
                {t(`settings.configSetup.${provider}.openKeyPage` as const)}
              </a>
            </div>
          </li>
        )}
        <li>
          {t("settings.configSetup.fileStep")}
          <CommandLine command={CONFIG_LINES[provider]} />
        </li>
        <li>{t(`settings.configSetup.${provider}.editStep` as const)}</li>
        <li>{t("settings.configSetup.restartStep")}</li>
      </ol>

      <p className="setup-section__text">
        {t(`settings.configSetup.${provider}.note` as const)}
      </p>
    </SetupSection>
  );
}
