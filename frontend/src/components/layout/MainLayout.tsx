/**
 * MainLayout - 3カラムレイアウト
 * 007-chat-interactive-ux
 *
 * レイアウト構成:
 * ┌─────────────────────────────────────────────────────────────┐
 * │ ┌────────┐ ┌─────────────────────────────┐ ┌─────────────┐ │
 * │ │        │ │                             │ │             │ │
 * │ │ メニュー │ │       メインコンテンツ        │ │  右パネル   │ │
 * │ │        │ │                             │ │  (開閉式)   │ │
 * │ └────────┘ └─────────────────────────────┘ └─────────────┘ │
 * └─────────────────────────────────────────────────────────────┘
 */

import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ProviderStatusBar from "./ProviderStatusBar";
import SideMenu from "./SideMenu";
import "./MainLayout.css";

interface MainLayoutProps {
  children: ReactNode;
  rightPanel?: ReactNode;
  showRightPanel?: boolean;
  onToggleRightPanel?: () => void;
  /** 画面ごとの見た目。salon はサイドメニューもサロンの配色にする */
  variant?: "default" | "salon";
  /** 上端の帯に Anlas の残りも出すか。自前の Anlas 表示を持つ画面では出さない */
  showAnlas?: boolean;
}

export default function MainLayout({
  children,
  rightPanel,
  showRightPanel = false,
  onToggleRightPanel,
  variant = "default",
  showAnlas = false,
}: MainLayoutProps) {
  const { t } = useTranslation();

  // 右パネルが表示されている場合、グリッドを3カラムに変更
  const layoutClassName = `main-layout${showRightPanel && rightPanel ? " has-right-panel" : ""}${variant === "salon" ? " main-layout--salon" : ""}`;

  return (
    <div className={layoutClassName}>
      {/* 左サイドメニュー */}
      <aside className="main-layout__side-menu">
        <SideMenu />
      </aside>

      {/* メインコンテンツエリア */}
      <main className="main-layout__content">
        {/* NovelAI か NanoGPT を使う構成では、どの画面でも構成と利用状況を上端に出す */}
        <ProviderStatusBar showAnlas={showAnlas} />
        {children}
      </main>

      {/* 右パネル（オプション、開閉式） */}
      {rightPanel && (
        <>
          <button
            type="button"
            className={`main-layout__toggle-right ${showRightPanel ? "is-open" : ""}`}
            onClick={onToggleRightPanel}
            aria-label={
              showRightPanel ? t("layout.closePanel") : t("layout.openPanel")
            }
            aria-expanded={showRightPanel}
          >
            {showRightPanel ? "›" : "‹"}
          </button>
          <aside
            className={`main-layout__right-panel ${showRightPanel ? "is-open" : ""}`}
          >
            {rightPanel}
          </aside>
        </>
      )}
    </div>
  );
}
