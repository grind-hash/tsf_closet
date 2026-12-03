import { useTranslation } from "react-i18next";
import { useGame } from "../contexts/GameContext";
import { useNotification } from "../contexts/NotificationContext";
import { useSettings } from "../contexts/SettingsContext";
import type { UseSSEOptions } from "./useSSE";

type TurnEventHandlers = Required<
  Pick<
    UseSSEOptions,
    "onAchievement" | "onCost" | "onAnlas" | "onRequestEvaluation"
  >
>;

/**
 * 手番のストリームで、絵と本文のどちらの操作にも届くイベントの受け方。
 * 実績・料金・Anlas 残高・依頼の評価を各 Context へ反映する。
 */
export function useTurnEventHandlers(): TurnEventHandlers {
  const { t } = useTranslation();
  const game = useGame();
  const settings = useSettings();
  const { showNotification, showAchievementNotification } = useNotification();

  return {
    onAchievement: (data) => {
      showAchievementNotification({
        id: data.achievement_id,
        name: data.name,
        description: data.description,
        icon: data.icon,
        category: data.category,
        condition_type: "",
        condition_target: "",
        condition_value: 0,
        is_hidden: false,
      });
    },
    onCost: (cost) => {
      settings.addTotalCost(cost);
    },
    onAnlas: (balance) => {
      settings.setAnlasBalance(balance);
    },
    onRequestEvaluation: ({ request, newly_fulfilled }) => {
      game.applyRequestView(request);
      if (newly_fulfilled) {
        showNotification(
          "success",
          t("chat.request.fulfilledTitle"),
          t("chat.request.fulfilledMessage", { wish: request.wish }),
          8000,
        );
      }
    },
  };
}
