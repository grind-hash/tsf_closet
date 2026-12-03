import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { AdventureInputKind } from "../../apis/adventure";
import {
  useAdventure,
  useAdventureStreamingNarrative,
} from "../../contexts/AdventureContext";
import {
  type AdventureStageFrame,
  partnerPortraitReasonKey,
} from "../../utils/adventureFrames";
import type { AdventureSceneView } from "../../utils/adventureSceneView";
import AdventureFreeInput from "./AdventureFreeInput";
import AdventureScriptText from "./AdventureScriptText";

export interface AdventureVoiceReplay {
  canSpeak: boolean;
  /** 再読み上げの対象テキスト。空ならボタンを無効化 */
  text: string;
  /** いま再生中(押すと停止) */
  active: boolean;
  onToggle: () => void;
}

interface AdventureMessageBoxProps {
  scene: AdventureSceneView;
  hidden: boolean;
  onHide: () => void;
  onOpenLog: () => void;
  /** romance のみ表示する 🔊 */
  voiceReplay: AdventureVoiceReplay;
  /** 攻略対象の立ち絵を据え置いた手番の案内(無ければ null) */
  partnerPortraitNote: AdventureStageFrame | null;
  isStageLoading: boolean;
  /** 3D モデル表示中はステージを覆わず、本文にカーソルだけ出す */
  quietStage: boolean;
  /** 判定・画像工程の進捗を行動パネルに出す(quietStage のみ) */
  controlsProgressVisible: boolean;
  phaseLabel: string;
  viewingPast: boolean;
  /** 進行中に加え、終了後でもエピローグ移行済みなら操作パネルを出す */
  canAct: boolean;
  input: string;
  onInputChange: (value: string) => void;
  /** 手番を消費する送信(選択肢・自由入力・romance の行動) */
  onSubmit: (value: string, kind: AdventureInputKind) => void;
  /** 攻略対象とのトーク(手番を消費しない会話)。キャラチャットへ移動する */
  onOpenChat: () => void;
  onOpenGiftShop: () => void;
  onOpenAttributes: () => void;
}

/** 画面下部のメッセージ窓。メタ行・本文・行動パネル(またはエンディング) */
export default function AdventureMessageBox({
  scene,
  hidden,
  onHide,
  onOpenLog,
  voiceReplay,
  partnerPortraitNote,
  isStageLoading,
  quietStage,
  controlsProgressVisible,
  phaseLabel,
  viewingPast,
  canAct,
  input,
  onInputChange,
  onSubmit,
  onOpenChat,
  onOpenGiftShop,
  onOpenAttributes,
}: AdventureMessageBoxProps) {
  const { t } = useTranslation();
  const {
    activeRun,
    streaming,
    phase,
    narrativeSettled,
    regenerateChoices,
    startEpilogue,
    startOpening,
    drawNextImage,
  } = useAdventure();
  const streamingNarrative = useAdventureStreamingNarrative();
  const messageTextRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!streamingNarrative) return;
    const node = messageTextRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [streamingNarrative]);
  if (!activeRun) return null;
  const {
    sim,
    activeAction,
    activeNarrative,
    isStreamingNarrative,
    availableChoices,
    partnerName,
    playerDisplayName,
    inventoryNote,
    boundaryNote,
    realityCostNote,
  } = scene;
  // NovelAI: この手番の絵は 1 回押すごとに 1 枚ずつ描く(過去の場面を見ている間は出さない)
  const pendingImageSteps = viewingPast
    ? []
    : (activeRun.pending_image_steps ?? []);
  const nextImageStep = pendingImageSteps[0];
  // タグがまだ無い絵は、最初の「絵を描く」が場面を読み取ってから描く(枚数はそこで決まる)
  const pendingImagesUnread = Boolean(activeRun.pending_images_unread);
  // romance: 攻略対象の設定だけ済み、開幕は「物語を始める」で作る
  const openingPending = Boolean(activeRun.opening_pending);

  return (
    <section
      className={`adventure-messagebox${
        sim ? " adventure-messagebox--romance" : ""
      }${hidden ? " is-hidden" : ""}`}
      aria-live="polite"
      inert={hidden}
    >
      <div className="adventure-messagebox__meta">
        {sim && (
          <button
            type="button"
            className="adventure-messagebox__voice-button"
            disabled={!voiceReplay.canSpeak || !voiceReplay.text}
            aria-pressed={voiceReplay.active}
            aria-label={t("adventure.voice.replay")}
            title={t(
              voiceReplay.canSpeak
                ? "adventure.voice.replayHint"
                : "adventure.voice.disabledHint",
            )}
            onClick={voiceReplay.onToggle}
          >
            🔊
          </button>
        )}
        {partnerPortraitNote && (
          // section 自体が aria-live なので role="status" は付けない
          <span className="adventure-messagebox__portrait-note">
            <span aria-hidden>🖼</span>
            {t("adventure.partnerPortrait.note", {
              reason: t(
                `adventure.partnerPortrait.reason.${partnerPortraitReasonKey(
                  partnerPortraitNote.partnerStatus,
                )}`,
              ),
            })}
          </span>
        )}
        {inventoryNote && (
          <span className="adventure-messagebox__inventory-note">
            <span aria-hidden>🎒</span>
            {inventoryNote}
          </span>
        )}
        {boundaryNote && (
          <span className="adventure-messagebox__boundary-note">
            <span aria-hidden>⚠</span>
            {boundaryNote}
          </span>
        )}
        {realityCostNote && (
          <span className="adventure-messagebox__cost-note">
            <span aria-hidden>⚖</span>
            {realityCostNote}
          </span>
        )}
        {nextImageStep && (
          <button
            type="button"
            className="adventure-messagebox__draw-button"
            onClick={drawNextImage}
            disabled={streaming}
            title={t(
              pendingImagesUnread
                ? "adventure.drawPending.hintUnread"
                : "adventure.drawPending.hint",
            )}
            data-testid="adventure-draw-pending"
          >
            {pendingImagesUnread
              ? t("adventure.drawPending.buttonUnread")
              : t("adventure.drawPending.button", {
                  step: t(`adventure.drawPending.steps.${nextImageStep}`),
                  count: pendingImageSteps.length,
                })}
          </button>
        )}
        <button
          type="button"
          className="adventure-messagebox__log-button"
          onClick={onOpenLog}
          title={t("adventure.log.openHint")}
        >
          {t("adventure.log.open")}
        </button>
        <button
          type="button"
          className="adventure-messagebox__hide-button"
          onClick={onHide}
          title={t("common.messageWindow.hide")}
          aria-label={t("common.messageWindow.hide")}
          tabIndex={hidden ? -1 : undefined}
        >
          ✕
        </button>
      </div>

      {activeAction && (
        <p className="adventure-messagebox__action">
          <span>{t("adventure.yourAction")}</span>
          {activeAction}
        </p>
      )}

      <div className="adventure-messagebox__text" ref={messageTextRef}>
        {openingPending && sim ? (
          // 開幕がまだ無い間は、本文の代わりに攻略対象の紹介を出す
          <div
            className="adventure-opening-intro"
            data-testid="adventure-opening-intro"
          >
            <p className="adventure-opening-intro__lead">
              {t("adventure.openingPending.lead", { name: sim.partner_name })}
            </p>
            <dl className="adventure-opening-intro__facts">
              <div>
                <dt>{t("adventure.romance.partnerLabel")}</dt>
                <dd>{sim.partner_name}</dd>
              </div>
              <div>
                <dt>{t("adventure.protagonistAppearance")}</dt>
                <dd>
                  {sim.partner_appearance || t("adventure.protagonistUnknown")}
                </dd>
              </div>
              <div>
                <dt>{t("adventure.speechStyleChip")}</dt>
                <dd>
                  {sim.partner_speech_style ||
                    t("adventure.romance.partnerSpeechStyleAuto")}
                </dd>
              </div>
              <div>
                <dt>{t("adventure.openingPending.job")}</dt>
                <dd>
                  {t("adventure.openingPending.jobValue", {
                    job: sim.job.name,
                    wage: sim.job.wage.toLocaleString(),
                  })}
                </dd>
              </div>
              {sim.total_days > 0 && (
                <div>
                  <dt>{t("adventure.openingPending.period")}</dt>
                  <dd>
                    {t("adventure.openingPending.periodValue", {
                      days: sim.total_days,
                    })}
                  </dd>
                </div>
              )}
            </dl>
          </div>
        ) : sim ? (
          // romance は台本形式(名前「セリフ」)の行を話者付きで描く。
          // 名前付き行が無い本文はそのまま1段落になる
          <div className="adventure-messagebox__narrative">
            <AdventureScriptText
              text={activeNarrative}
              speakers={[partnerName, playerDisplayName]}
            />
            {isStreamingNarrative && !narrativeSettled && (
              <span className="adventure-transcript__caret" />
            )}
          </div>
        ) : (
          <p className="adventure-messagebox__narrative">
            {activeNarrative}
            {isStreamingNarrative && !narrativeSettled && (
              <span className="adventure-transcript__caret" />
            )}
          </p>
        )}
        {streaming && !isStageLoading && !quietStage && (
          <div className="adventure-progress">
            <span />
            {phaseLabel}
          </div>
        )}
      </div>

      {openingPending ? (
        <div className="adventure-controls adventure-controls--opening">
          <div className="adventure-controls__header">
            <span className="adventure-controls__title">
              {t("adventure.openingPending.title")}
            </span>
          </div>
          <p className="adventure-controls__opening-hint">
            {t("adventure.openingPending.hint")}
          </p>
          {/* 3D モデル表示中はステージを覆わず、進捗をここに出す */}
          {controlsProgressVisible && (
            <div
              className="adventure-progress adventure-controls__progress"
              role="status"
            >
              <span />
              {phaseLabel}
            </div>
          )}
          <button
            type="button"
            className="adventure-controls__opening-start"
            onClick={() => void startOpening()}
            disabled={streaming}
            data-testid="adventure-start-opening"
          >
            {t("adventure.openingPending.start")}
          </button>
        </div>
      ) : canAct ? (
        <div className="adventure-controls">
          {viewingPast ? (
            // 過去の場面では行動UIを出さない。最新へ戻る導線はステージの過去バナーにある
            <p className="adventure-controls__past-hint">
              {t("adventure.viewingPastControlsHint")}
            </p>
          ) : (
            <>
              <div className="adventure-controls__header">
                <span className="adventure-controls__title">
                  {t("adventure.actionPanel.title")}
                </span>
                <button
                  type="button"
                  className="adventure-choices__regenerate"
                  onClick={() => void regenerateChoices()}
                  disabled={streaming}
                  title={t("adventure.regenerateChoices")}
                >
                  {streaming &&
                  phase === "clue_check" &&
                  !controlsProgressVisible
                    ? t("adventure.regeneratingChoices")
                    : t("adventure.regenerateChoices")}
                </button>
              </div>

              {/* 3D モデル表示中はステージを覆わず、判定の進捗をここに出す */}
              {controlsProgressVisible && (
                <div
                  className="adventure-progress adventure-controls__progress"
                  role="status"
                >
                  <span />
                  {phaseLabel}
                </div>
              )}

              {/* 生成中は前ターンの選択肢が残留するため、無効化ではなく非表示にする */}
              {!streaming && (
                <div className="adventure-choices">
                  {availableChoices.map((choice, index) => (
                    <button
                      type="button"
                      key={choice.id}
                      title={choice.label}
                      onClick={() => onSubmit(choice.label, "choice")}
                    >
                      <span className="adventure-choices__key">
                        {index + 1}
                      </span>
                      {choice.label}
                    </button>
                  ))}
                </div>
              )}
              {!streaming && availableChoices.length === 0 && (
                <p className="adventure-choices__empty">
                  {t("adventure.emptyChoices")}
                </p>
              )}

              {/* romance 専用の行動ボタン行。どの行動も1スロット消費する。
              選択肢と同様、生成中は非表示にする */}
              {!streaming && sim && (
                <div className="adventure-romance-actions">
                  <button
                    type="button"
                    title={t("adventure.actionPanel.openChatHint", {
                      name: sim.partner_name,
                    })}
                    onClick={onOpenChat}
                  >
                    {t("adventure.actionPanel.openChat")}
                  </button>
                  <button
                    type="button"
                    title={t("adventure.romance.workHint", {
                      job: sim.job.name,
                      wage: sim.job.wage.toLocaleString(),
                    })}
                    onClick={() =>
                      onSubmit(
                        t("adventure.romance.workAction", {
                          job: sim.job.name,
                        }),
                        "work",
                      )
                    }
                  >
                    {t("adventure.romance.workButton")}
                  </button>
                  <button
                    type="button"
                    title={t("adventure.romance.giftHint")}
                    onClick={onOpenGiftShop}
                  >
                    {t("adventure.romance.giftButton")}
                  </button>
                  <button
                    type="button"
                    title={t("adventure.romance.attributeHint")}
                    onClick={onOpenAttributes}
                  >
                    {t("adventure.romance.attributeButton")}
                  </button>
                  {sim.confession_available && (
                    <button
                      type="button"
                      className="is-confess"
                      title={t("adventure.romance.confessHint")}
                      onClick={() =>
                        onSubmit(
                          t("adventure.romance.confessAction", {
                            name: sim.partner_name,
                          }),
                          "confess",
                        )
                      }
                    >
                      {t("adventure.romance.confessButton")}
                    </button>
                  )}
                </div>
              )}

              <AdventureFreeInput
                value={input}
                onChange={onInputChange}
                onSubmit={() => onSubmit(input, "free_text")}
                busy={streaming}
              />
            </>
          )}
        </div>
      ) : (
        <div className={`adventure-ending is-${activeRun.status}`}>
          <span>{t(`adventure.status.${activeRun.status}`)}</span>
          <h2>{activeRun.ending_title}</h2>
          <p>{activeRun.ending_summary}</p>
          {/* リザルトを閉じた後・再入場時の継続導線 */}
          <button
            type="button"
            className="adventure-ending__continue"
            disabled={streaming}
            onClick={() => void startEpilogue()}
          >
            {t("adventure.result.continueEpilogue")}
          </button>
        </div>
      )}
    </section>
  );
}
