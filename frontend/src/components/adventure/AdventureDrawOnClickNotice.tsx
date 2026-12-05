import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import { drawingNeedsClick } from "../../utils/imageGenerationPolicy";
import { readStorageFlag, writeStorageFlag } from "../../utils/storage";
import NovelaiSettingsLink from "../settings/NovelaiSettingsLink";
import ConfirmDialog from "../ui/ConfirmDialog";

/** 一度読んだら出さないためのフラグ(ブラウザごと) */
export const DRAW_ON_CLICK_NOTICE_SEEN_KEY =
  "adventure_draw_on_click_notice_seen";

/**
 * NovelAI で絵を 1 枚ずつ描くようになったことを、TSFシナリオで一度だけ知らせる。
 * 文章も NovelAI だけで作る構成では、手番の文章生成を 1 回にしたことと、
 * 補助の文章生成の送り先を変える設定への入口も出す。
 * 一覧とプレイ画面の両方に置き、先に開いた方で出す。
 * 「NovelAI でも以前の動きを使う」が ON の人に出さないよう、ユーザー設定を
 * 読み終えてから判定する。
 */
export default function AdventureDrawOnClickNotice() {
  const { t } = useTranslation();
  const { state: settingsState } = useSettings();
  const [seen, setSeen] = useState(() =>
    readStorageFlag("local", DRAW_ON_CLICK_NOTICE_SEEN_KEY),
  );
  const open =
    !seen &&
    settingsState.userSettingsLoaded &&
    drawingNeedsClick(settingsState);

  const close = () => {
    writeStorageFlag("local", DRAW_ON_CLICK_NOTICE_SEEN_KEY, true);
    setSeen(true);
  };

  return (
    <ConfirmDialog
      open={open}
      title={t("adventure.drawOnClickNotice.title")}
      confirmLabel={t("adventure.drawOnClickNotice.confirm")}
      onConfirm={close}
      onCancel={close}
      testId="adventure-draw-on-click-notice"
    >
      <p>{t("adventure.drawOnClickNotice.reason")}</p>
      <p>{t("adventure.drawOnClickNotice.howTo")}</p>
      {settingsState.novelaiAuxTextLimited && (
        <>
          <p>{t("adventure.drawOnClickNotice.textToo")}</p>
          <p>{t("adventure.drawOnClickNotice.auxHint")}</p>
          <NovelaiSettingsLink onNavigate={close} />
        </>
      )}
    </ConfirmDialog>
  );
}
