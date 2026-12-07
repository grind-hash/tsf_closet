/**
 * ChatInput - チャット入力コンポーネント
 * 007-chat-interactive-ux
 *
 * 構成:
 * - InstructionTypeSelect: 指示タイプ選択
 * - TextInput: テキスト入力
 * - FileAttachButton: ファイル添付
 * - SendButton: 送信
 */

import {
  type FormEvent,
  type KeyboardEvent,
  useEffect,
  useRef,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import { suggestInstruction } from "../../apis/game";
import { INSTRUCTION_MAX_LENGTH } from "../../constants/playLimits";
import { useChat } from "../../contexts/ChatContext";
import { useGame } from "../../contexts/GameContext";
import { useNotification } from "../../contexts/NotificationContext";
import { useSettings } from "../../contexts/SettingsContext";
import { useInsertAtCaret } from "../../hooks/useInsertAtCaret";
import { usePersistedState } from "../../hooks/usePersistedState";
import type { InstructionType } from "../../types";
import { FavoritePromptInsertButton } from "../favoritePrompts/FavoritePromptButtons";
import "./ChatInput.css";

interface ChatInputProps {
  onSendMessage?: (
    message: string,
    instructionType: string,
    useMemory: boolean,
  ) => void;
  disabled?: boolean;
  imageProvider?: string;
}

// 「過去から生成」機能でメモリテキストを反映するかどうかのチェック状態を保存するlocalStorageキー
export const SUGGEST_USE_MEMORY_STORAGE_KEY = "chat_suggest_use_memory";
// 送信時の画像生成でメモリテキストを反映するかどうかのチェック状態を保存するlocalStorageキー
const SEND_USE_MEMORY_FOR_IMAGE_STORAGE_KEY = "chat_send_use_memory_for_image";

export default function ChatInput({
  onSendMessage,
  disabled = false,
  imageProvider,
}: ChatInputProps) {
  const { t, i18n } = useTranslation();
  const {
    state,
    setInputText,
    setInstructionType,
    setImageOnlyTextToImage,
    attachImage,
    clearInput,
  } = useChat();
  const { state: gameState } = useGame();
  const { state: settingsState } = useSettings();
  const { showNotification } = useNotification();

  // 過去メッセージからの指示テキスト生成
  const [isSuggesting, setIsSuggesting] = useState(false);
  const [useMemoryForSuggestion, setUseMemoryForSuggestion] =
    usePersistedState<boolean>(SUGGEST_USE_MEMORY_STORAGE_KEY, false);
  const [useMemoryForImageOnSend, setUseMemoryForImageOnSend] =
    usePersistedState<boolean>(SEND_USE_MEMORY_FOR_IMAGE_STORAGE_KEY, false);

  const handleUseMemoryChange = (checked: boolean) => {
    setUseMemoryForSuggestion(checked);
  };

  const handleUseMemoryForImageOnSendChange = (checked: boolean) => {
    setUseMemoryForImageOnSend(checked);
  };

  const handleSuggestInstruction = async () => {
    if (!gameState.sessionId || isSuggesting || disabled) return;
    setIsSuggesting(true);
    try {
      const language = i18n.language?.startsWith("en") ? "en" : "ja";
      const keyword = state.inputText.trim();
      const suggestion = await suggestInstruction(
        gameState.sessionId,
        "all",
        language,
        keyword,
        useMemoryForSuggestion,
        settingsState.playMemoryEnabled,
      );
      setInputText(suggestion);
    } catch {
      showNotification(
        "error",
        t("chat.input.suggestError"),
        t("chat.input.suggestErrorDetail"),
      );
    } finally {
      setIsSuggesting(false);
    }
  };

  // Detect narrow viewport for short labels
  const [isNarrow, setIsNarrow] = useState(
    typeof window !== "undefined" && window.innerWidth <= 900,
  );
  useEffect(() => {
    const handleResize = () => setIsNarrow(window.innerWidth <= 900);
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  // pointer:fine = mouse/trackpad; pointer:coarse = touch screen
  // タッチデバイスでは Enter キーを送信ではなく改行として扱う
  const hasPointerFine =
    typeof window !== "undefined" &&
    window.matchMedia("(pointer: fine)").matches;

  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const insertFavoritePrompt = useInsertAtCaret(
    textareaRef,
    state.inputText,
    setInputText,
    " ",
  );

  // disabled状態になったらフォーカスを外す（カーソル点滅を停止）
  useEffect(() => {
    if (disabled && textareaRef.current) {
      textareaRef.current.blur();
    }
  }, [disabled]);

  // 生成ボタン等でプログラム的にtextareaの値が変わった場合も高さを自動調整する
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    // inputText 変更をトリガーに高さを再計算する
    void state.inputText;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
  }, [state.inputText]);

  // 画像のみモード専用: 前画像を使わない text-to-image トグルの状態
  const isImageOnly = state.instructionType === "image_only";
  const textToImageUnavailable = imageProvider === "selfhost";
  const textToImageDisabled =
    disabled || !isImageOnly || textToImageUnavailable;
  const textToImageTitle = textToImageUnavailable
    ? t("chat.input.imageOnlyTextToImageSelfhostHint")
    : !isImageOnly
      ? t("chat.input.imageOnlyTextToImageDisabledHint")
      : t("chat.input.imageOnlyTextToImageHint");

  // 依頼モード: 施術の手数を使い切ったら着せ替え・現実改変は送れない(行動・会話は可)
  const requestTurnsExhausted =
    gameState.request?.turns_remaining === 0 &&
    (state.instructionType === "dress_up" ||
      state.instructionType === "reality_alter");

  // 送信ハンドラ
  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!state.inputText.trim() || disabled || requestTurnsExhausted) return;

    const shouldUseMemoryForSend =
      useMemoryForSuggestion && useMemoryForImageOnSend;

    onSendMessage?.(
      state.inputText.trim(),
      state.instructionType,
      shouldUseMemoryForSend,
    );
    clearInput();

    // テキストエリアにフォーカスを戻す
    textareaRef.current?.focus();
  };

  // Enter送信（Shift+Enterで改行）
  // タッチデバイス（pointer:coarse）では Enter を素通りさせて改行とする
  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (
      e.key === "Enter" &&
      !e.shiftKey &&
      !e.nativeEvent.isComposing &&
      hasPointerFine
    ) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  // ファイル選択ハンドラ
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      attachImage(file);
    }
    // 同じファイルを再選択できるようにリセット
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  // 添付画像削除
  const handleRemoveAttachment = () => {
    attachImage(null);
  };

  // テキストエリアの値変更（高さ調整はuseEffectで一元化）
  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputText(e.target.value);
  };

  const getInstructionTypeLabel = (type: InstructionType) => {
    switch (type) {
      case "dress_up":
        return isNarrow
          ? t("chat.instructionType.dressUpShort")
          : t("chat.instructionType.dressUp");
      case "reality_alter":
        return isNarrow
          ? t("chat.instructionType.realityAlterShort")
          : t("chat.instructionType.realityAlter");
      case "conversation":
        return isNarrow
          ? t("chat.instructionType.conversationShort")
          : t("chat.instructionType.conversation");
      case "action":
        return isNarrow
          ? t("chat.instructionType.actionShort")
          : t("chat.instructionType.action");
      case "image_only":
        return isNarrow
          ? t("chat.instructionType.imageOnlyShort")
          : t("chat.instructionType.imageOnly");
      default:
        return type;
    }
  };

  return (
    <form className="chat-input" onSubmit={handleSubmit}>
      {/* 添付画像プレビュー */}
      {state.attachedImagePreview && (
        <div className="chat-input__attachment-preview">
          <img
            src={state.attachedImagePreview}
            alt={t("chat.input.attachmentPreviewAlt")}
            className="chat-input__attachment-image"
          />
          <button
            type="button"
            className="chat-input__attachment-remove"
            onClick={handleRemoveAttachment}
            aria-label={t("chat.input.removeAttachment")}
          >
            ✕
          </button>
        </div>
      )}

      {requestTurnsExhausted && (
        <p className="chat-input__notice" role="status">
          {t("chat.request.turnsExhausted")}
        </p>
      )}

      {/* オプションツールバー: メモリ反映チェック / 過去から生成ボタン */}
      <div className="chat-input__toolbar">
        <label
          className="chat-input__memory-toggle"
          title={t("chat.input.suggestMemoryLabel")}
        >
          <input
            type="checkbox"
            checked={useMemoryForSuggestion}
            disabled={disabled}
            onChange={(e) => handleUseMemoryChange(e.target.checked)}
          />
          <span>{t("chat.input.suggestMemoryLabel")}</span>
        </label>
        <label
          className="chat-input__memory-toggle"
          title={
            useMemoryForSuggestion
              ? t("chat.input.sendMemoryLabel")
              : t("chat.input.sendMemoryDisabledHint")
          }
        >
          <input
            type="checkbox"
            checked={useMemoryForImageOnSend}
            disabled={disabled || !useMemoryForSuggestion}
            onChange={(e) =>
              handleUseMemoryForImageOnSendChange(e.target.checked)
            }
          />
          <span
            className={
              !useMemoryForSuggestion
                ? "chat-input__memory-toggle-text--disabled"
                : undefined
            }
          >
            {t("chat.input.sendMemoryLabel")}
          </span>
        </label>
        <label className="chat-input__switch" title={textToImageTitle}>
          <input
            type="checkbox"
            className="chat-input__switch-input"
            checked={state.imageOnlyTextToImage}
            disabled={textToImageDisabled}
            onChange={(e) => setImageOnlyTextToImage(e.target.checked)}
            aria-label={t("chat.input.imageOnlyTextToImageLabel")}
          />
          <span className="chat-input__switch-track" aria-hidden="true" />
          <span
            className={
              textToImageDisabled
                ? "chat-input__switch-text chat-input__switch-text--disabled"
                : "chat-input__switch-text"
            }
          >
            {t("chat.input.imageOnlyTextToImageLabel")}
          </span>
        </label>
        <button
          type="button"
          className="chat-input__suggest-btn"
          onClick={handleSuggestInstruction}
          disabled={disabled || isSuggesting || !gameState.sessionId}
          aria-label={t("chat.input.suggestInstruction")}
          title={t("chat.input.suggestInstruction")}
        >
          {isSuggesting ? (
            <span className="chat-input__suggest-spinner" />
          ) : (
            <span aria-hidden="true">✨</span>
          )}
          <span className="chat-input__suggest-btn-label">
            {t("chat.input.suggestInstruction")}
          </span>
        </button>
        <FavoritePromptInsertButton
          onInsert={insertFavoritePrompt}
          disabled={disabled}
        />
      </div>

      <div className="chat-input__row">
        {/* 指示タイプ選択 */}
        <select
          className="chat-input__type-select"
          value={state.instructionType}
          onChange={(e) =>
            setInstructionType(e.target.value as InstructionType)
          }
          disabled={disabled}
          aria-label={t("chat.input.instructionTypeAria")}
        >
          {(
            [
              "dress_up",
              "reality_alter",
              "conversation",
              "action",
              "image_only",
            ] as InstructionType[]
          ).map((type) => (
            <option key={type} value={type}>
              {getInstructionTypeLabel(type)}
            </option>
          ))}
        </select>

        {/* テキスト入力 */}
        <textarea
          ref={textareaRef}
          maxLength={INSTRUCTION_MAX_LENGTH}
          className="chat-input__textarea"
          value={state.inputText}
          onChange={handleTextChange}
          onKeyDown={handleKeyDown}
          placeholder={
            hasPointerFine
              ? t("chat.input.messagePlaceholder")
              : t("chat.input.messagePlaceholderTouch", "指示を入力...")
          }
          disabled={disabled || isSuggesting}
          rows={1}
          aria-label={t("chat.input.messageInputAria")}
        />

        {/* 画像の添付。いまの絵を元に描き変えられない構成(NovelAI・NanoGPT の
            描き変え非対応の画像モデル)では、添えた画像を使えないので出さない */}
        {imageProvider !== "novelai" && settingsState.imageEditSupported && (
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              className="chat-input__file-input"
              disabled={disabled}
            />
            <button
              type="button"
              className="chat-input__attach-btn"
              onClick={() => fileInputRef.current?.click()}
              disabled={disabled}
              aria-label={t("chat.input.attachImage")}
            >
              📎
            </button>
          </>
        )}

        {/* 送信ボタン */}
        <button
          type="submit"
          className="chat-input__send-btn"
          disabled={
            disabled || !state.inputText.trim() || requestTurnsExhausted
          }
          aria-label={t("chat.input.send")}
        >
          {t("chat.input.send")}
        </button>
      </div>
    </form>
  );
}
