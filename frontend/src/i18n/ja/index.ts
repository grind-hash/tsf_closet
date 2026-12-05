// 日本語の翻訳リソース。名前空間ごとのファイルを 1 つのオブジェクトにまとめる。
// キーの追加・変更は ja と en の両方に行うこと（型チェックで乖離を検出する）。

import { achievements } from "./achievements";
import { achievementToast } from "./achievementToast";
import { adventure } from "./adventure";
import { apiKeyConsent } from "./apiKeyConsent";
import { appLoading } from "./appLoading";
import { bgmTest } from "./bgmTest";
import { branchSession } from "./branchSession";
import { character } from "./character";
import { characterChat } from "./characterChat";
import { characterPanel } from "./characterPanel";
import { characters } from "./characters";
import { chat } from "./chat";
import { common } from "./common";
import { consentDeclined } from "./consentDeclined";
import { endings } from "./endings";
import { favoritePrompts } from "./favoritePrompts";
import { favorites } from "./favorites";
import { gallery } from "./gallery";
import { gameplay } from "./gameplay";
import { guide } from "./guide";
import { hakoniwa } from "./hakoniwa";
import { imagePreview } from "./imagePreview";
import { inpaint } from "./inpaint";
import { layout } from "./layout";
import { menu } from "./menu";
import { novelaiTextPolicy } from "./novelaiTextPolicy";
import { novelaiWarning } from "./novelaiWarning";
import { promptExpander } from "./promptExpander";
import { rightPanel } from "./rightPanel";
import { salon } from "./salon";
import { sessionList } from "./sessionList";
import { settings } from "./settings";

export const ja = {
  menu,
  guide,
  layout,
  adventure,
  bgmTest,
  settings,
  common,
  rightPanel,
  characterPanel,
  branchSession,
  sessionList,
  imagePreview,
  achievementToast,
  inpaint,
  chat,
  gameplay,
  gallery,
  favorites,
  favoritePrompts,
  achievements,
  endings,
  novelaiWarning,
  novelaiTextPolicy,
  appLoading,
  consentDeclined,
  apiKeyConsent,
  character,
  characterChat,
  characters,
  promptExpander,
  salon,
  hakoniwa,
};
