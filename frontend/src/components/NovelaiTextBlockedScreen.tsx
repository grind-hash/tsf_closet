import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import type { NovelaiTextScreenMode } from "../utils/novelaiTextPolicy";
import MainLayout from "./layout/MainLayout";
import "./NovelaiTextBlockedScreen.css";

/**
 * NovelAI の文章生成の方針に合わせて止めたモードの代わりに出す画面。
 * 止めた理由と、使えるようにする方法(以前の動き)を案内する。止めているモードは
 * 本文も何回も作るため、補助の文章生成の送り先を選ぶだけでは使えないことも伝える。
 */
export default function NovelaiTextBlockedScreen({
  mode,
}: {
  mode: NovelaiTextScreenMode;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const modeName = t(`novelaiTextPolicy.modes.${mode}`);

  return (
    <MainLayout>
      <section
        className="novelai-text-blocked"
        data-testid="novelai-text-blocked"
        aria-labelledby="novelai-text-blocked-title"
      >
        <h1
          id="novelai-text-blocked-title"
          className="novelai-text-blocked__title"
        >
          {t("novelaiTextPolicy.title", { mode: modeName })}
        </h1>
        <p className="novelai-text-blocked__reason">
          {t("novelaiTextPolicy.reason", { mode: modeName })}
        </p>
        <h2 className="novelai-text-blocked__subtitle">
          {t("novelaiTextPolicy.howToTitle")}
        </h2>
        <ul className="novelai-text-blocked__ways">
          <li>{t("novelaiTextPolicy.howToPrevious")}</li>
        </ul>
        <p className="novelai-text-blocked__note">
          {t("novelaiTextPolicy.howToAuxNotEnough", { mode: modeName })}
        </p>
        <button
          type="button"
          className="btn btn-primary novelai-text-blocked__settings"
          onClick={() => navigate("/settings")}
        >
          {t("novelaiTextPolicy.openSettings")}
        </button>
      </section>
    </MainLayout>
  );
}
