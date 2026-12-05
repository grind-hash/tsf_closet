import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import type { CharacterChatThread } from "../../apis/characterChat";
import { PORTRAIT_ALPHA_OPTIONS } from "../../constants/adventure";
import {
  type AvatarExpressionKey,
  type AvatarGestureKey,
  normalizeAvatarExpression,
} from "../../constants/companionAvatar";
import { useCharacterChat } from "../../contexts/CharacterChatContext";
import { useAvatarFraming } from "../../hooks/useAvatarViewPreferences";
import { useTransparentImage } from "../../hooks/useTransparentImage";
import type { VisemeFrame } from "../../utils/visemeTimeline";
import type { AvatarRestPose } from "../adventure/avatar/avatarMotion";
import type { VrmAvatarLoadResult } from "../adventure/avatar/vrmAvatarEngine";

// three.js を含むため別チャンクにする(Adventure の対面会話モードと同じ)
const CompanionAvatarStage = lazy(
  () => import("../adventure/avatar/CompanionAvatarStage"),
);
const CharacterChatLive2D = lazy(() => import("./live2d/CharacterChatLive2D"));

export interface CharacterChatStageAvatar {
  url: string;
  /** 待機姿勢。案内役キャラだけ手を前で重ねる clasped にする */
  restPose: AvatarRestPose;
  expression: AvatarExpressionKey | null;
  gesture: AvatarGestureKey | null;
  gestureKey: string | null;
  getVoiceLevel: () => number;
  getVisemeFrame: () => VisemeFrame | null;
  onReady: (result: VrmAvatarLoadResult) => void;
  onError: (error: unknown) => void;
}

interface CharacterChatStageProps {
  thread: CharacterChatThread;
  /** 立ち絵の描き直し・姿の差し替え中 */
  busy: boolean;
  /** 発言の処理が立ち絵工程にいる */
  drawing: boolean;
  /** 描く前に、会話で頼まれた着替えを外見タグにしている */
  preparingTags?: boolean;
  onGenerate: () => void;
  /** adventure 種で run に 3D モデル(VRM)が割り当てられていれば立ち絵の代わりに置く */
  avatar?: CharacterChatStageAvatar | null;
}

const BUNDLED_PORTRAIT_FILENAME = "serena.png";

/**
 * 全画面のステージ。Adventure の対面会話モードと同じく、キャラクターを中央に
 * 大きく立たせる。生成した立ち絵(standing)は白抜きし、素材からコピーした
 * 場面画像(scene)は素通しで出す。画像が無ければ案内と生成ボタン。
 * 3D モデル(VRM)があればその枠に CompanionAvatarStage を置く。
 */
export default function CharacterChatStage({
  thread,
  busy,
  drawing,
  preparingTags = false,
  onGenerate,
  avatar,
}: CharacterChatStageProps) {
  const { t } = useTranslation();
  const { avatarFailed, expressionPreview } = useCharacterChat();
  const [framing] = useAvatarFraming();
  const live2d =
    thread.kind === "base" && thread.avatar?.mode === "live2d" && !avatarFailed;
  const standing = thread.appearance.portrait_kind === "standing";
  // 2D 立ち絵: 「表情」メニューの選択か、最新の返答の表情に合う表情差分があれば差し替える
  const latestCharacterMessage = [...(thread.messages ?? [])]
    .reverse()
    .find((message) => message.role === "character");
  const expression =
    expressionPreview ??
    normalizeAvatarExpression(latestCharacterMessage?.meta?.expression ?? null);
  const expressionUrl =
    expression && expression !== "neutral"
      ? (thread.expression_portraits?.[expression] ?? null)
      : null;
  const { url, processing } = useTransparentImage(
    avatar || live2d ? null : (expressionUrl ?? thread.portrait_url),
    standing,
    PORTRAIT_ALPHA_OPTIONS,
  );
  const working = busy || drawing;
  // 着替えたが立ち絵はまだ描いていない(NovelAI は会話の判断では描かない)。2D 立ち絵のときだけ出す
  const pending =
    Boolean(thread.appearance.portrait_pending) && !avatar && !live2d && !!url;

  return (
    <div className="character-chat-room__stage" aria-busy={working}>
      <div className="character-chat-room__backdrop" />
      {live2d ? (
        <Suspense fallback={null}>
          <CharacterChatLive2D />
        </Suspense>
      ) : avatar ? (
        <div className="character-chat-room__avatar">
          <Suspense fallback={null}>
            <CompanionAvatarStage
              fileUrl={avatar.url}
              expression={avatar.expression}
              gesture={avatar.gesture}
              gestureKey={avatar.gestureKey}
              restPose={avatar.restPose}
              framing={framing}
              getVoiceLevel={avatar.getVoiceLevel}
              getVisemeFrame={avatar.getVisemeFrame}
              onReady={avatar.onReady}
              onError={avatar.onError}
            />
          </Suspense>
        </div>
      ) : url ? (
        <img
          className={`character-chat-room__portrait${
            standing ? "" : " character-chat-room__portrait--scene"
          }${working ? " is-working" : ""}`}
          src={url}
          alt={thread.name}
        />
      ) : (
        <div className="character-chat-room__missing">
          <span className="character-chat__placeholder" aria-hidden>
            💬
          </span>
          {thread.portrait_missing && (
            <>
              <p>
                {thread.kind === "base"
                  ? t("characterChat.room.portraitMissing", {
                      file: BUNDLED_PORTRAIT_FILENAME,
                    })
                  : t("characterChat.room.portraitMissingCharacter")}
              </p>
              <button
                type="button"
                className="character-chat__secondary"
                disabled={working}
                onClick={onGenerate}
              >
                {t("characterChat.room.generatePortrait")}
              </button>
            </>
          )}
        </div>
      )}
      <div className="character-chat-room__scrim" />
      {pending && !working && !processing && (
        <div className="character-chat-room__stage-status">
          <span role="status">
            {t("characterChat.room.portraitPendingLabel")}
          </span>
          <button
            type="button"
            className="character-chat__secondary"
            onClick={onGenerate}
          >
            {t("characterChat.room.drawPendingPortrait")}
          </button>
        </div>
      )}
      {(working || processing) && (
        <div className="character-chat-room__stage-status" role="status">
          <span className="character-chat__progress">
            <span />
            {working
              ? preparingTags
                ? t("characterChat.room.changeTagsBusy")
                : drawing
                  ? t("characterChat.room.portraitBusy")
                  : t("characterChat.room.appearanceUpdating")
              : ""}
          </span>
          {working && (drawing || preparingTags) && (
            <small>{t("characterChat.room.portraitBusyHint")}</small>
          )}
        </div>
      )}
    </div>
  );
}
