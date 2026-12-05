/** コピーして使うコマンドや設定の行。複数行は改行で区切って渡す。 */
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import "./SpeechSynthesisSettings.css";
import "./SetupSection.css";

export default function CommandLine({ command }: { command: string }) {
  const { t } = useTranslation();
  const codeRef = useRef<HTMLElement>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const id = window.setTimeout(() => setCopied(false), 2000);
    return () => window.clearTimeout(id);
  }, [copied]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(command);
      setCopied(true);
    } catch {
      // http で開いているなどでクリップボードへ書けないときは、選択だけしておく
      // (そのままキーボードでコピーできる)
      const node = codeRef.current;
      if (node) window.getSelection()?.selectAllChildren(node);
    }
  };

  return (
    <div className="setup-command">
      <code ref={codeRef} className="setup-command__text">
        {command}
      </code>
      <button
        type="button"
        className="speech-settings__button"
        onClick={() => void handleCopy()}
      >
        {t(copied ? "settings.lmstudio.copied" : "settings.lmstudio.copy")}
      </button>
    </div>
  );
}
