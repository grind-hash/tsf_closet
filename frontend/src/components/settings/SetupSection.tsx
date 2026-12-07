/**
 * 設定画面「補助の文章生成」の、送り先の一覧の 1 行。
 *
 * 行の左で送り先を選び、右端で「準備」の欄を開閉する。選んでいる送り先の欄は開き、
 * ほかは状態つきの 1 行に畳む。畳んだ欄も右端から開けるので、送り先に選ぶ前に準備しておける。
 * 準備の要らない送り先(NovelAI のまま)は、選ぶ行だけを出す。
 */
import { type ReactNode, useId, useState } from "react";
import "./SpeechSynthesisSettings.css";
import "./SetupSection.css";

export type SetupSectionVariant = "busy" | "error" | "ready" | "idle";

/** 一覧の行としての送り先 */
export interface SetupChoice {
  /** radio の name。同じ一覧の行でそろえる */
  name: string;
  value: string;
  label: string;
  /** 行に出す短い説明 */
  description: string;
  selected: boolean;
  onSelect: () => void;
}

interface SetupSectionProps {
  choice: SetupChoice;
  /** 準備の欄の見出し。省くと準備の欄を出さない */
  setupTitle?: string;
  /** 畳んだ行の末尾に出す、準備の状態 */
  status?: string;
  variant?: SetupSectionVariant;
  className?: string;
  /** 準備の欄の中身 */
  children?: ReactNode;
}

export default function SetupSection({
  choice,
  setupTitle,
  status = "",
  variant = "idle",
  className,
  children,
}: SetupSectionProps) {
  const { selected } = choice;
  const [open, setOpen] = useState(selected);
  // 選ぶ・外すに合わせて欄を開閉する。effect で合わせると、表示した直後の開閉の操作を
  // あとから打ち消すことがあるので、描画の中で合わせる
  const [syncedSelected, setSyncedSelected] = useState(selected);
  if (syncedSelected !== selected) {
    setSyncedSelected(selected);
    setOpen(selected);
  }
  const id = useId();
  const titleId = `${id}-title`;
  const descId = `${id}-desc`;
  const bodyId = `${id}-body`;
  const bodyTitleId = `${id}-body-title`;

  return (
    <div
      className={`setup-section speech-settings__guide${
        selected ? " is-selected" : ""
      }${className ? ` ${className}` : ""}`}
    >
      <div className="setup-section__row">
        <label className="setup-section__choice">
          {/* 読み上げの名前は送り先の名前だけにし、説明は補足として付ける */}
          <input
            type="radio"
            className="setup-section__radio"
            name={choice.name}
            value={choice.value}
            checked={selected}
            onChange={choice.onSelect}
            aria-labelledby={titleId}
            aria-describedby={descId}
          />
          <span className="setup-section__head">
            <span className="setup-section__title" id={titleId}>
              {choice.label}
            </span>
            <span className="setup-section__desc" id={descId}>
              {choice.description}
            </span>
          </span>
        </label>
        {setupTitle && (
          <button
            type="button"
            className="setup-section__toggle"
            aria-expanded={open}
            aria-controls={bodyId}
            aria-label={
              open || !status ? setupTitle : `${setupTitle}: ${status}`
            }
            onClick={() => setOpen((current) => !current)}
          >
            {/* 開いているあいだは中の帯が状態を伝えるので、ここには出さない(CSS で隠す) */}
            <span
              className={`setup-section__status setup-section__status--${variant}`}
            >
              {variant === "busy" ? (
                <span
                  className="speech-settings__spinner speech-settings__spinner--sm"
                  aria-hidden="true"
                />
              ) : (
                <span className="setup-section__dot" aria-hidden="true" />
              )}
              {status}
            </span>
            <span className="setup-section__chevron" aria-hidden="true" />
          </button>
        )}
      </div>
      {setupTitle && (
        <div
          className="setup-section__body"
          id={bodyId}
          role="group"
          aria-labelledby={bodyTitleId}
          hidden={!open}
        >
          <p className="setup-section__body-title" id={bodyTitleId}>
            {setupTitle}
          </p>
          {children}
        </div>
      )}
    </div>
  );
}
