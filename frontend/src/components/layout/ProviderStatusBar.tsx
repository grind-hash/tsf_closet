/**
 * 画面の上端の帯。いまの構成(文章・補助・絵をどのプロバイダーで作っているか)と、
 * そのプロバイダーの利用状況(NanoGPT の枠と料金、NovelAI の Anlas)を 1 本にまとめる。
 *
 * NovelAI か NanoGPT を使う構成のときだけ出す(ほかの構成の料金は各画面の表示のまま)。
 * Anlas の残りは、自前の Anlas 表示を持たない画面(通常プレイ)だけが showAnlas で出す。
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSettings } from "../../contexts/SettingsContext";
import { useNanogptUsageView } from "../../hooks/useNanogptUsageView";
import {
  groupProviderRoles,
  PROVIDER_NAME_KEYS,
  PROVIDER_ROLE_KEYS,
  type ProviderRoleGroup,
  resolveProviderSummary,
} from "../../utils/providerSummary";
import AnlasBar from "../AnlasBar";
import NanoGptResetCostConfirm from "../nanogpt/NanoGptResetCostConfirm";
import NanoGptUsageItems from "../nanogpt/NanoGptUsageItems";
import "./ProviderStatusBar.css";

interface ProviderStatusBarProps {
  /** Anlas の残りも出すか。自前の Anlas 表示を持つ画面では出さない */
  showAnlas?: boolean;
}

export default function ProviderStatusBar({
  showAnlas = false,
}: ProviderStatusBarProps) {
  const { t } = useTranslation();
  const { state, isNovelaiV5Active } = useSettings();
  const usage = useNanogptUsageView();
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);

  const summary = resolveProviderSummary(state);
  const groups: ProviderRoleGroup[] = summary
    ? groupProviderRoles(summary)
    : [];
  const anlasBalance =
    showAnlas && state.imageProvider === "novelai" ? state.anlasBalance : null;
  // 構成をまだ読めていないあいだと、構成に出てこない使い方(画像の説明だけ NanoGPT など)
  // でも、利用状況は役割の名前なしで出す
  if (usage.visible && !groups.some((group) => group.provider === "nanogpt")) {
    groups.push({ provider: "nanogpt", roles: [] });
  }
  if (anlasBalance && !groups.some((group) => group.provider === "novelai")) {
    groups.push({ provider: "novelai", roles: [] });
  }

  const relevant = groups.some(
    (group) => group.provider === "novelai" || group.provider === "nanogpt",
  );
  if (!relevant) return null;

  const roleSeparator = t("gameplay.providerStatus.roleSeparator");
  return (
    <>
      <div
        className="provider-status"
        role="group"
        aria-label={t("gameplay.providerStatus.label")}
        data-testid="provider-status"
      >
        {groups.map((group) => {
          const isNanogpt = group.provider === "nanogpt";
          const roles = group.roles
            .map((role) => t(PROVIDER_ROLE_KEYS[role]))
            .join(roleSeparator);
          return (
            <div
              key={group.provider}
              className="provider-status__group"
              data-testid={`provider-status-${group.provider}`}
              // 利用状況は生成のたびに変わるので、読み上げの対象にする
              {...(isNanogpt
                ? {
                    role: "status",
                    "aria-label": t("gameplay.nanogptUsageLabel"),
                  }
                : {})}
            >
              <span
                className="provider-status__heading"
                title={t("gameplay.providerStatus.hint")}
              >
                {roles && (
                  <span className="provider-status__role">{roles}</span>
                )}
                <span className="provider-status__name">
                  {t(PROVIDER_NAME_KEYS[group.provider])}
                </span>
              </span>
              {isNanogpt && (
                <NanoGptUsageItems
                  onRequestReset={() => setResetConfirmOpen(true)}
                />
              )}
              {group.provider === "novelai" && anlasBalance && (
                <AnlasBar
                  balance={anlasBalance}
                  showUsage={isNovelaiV5Active}
                />
              )}
            </div>
          );
        })}
        {/* 注意は次の行に出す(枠切れ・キーの不備) */}
        {usage.notices.map((notice) => (
          <span
            key={notice.text}
            className={`provider-status__notice provider-status__notice--${notice.kind}`}
            role="status"
          >
            {notice.text}
          </span>
        ))}
      </div>
      <NanoGptResetCostConfirm
        open={resetConfirmOpen}
        onClose={() => setResetConfirmOpen(false)}
      />
    </>
  );
}
