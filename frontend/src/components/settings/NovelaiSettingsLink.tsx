/**
 * 注記から、設定の「NovelAI の利用」を開くボタン。
 *
 * 「補助の文章生成」を名前で案内している場所に置く。
 * 暗い画面と白いダイアログの両方に置くので、色は周りの文字色に合わせる。
 */

import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { getSettingsCategoryPath } from "../../routes";
import "./NovelaiSettingsLink.css";

interface NovelaiSettingsLinkProps {
  /** 移る直前に行う処理(ダイアログを閉じるなど) */
  onNavigate?: () => void;
}

export default function NovelaiSettingsLink({
  onNavigate,
}: NovelaiSettingsLinkProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  return (
    <button
      type="button"
      className="novelai-settings-link"
      onClick={() => {
        onNavigate?.();
        navigate(getSettingsCategoryPath("novelai"));
      }}
    >
      {t("settings.openNovelaiSettings")}
    </button>
  );
}
