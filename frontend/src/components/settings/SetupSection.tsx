/**
 * 設定画面「補助の文章生成」の、送り先ごとの「準備」の欄。
 *
 * 選んでいる送り先の欄だけを開き、ほかは状態つきの 1 行に畳む。畳んだ欄も手で開けるので、
 * 送り先に選ぶ前に準備しておける。
 */
import { type ReactNode, useEffect, useState } from "react";
import "./SpeechSynthesisSettings.css";
import "./SetupSection.css";

export type SetupSectionVariant = "busy" | "error" | "ready" | "idle";

interface SetupSectionProps {
  title: string;
  /** 畳んだ行の末尾に出す、いまの状態 */
  status: string;
  variant?: SetupSectionVariant;
  /** 送り先に選ばれているか。選ぶと開き、外すと畳む */
  selected: boolean;
  className?: string;
  children: ReactNode;
}

export default function SetupSection({
  title,
  status,
  variant = "idle",
  selected,
  className,
  children,
}: SetupSectionProps) {
  const [open, setOpen] = useState(selected);

  useEffect(() => {
    setOpen(selected);
  }, [selected]);

  return (
    <details
      className={`setup-section speech-settings__guide${className ? ` ${className}` : ""}`}
      open={open}
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="setup-section__summary">
        <span className="setup-section__title">{title}</span>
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
      </summary>
      <div className="setup-section__body">{children}</div>
    </details>
  );
}
