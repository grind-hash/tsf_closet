import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../contexts/SettingsContext";
import {
  type NovelaiAccountCheck,
  useNovelaiAccountCheck,
} from "../hooks/useNovelaiAccountCheck";
import NovelAIWarningModal from "./NovelAIWarningModal";

/**
 * 通常プレイ以外で NovelAI を使う画面に置く確認。直接開いた・再読み込みしたときも、
 * 生成元が NovelAI と分かった時点(/health の取得後)でプランを1回だけ確かめる
 * (API キー利用の同意が済んでいなければ、ApiKeyConsentGate の同意を待つ)。
 * 通常プレイなどから移ってきてプランが分かっていれば何もしない。
 */
export function NovelaiAccountCheckOnOpen() {
  const { state: settingsState } = useSettings();
  const check = useNovelaiAccountCheck();
  const { startCheck } = check;
  const checkedRef = useRef(false);
  const needsCheck =
    settingsState.imageProvider === "novelai" &&
    settingsState.novelaiTier === null;

  useEffect(() => {
    if (!needsCheck || checkedRef.current) return;
    checkedRef.current = true;
    void startCheck();
  }, [needsCheck, startCheck]);

  return <NovelaiAccountModals check={check} />;
}

/** useNovelaiAccountCheck の確認中表示・非 Opus の警告 */
export default function NovelaiAccountModals({
  check,
}: {
  check: NovelaiAccountCheck;
}) {
  const { t } = useTranslation();
  const { state: settingsState } = useSettings();

  return (
    <>
      {check.checking && (
        <div className="backdrop">
          <div className="backdrop-content">
            <div className="spinner"></div>
            <p>{t("appLoading.checkingNovelai")}</p>
          </div>
        </div>
      )}

      {/* NovelAI非Opusプラン警告モーダル */}
      {check.showWarning && settingsState.novelaiTier !== null && (
        <NovelAIWarningModal
          tier={settingsState.novelaiTier}
          onContinue={check.continueWithoutOpus}
          onCancel={check.dismissWarning}
        />
      )}
    </>
  );
}
