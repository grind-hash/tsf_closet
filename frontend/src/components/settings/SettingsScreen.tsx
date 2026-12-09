import {
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useNanogptSettings } from "../../hooks/useNanogptSettings";
import { usePersistedState } from "../../hooks/usePersistedState";
/**
 * SettingsScreen - 設定画面
 * 007-chat-interactive-ux
 */

import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import { useSettings } from "../../contexts/SettingsContext";
import type { TranslationKey } from "../../i18n";
import type { HistoryLookbackTarget } from "../../utils/historyLookback";
import MainLayout from "../layout/MainLayout";
import { NovelaiUsageBar } from "../NovelaiUsageBar";
import ConfirmDialog from "../ui/ConfirmDialog";
import AuxTextProviderSetting from "./AuxTextProviderSetting";
import AvatarModelSettings, {
  type AvatarModelSummary,
} from "./AvatarModelSettings";
import CharacterChatRealWorldSettings from "./CharacterChatRealWorldSettings";
import {
  HakoniwaDefaultsSetting,
  HakoniwaOpeningSetting,
  HakoniwaWebSearchSetting,
} from "./HakoniwaSettings";
import Live2dSettings, { type Live2dCoreStatus } from "./Live2dSettings";
import MemorySettings from "./MemorySettings";
import {
  NanoGptImageModelItem,
  NanoGptStatusItem,
  NanoGptTextModelItem,
} from "./NanoGptSettings";
import { novelaiSectionNoteKey } from "./providerSummary";
import SelfProfileEditor from "./SelfProfileEditor";
import SettingsChoice from "./SettingsChoice";
import SettingsNav from "./SettingsNav";
import SettingsProviderSummary from "./SettingsProviderSummary";
import {
  CollapsibleSettingsSection,
  SettingsItem,
  SettingsSection,
  SettingsViewContext,
  type SettingsViewState,
} from "./SettingsView";
import SpeechSynthesisSettings from "./SpeechSynthesisSettings";
import { useSearchHighlight } from "./settingsSearchHighlight";
import {
  buildSearchTexts,
  countMatchesByCategory,
  findMatchingItemIds,
  getItemIdsIn,
  getUnavailableItemIds,
  isSettingsCategoryId,
  SETTINGS_CATEGORY_PARAM,
  type SettingsCategoryId,
  type SettingsItemId,
} from "./settingsSearchIndex";
import "./SettingsScreen.css";

const HISTORY_LOOKBACK_TARGETS: Array<{
  value: HistoryLookbackTarget;
  labelKey: TranslationKey;
}> = [
  { value: "action", labelKey: "settings.historyLookbackTargetAction" },
  {
    value: "conversation",
    labelKey: "settings.historyLookbackTargetConversation",
  },
  { value: "dress_up", labelKey: "settings.historyLookbackTargetDressUp" },
  {
    value: "reality_alter",
    labelKey: "settings.historyLookbackTargetRealityAlter",
  },
];

/** 3Dモデルセクションの開閉。モデルが増えると長くなるため既定は閉じる */
const SETTINGS_AVATAR_SECTION_OPEN_KEY = "settings_avatar_section_open";
/** Live2D セクションの開閉。導入済みなら普段は開く必要がないため既定は閉じる */
const SETTINGS_LIVE2D_SECTION_OPEN_KEY = "settings_live2d_section_open";
/** 新しい設定画面で選択中のカテゴリ。同じセッション内で開き直したときだけ復元する */
const SETTINGS_ACTIVE_CATEGORY_KEY = "settings_active_category";
// 従来の設定画面(新しい設定画面を OFF にしたときの表示)を削除する予定の版。
// チップの data-removal-version と同じ値にする(docs/deprecations.md)
const CLASSIC_SETTINGS_REMOVAL_VERSION = "v0.14.0";

export default function SettingsScreen() {
  const { t } = useTranslation();
  const [avatarSectionOpen, setAvatarSectionOpen] = usePersistedState<boolean>(
    SETTINGS_AVATAR_SECTION_OPEN_KEY,
    false,
    {
      serialize: (open) => (open ? "1" : "0"),
      deserialize: (raw) => raw === "1",
    },
  );
  const [avatarSummary, setAvatarSummary] = useState<AvatarModelSummary | null>(
    null,
  );
  const toggleAvatarSection = useCallback(() => {
    setAvatarSectionOpen((current) => !current);
  }, [setAvatarSectionOpen]);
  const [live2dSectionOpen, setLive2dSectionOpen] = usePersistedState<boolean>(
    SETTINGS_LIVE2D_SECTION_OPEN_KEY,
    false,
    {
      serialize: (open) => (open ? "1" : "0"),
      deserialize: (raw) => raw === "1",
    },
  );
  const [live2dStatus, setLive2dStatus] = useState<Live2dCoreStatus | null>(
    null,
  );
  const toggleLive2dSection = useCallback(() => {
    setLive2dSectionOpen((current) => !current);
  }, [setLive2dSectionOpen]);
  const {
    state,
    setDifficulty,
    setBloomCalcMethod,
    setFeelingMode,
    setGenderCongruenceLlmEnabled,
    setLanguage,
    setNsfwMode,
    setShowAchievementNotifications,
    setShowRealityAttributeNotification,
    setAdventureEnabled,
    setExperimentalPromptExpanderEnabled,
    setCharacterChatEnabled,
    setExperimentalSalonEnabled,
    setExperimentalHakoniwaEnabled,
    setAdventureEnableCompositeScene,
    setPlayMemoryEnabled,
    setEnableSurroundingsImage,
    setSurroundingsIncludePeople,
    setClothingColorConsistency,
    setRespectClothingLayers,
    setFontFamily,
    setConfirmFavoriteRemove,
    setIncludeSalonSessionsInGallery,
    setLinkChatToImage,
    setEnableMultiplePeople,
    setNovelaiTextModel,
    setNovelaiImageModel,
    setNovelaiCuratedImageModel,
    isNovelaiV5Active,
    setHistoryLookbackCount,
    setNovelaiAutoGeneration,
    setHistoryLookbackTarget,
    setNewSettingsScreenEnabled,
    resetSettings,
  } = useSettings();

  const isV2 = state.newSettingsScreenEnabled;
  const [activeCategory, setActiveCategory] =
    usePersistedState<SettingsCategoryId>(
      SETTINGS_ACTIVE_CATEGORY_KEY,
      "game",
      {
        storage: "session",
        serialize: (category) => category,
        deserialize: (raw) => {
          if (!isSettingsCategoryId(raw)) {
            throw new Error(`Unknown settings category: ${raw}`);
          }
          return raw;
        },
      },
    );
  const [query, setQuery] = useState("");
  // 「NovelAI でも以前の動きを使う」を ON にする前の確認
  const [autoGenerationConfirmOpen, setAutoGenerationConfirmOpen] =
    useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  // ほかの画面の「設定を開く」から、カテゴリを指定して開く(/settings?category=novelai)
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedParam = searchParams.get(SETTINGS_CATEGORY_PARAM);
  const requestedCategory =
    requestedParam !== null && isSettingsCategoryId(requestedParam)
      ? requestedParam
      : null;
  // 指定があるあいだは、覚えている選択より指定を先に使う。
  // ナビは開いた時点で選択中のカテゴリへフォーカスを移すので、最初の描画から反映する
  const shownCategory = requestedCategory ?? activeCategory;

  const searchTexts = useMemo(() => buildSearchTexts((key) => t(key)), [t]);
  const unavailableIds = useMemo(
    () => getUnavailableItemIds({ state, isNovelaiV5Active }),
    [state, isNovelaiV5Active],
  );
  const matchedIds = useMemo(
    () =>
      isV2 ? findMatchingItemIds(query, searchTexts, unavailableIds) : null,
    [isV2, query, searchTexts, unavailableIds],
  );
  const matchCounts = useMemo(
    () => (matchedIds === null ? null : countMatchesByCategory(matchedIds)),
    [matchedIds],
  );
  const view = useMemo<SettingsViewState>(
    () => ({
      mode: isV2 ? "v2" : "classic",
      activeCategory: shownCategory,
      matchedIds,
      unavailableIds,
    }),
    [isV2, shownCategory, matchedIds, unavailableIds],
  );

  const handleQueryChange = useCallback((next: string) => {
    setQuery(next);
    contentRef.current?.scrollTo({ top: 0 });
  }, []);
  const handleSelectCategory = useCallback(
    (category: SettingsCategoryId) => {
      setQuery("");
      setActiveCategory(category);
      contentRef.current?.scrollTo({ top: 0 });
    },
    [setActiveCategory],
  );
  useSearchHighlight(contentRef, isV2 ? query : "");

  // 指定されたカテゴリを選択として覚え、URL から指定を外す
  useEffect(() => {
    if (requestedParam === null) return;
    if (requestedCategory !== null) {
      setQuery("");
      setActiveCategory(requestedCategory);
      if (isV2) {
        contentRef.current?.scrollTo({ top: 0 });
      } else {
        // 従来の画面は 1 ページに並ぶので、その節まで送る
        contentRef.current
          ?.querySelector(`[data-settings-category="${requestedCategory}"]`)
          ?.scrollIntoView({ block: "start" });
      }
    }
    // 指定は 1 回だけ使う(このあとカテゴリを選び直しても戻さない)
    setSearchParams(
      (params) => {
        const next = new URLSearchParams(params);
        next.delete(SETTINGS_CATEGORY_PARAM);
        return next;
      },
      { replace: true },
    );
  }, [
    requestedParam,
    requestedCategory,
    isV2,
    setActiveCategory,
    setSearchParams,
  ]);

  const nanogptSettings = useNanogptSettings();

  // NovelAI を絵か文章のどちらかで使っているか(使っていなければ「以前の動き」は効かない)
  const novelaiInUse =
    state.imageProvider === "novelai" || state.novelaiTextInUse;

  const difficultyOptions = [
    {
      id: "easy",
      label: t("settings.easy"),
      description: t("settings.easyDesc"),
    },
    {
      id: "normal",
      label: t("settings.normal"),
      description: t("settings.normalDesc"),
    },
    {
      id: "hard",
      label: t("settings.hard"),
      description: t("settings.hardDesc"),
    },
  ] as const;

  const feelingModeOptions = [
    {
      id: "legacy" as const,
      label: t("settings.feelingModeLegacy"),
      description: t("settings.feelingModeLegacyDesc"),
    },
    {
      id: "gender_aware" as const,
      label: t("settings.feelingModeGenderAware"),
      description: t("settings.feelingModeGenderAwareDesc"),
    },
  ];

  const bloomCalcMethodOptions = [
    {
      id: "legacy",
      label: t("settings.bloomCalcLegacy"),
      description: t("settings.bloomCalcLegacyDesc"),
    },
    {
      id: "new",
      label: t("settings.bloomCalcNew"),
      description: t("settings.bloomCalcNewDesc"),
    },
  ] as const;

  const languageOptions = [
    { id: "ja", label: t("settings.ja"), description: t("settings.jaDesc") },
    {
      id: "en",
      label: t("settings.en"),
      description: t("settings.enDesc"),
    },
  ] as const;

  const fontOptions = [
    {
      id: "system",
      label: t("settings.fontSystem"),
      description: t("settings.fontSystemDesc"),
    },
    {
      id: "browser-default",
      label: t("settings.fontBrowserDefault"),
      description: t("settings.fontBrowserDefaultDesc"),
    },
    {
      id: "noto-sans-jp",
      label: "Noto Sans JP",
      description: t("settings.fontNotoSansJPDesc"),
    },
    {
      id: "biz-udgothic",
      label: "BIZ UDGothic",
      description: t("settings.fontBizUDGothicDesc"),
    },
    {
      id: "biz-udmincho",
      label: "BIZ UDMincho",
      description: t("settings.fontBizUDMinchoDesc"),
    },
    {
      id: "inter",
      label: "Inter",
      description: t("settings.fontInterDesc"),
    },
    {
      id: "roboto-mono",
      label: "Roboto Mono",
      description: t("settings.fontRobotoMonoDesc"),
    },
  ] as const;

  const handleReset = () => {
    if (confirm(t("settings.resetConfirm"))) {
      resetSettings();
    }
  };

  const itemNodes: Record<SettingsItemId, ReactNode> = {
    difficulty: (
      <div className="settings-screen__item">
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.difficulty")}
          </span>
        </div>
        <SettingsChoice
          name="difficulty"
          label={t("settings.difficulty")}
          value={state.difficulty}
          options={difficultyOptions}
          onChange={setDifficulty}
        />
      </div>
    ),
    bloomCalcMethod: (
      <div className="settings-screen__item">
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.bloomCalcMethod")}
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.bloomCalcMethodDesc")}
          </span>
        </div>
        <SettingsChoice
          name="bloomCalcMethod"
          label={t("settings.bloomCalcMethod")}
          value={state.bloomCalcMethod}
          options={bloomCalcMethodOptions}
          onChange={setBloomCalcMethod}
        />
      </div>
    ),
    feelingMode: (
      <div className="settings-screen__item">
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.feelingMode")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.7.0"
            >
              Experimental
            </span>
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.feelingModeDesc")}
          </span>
        </div>
        <SettingsChoice
          name="feelingMode"
          label={t("settings.feelingMode")}
          value={state.feelingMode}
          options={feelingModeOptions}
          onChange={setFeelingMode}
        />
      </div>
    ),
    genderCongruenceLlm: (
      <div className="settings-screen__item">
        <label
          className="settings-screen__toggle"
          style={
            state.feelingMode !== "gender_aware" ? { opacity: 0.55 } : undefined
          }
        >
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.genderCongruenceLlm")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.genderCongruenceLlmDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.genderCongruenceLlmEnabled}
            disabled={state.feelingMode !== "gender_aware"}
            onChange={(e) => setGenderCongruenceLlmEnabled(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    nsfwMode: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.nsfwMode")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.nsfwDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.nsfwMode}
            onChange={(e) => setNsfwMode(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    language: (
      <div className="settings-screen__item">
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.language")}
          </span>
        </div>
        <SettingsChoice
          name="language"
          label={t("settings.language")}
          value={state.language}
          options={languageOptions}
          onChange={setLanguage}
        />
      </div>
    ),
    adventureEnabled: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.adventureEnabled")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.adventureEnabledDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.adventureEnabled}
            onChange={(e) => setAdventureEnabled(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    adventureCompositeScene: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.adventureEnableCompositeScene")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.adventureEnableCompositeSceneDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.adventureEnableCompositeScene}
            onChange={(e) => setAdventureEnableCompositeScene(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    fontFamily: (
      <div className="settings-screen__item">
        <div className="settings-screen__item-header">
          <span className="settings-screen__item-label">
            {t("settings.fontFamily")}
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.fontFamilyDesc")}
          </span>
        </div>
        <div className="settings-screen__select-wrapper">
          <select
            className="settings-screen__select"
            value={state.fontFamily}
            onChange={(e) => setFontFamily(e.target.value)}
          >
            {fontOptions.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <p className="settings-screen__font-preview">
          {t("settings.fontPreview")}
        </p>
      </div>
    ),
    confirmFavoriteRemove: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.confirmFavoriteRemove")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.confirmFavoriteRemoveDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.confirmFavoriteRemove}
            onChange={(e) => setConfirmFavoriteRemove(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    gallerySalonSessions: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.gallerySalonSessions")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.gallerySalonSessionsDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.includeSalonSessionsInGallery}
            onChange={(e) => setIncludeSalonSessionsInGallery(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    novelaiImageModelNsfw: (
      <div className="settings-screen__item">
        <div className="settings-screen__toggle-info">
          <span className="settings-screen__item-label">
            {t("settings.novelaiImageModelNsfw")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.7.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.novelaiImageModelNsfwDesc")}
          </span>
        </div>
        <div className="settings-screen__select-wrapper">
          <select
            className="settings-screen__select"
            value={state.novelaiImageModel}
            onChange={(e) => setNovelaiImageModel(e.target.value)}
          >
            <option value="nai-diffusion-4-5-full">
              {t("settings.novelaiImageModelV45Full")}
            </option>
            <option value="nai-diffusion-5-full">
              {t("settings.novelaiImageModelV5Full")}
            </option>
            <option value="nai-diffusion-5-full-medium">
              {t("settings.novelaiImageModelV5FullEconomy")}
            </option>
          </select>
        </div>
      </div>
    ),
    novelaiImageModelSfw: (
      <div className="settings-screen__item">
        <div className="settings-screen__toggle-info">
          <span className="settings-screen__item-label">
            {t("settings.novelaiImageModelSfw")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.7.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.novelaiImageModelSfwDesc")}
          </span>
        </div>
        <div className="settings-screen__select-wrapper">
          <select
            className="settings-screen__select"
            value={state.novelaiCuratedImageModel}
            onChange={(e) => setNovelaiCuratedImageModel(e.target.value)}
          >
            <option value="nai-diffusion-4-5-curated">
              {t("settings.novelaiImageModelV45Curated")}
            </option>
            <option value="nai-diffusion-5-curated">
              {t("settings.novelaiImageModelV5Curated")}
            </option>
          </select>
        </div>
      </div>
    ),
    novelaiUsage: state.anlasBalance?.usage && (
      <div className="settings-screen__item">
        <div className="settings-screen__toggle-info">
          <span className="settings-screen__item-label">
            {t("settings.novelaiUsageTitle")}
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.novelaiUsageDesc")}
          </span>
        </div>
        <NovelaiUsageBar usage={state.anlasBalance.usage} />
      </div>
    ),
    selfProfile: <SelfProfileEditor />,
    memory: <MemorySettings />,
    speech: <SpeechSynthesisSettings />,
    auxTextProvider: <AuxTextProviderSetting />,
    nanogptStatus: <NanoGptStatusItem />,
    nanogptTextModel: <NanoGptTextModelItem data={nanogptSettings} />,
    nanogptImageModel: <NanoGptImageModelItem data={nanogptSettings} />,
    novelaiAutoGeneration: (
      <div className="settings-screen__item settings-screen__item--caution">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.novelaiAutoGeneration")}
              <span className="settings-screen__caution-chip">
                {t("settings.novelaiAutoGenerationChip")}
              </span>
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.novelaiAutoGenerationDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.novelaiAutoGeneration}
            onChange={(event) => {
              if (event.target.checked) setAutoGenerationConfirmOpen(true);
              else setNovelaiAutoGeneration(false);
            }}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
        {/* OFF のあいだも、影響があることを一言で出す(ON にすると全文の警告に替わる) */}
        {state.novelaiAutoGeneration ? (
          <p className="settings-screen__item-note">
            {t("settings.novelaiAutoGenerationWarning")}
          </p>
        ) : (
          <p className="settings-screen__caution-text">
            {t("settings.novelaiAutoGenerationCaution")}
          </p>
        )}
        {/* 免責は ON・OFF のどちらでも出す */}
        <p className="settings-screen__caution-text">
          {t("settings.novelaiAutoGenerationDisclaimer")}
        </p>
        {!novelaiInUse && (
          <p className="settings-screen__item-desc">
            {t("settings.novelaiNotInUse")}
          </p>
        )}
      </div>
    ),
    achievementNotify: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.achievementNotify")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.achievementNotifyDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.showAchievementNotifications}
            onChange={(e) => setShowAchievementNotifications(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    realityAttributeNotify: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.realityAttributeNotify")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.realityAttributeNotifyDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.showRealityAttributeNotification}
            onChange={(e) =>
              setShowRealityAttributeNotification(e.target.checked)
            }
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    promptExpander: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalPromptExpander")}
              <span
                className="feature-chip-experimental"
                data-feature-version="v0.8.0"
                style={{ marginLeft: "0.5rem" }}
              >
                Experimental
              </span>
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalPromptExpanderDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.experimentalPromptExpanderEnabled}
            onChange={(e) =>
              setExperimentalPromptExpanderEnabled(e.target.checked)
            }
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    characterChat: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.characterChatEnabled")}
              <span
                className="feature-chip-new"
                data-feature-version="v0.11.0"
                style={{ marginLeft: "0.5rem" }}
              >
                New
              </span>
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.characterChatEnabledDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.characterChatEnabled}
            onChange={(e) => setCharacterChatEnabled(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    characterChatRealWorld: <CharacterChatRealWorldSettings />,
    hakoniwaWebSearch: <HakoniwaWebSearchSetting />,
    hakoniwaDefaults: <HakoniwaDefaultsSetting />,
    hakoniwaOpening: <HakoniwaOpeningSetting />,
    salon: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalSalon")}
              <span
                className="feature-chip-experimental"
                data-feature-version="v0.10.0"
                style={{ marginLeft: "0.5rem" }}
              >
                Experimental
              </span>
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalSalonDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.experimentalSalonEnabled}
            onChange={(e) => setExperimentalSalonEnabled(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    hakoniwa: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalHakoniwa")}
              <span
                className="feature-chip-experimental"
                data-feature-version="v0.12.0"
                style={{ marginLeft: "0.5rem" }}
              >
                Experimental
              </span>
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalHakoniwaDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.experimentalHakoniwaEnabled}
            onChange={(e) => setExperimentalHakoniwaEnabled(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    surroundings: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalSurroundings")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalSurroundingsDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.enableSurroundingsImage}
            onChange={(e) => setEnableSurroundingsImage(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    surroundingsPeople: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalSurroundingsPeople")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalSurroundingsPeopleDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.surroundingsIncludePeople}
            onChange={(e) => setSurroundingsIncludePeople(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    clothingColor: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalClothingColor")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalClothingColorDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.clothingColorConsistency}
            onChange={(e) => setClothingColorConsistency(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    respectClothingLayers: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.respectClothingLayers")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.respectClothingLayersDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.respectClothingLayers}
            onChange={(e) => setRespectClothingLayers(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    historyLookbackCount: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.historyLookbackCount")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.historyLookbackCountDesc")}
            </span>
          </div>
          <input
            type="number"
            min={5}
            max={20}
            step={1}
            value={state.historyLookbackCount}
            onChange={(e) => {
              const v = Number.parseInt(e.target.value, 10);
              if (!Number.isNaN(v)) {
                setHistoryLookbackCount(v);
              }
            }}
            className="settings-screen__number-input"
            aria-label={t("settings.historyLookbackCount")}
          />
        </label>
      </div>
    ),
    historyLookbackTargets: (
      <div className="settings-screen__item">
        <fieldset className="settings-screen__checkbox-fieldset">
          <legend className="settings-screen__item-label">
            {t("settings.historyLookbackTargets")}
          </legend>
          <p className="settings-screen__item-desc">
            {t("settings.historyLookbackTargetsDesc")}
          </p>
          <div className="settings-screen__checkbox-group">
            {HISTORY_LOOKBACK_TARGETS.map((target) => (
              <label key={target.value} className="settings-screen__checkbox">
                <input
                  type="checkbox"
                  checked={state.historyLookbackTargets[target.value]}
                  onChange={(event) =>
                    setHistoryLookbackTarget(target.value, event.target.checked)
                  }
                />
                <span>{t(target.labelKey)}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>
    ),
    enableMultiplePeople: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.enableMultiplePeople")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.enableMultiplePeopleDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.enableMultiplePeople}
            onChange={(e) => setEnableMultiplePeople(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    novelaiTextModel: (
      <div className="settings-screen__item">
        <div className="settings-screen__toggle-info">
          <span className="settings-screen__item-label">
            {t("settings.novelaiTextModel")}
          </span>
          <span className="settings-screen__item-desc">
            {t("settings.novelaiTextModelDesc")}
          </span>
        </div>
        <div className="settings-screen__select-wrapper">
          <select
            className="settings-screen__select"
            value={state.novelaiTextModel}
            onChange={(e) => setNovelaiTextModel(e.target.value)}
          >
            <option value="glm-4-6">{t("settings.novelaiTextModelGlm")}</option>
            <option value="xialong-v1">
              {t("settings.novelaiTextModelXialong")}
            </option>
          </select>
        </div>
        {state.nanogptTextInUse && (
          <p className="settings-screen__item-note">
            {t("settings.novelaiTextModelPromptExpanderOnly")}
          </p>
        )}
      </div>
    ),
    linkChatToImage: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.linkChatToImage")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.linkChatToImageDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.linkChatToImage}
            onChange={(e) => setLinkChatToImage(e.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
      </div>
    ),
    playMemory: (
      <div className="settings-screen__item">
        <label className="settings-screen__toggle">
          <div className="settings-screen__toggle-info">
            <span className="settings-screen__item-label">
              {t("settings.experimentalPlayMemory")}
            </span>
            <span className="settings-screen__item-desc">
              {t("settings.experimentalPlayMemoryDesc")}
            </span>
          </div>
          <input
            type="checkbox"
            checked={state.playMemoryEnabled}
            onChange={(event) => setPlayMemoryEnabled(event.target.checked)}
            className="settings-screen__toggle-input"
          />
          <span className="settings-screen__toggle-switch" />
        </label>
        {state.playMemoryEnabled && (
          <p className="settings-screen__play-memory-warning">
            {t("settings.experimentalPlayMemoryWarning")}
          </p>
        )}
      </div>
    ),
    avatarModels: <AvatarModelSettings onSummaryChange={setAvatarSummary} />,
    live2d: <Live2dSettings onStatusChange={setLive2dStatus} />,
    reset: (
      <div className="settings-screen__item">
        <button
          type="button"
          className="settings-screen__reset-btn"
          onClick={handleReset}
        >
          {t("settings.reset")}
        </button>
        <p className="settings-screen__item-desc">{t("settings.resetDesc")}</p>
      </div>
    ),
  };

  const layout = isV2 ? "v2" : "classic";
  const renderItems = (category: SettingsCategoryId) =>
    getItemIdsIn(category, layout).map((id) => (
      <SettingsItem key={id} id={id}>
        {itemNodes[id]}
      </SettingsItem>
    ));

  const sections = (
    <>
      {/* ゲーム設定 */}
      <SettingsSection category="game" title={t("settings.gameSection")}>
        {renderItems("game")}
      </SettingsSection>

      {/* NovelAI の利用(API 利用方針に合わせた動きと、以前に近い流れへ戻す方法) */}
      <SettingsSection
        category="novelai"
        title={
          <>
            {t("settings.novelaiSection")}
            {state.novelaiAutoGeneration && (
              <span className="settings-screen__caution-chip">
                {t("settings.novelaiPreviousBehaviorOn")}
              </span>
            )}
          </>
        }
      >
        <p className="settings-screen__section-note">
          {t(novelaiSectionNoteKey(state))}
        </p>
        {renderItems("novelai")}
      </SettingsSection>

      {/* NanoGPT(サブスクリプションで生成する構成の、接続・利用状況とモデル) */}
      <SettingsSection category="nanogpt" title={t("settings.nanogptSection")}>
        <p className="settings-screen__section-note">
          {t("settings.nanogptSectionNote")}
        </p>
        {renderItems("nanogpt")}
      </SettingsSection>

      {/* TSFシナリオ(v0.9.0 で Experimental から昇格。既定 ON) */}
      <SettingsSection
        category="adventure"
        title={t("settings.adventureSection")}
      >
        {renderItems("adventure")}
      </SettingsSection>

      {/* キャラチャット(v0.11.0 で Experimental から昇格。既定 ON) */}
      <SettingsSection
        category="characterChat"
        title={t("settings.characterChatSection")}
      >
        {renderItems("characterChat")}
      </SettingsSection>

      {/* 表示設定 */}
      <SettingsSection category="display" title={t("settings.displaySection")}>
        {renderItems("display")}
      </SettingsSection>

      {/* 画像生成設定 */}
      <SettingsSection category="image" title={t("settings.imageSection")}>
        {renderItems("image")}
      </SettingsSection>

      {/* 自分自身モード キャラ設定 */}
      <SettingsSection
        category="selfProfile"
        title={t("settings.selfProfile.sectionTitle")}
      >
        {renderItems("selfProfile")}
      </SettingsSection>

      {/* メモリ機能 */}
      <SettingsSection
        category="memory"
        title={t("settings.memory.sectionTitle")}
      >
        {renderItems("memory")}
      </SettingsSection>

      {/* 音声合成 */}
      <SettingsSection
        category="speech"
        title={
          <>
            {t("settings.speech.sectionTitle")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.6.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </>
        }
      >
        {renderItems("speech")}
      </SettingsSection>

      {/* 通知設定 */}
      <SettingsSection category="notify" title={t("settings.notifySection")}>
        {renderItems("notify")}
      </SettingsSection>

      {/* 実験的機能(新しい設定画面では、役割に合うカテゴリへ移す項目がある) */}
      <SettingsSection
        category="experimental"
        title={t("settings.experimentalSection")}
      >
        {renderItems("experimental")}
      </SettingsSection>

      {/* AI箱庭: 新しい世界の既定と開幕。機能が OFF でも隠さず、有効にすると使われると添える */}
      <SettingsSection
        category="hakoniwa"
        title={
          <>
            {t("settings.hakoniwaSection")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.12.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </>
        }
      >
        <p className="settings-screen__section-note">
          {t("settings.hakoniwaSectionNote")}
        </p>
        {renderItems("hakoniwa")}
      </SettingsSection>

      {/* 3Dモデル(VRM): TSFシナリオの対面会話モードで使う。モデルが増えると
    一覧が長くなるため既定で閉じ、最下部(リセットの手前)に置く。閉じて
    いる間も中身は DOM に残し(hidden)、見出しの要約(件数)を出す */}
      <CollapsibleSettingsSection
        category="avatar"
        title={
          <>
            {t("settings.avatar.sectionTitle")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.7.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </>
        }
        summary={
          avatarSummary === null
            ? null
            : avatarSummary.total === 0
              ? t("settings.avatar.summaryEmpty")
              : t("settings.avatar.summary", {
                  total: avatarSummary.total,
                  characters: avatarSummary.characters,
                })
        }
        open={avatarSectionOpen}
        onToggle={toggleAvatarSection}
        bodyId="settings-avatar-section"
        toggleTestId="settings-avatar-toggle"
      >
        {renderItems("avatar")}
      </CollapsibleSettingsSection>

      {/* Live2D: 案内役キャラの Live2D 表示に必要な Cubism Core は同梱して
    いないため、入手先と配置先を案内する。3Dモデル(VRM)と同じく既定で
    閉じ、見出しの要約に配置状況を出す */}
      <CollapsibleSettingsSection
        category="live2d"
        title={
          <>
            {t("settings.live2d.sectionTitle")}
            <span
              className="feature-chip-experimental"
              data-feature-version="v0.9.0"
              style={{ marginLeft: "0.5rem" }}
            >
              Experimental
            </span>
          </>
        }
        summary={
          live2dStatus === null
            ? null
            : live2dStatus === "ready"
              ? t("settings.live2d.statusReady")
              : t("settings.live2d.statusMissing")
        }
        open={live2dSectionOpen}
        onToggle={toggleLive2dSection}
        bodyId="settings-live2d-section"
        toggleTestId="settings-live2d-toggle"
      >
        {renderItems("live2d")}
      </CollapsibleSettingsSection>

      {/* リセット */}
      <SettingsSection
        category="data"
        className="settings-screen__section--danger"
        title={t("settings.dataSection")}
      >
        {renderItems("data")}
      </SettingsSection>
    </>
  );

  return (
    <MainLayout>
      <SettingsViewContext.Provider value={view}>
        <div
          className={
            isV2 ? "settings-screen settings-screen--v2" : "settings-screen"
          }
        >
          <header className="settings-screen__header">
            <h1 className="settings-screen__title">
              {t("settings.title")}
              {!isV2 && (
                <span
                  className="feature-chip-deprecated"
                  data-removal-version="v0.14.0"
                  title={t("settings.classicDeprecated", {
                    version: CLASSIC_SETTINGS_REMOVAL_VERSION,
                  })}
                >
                  Deprecated
                </span>
              )}
            </h1>
            <label className="settings-screen__toggle settings-screen__header-toggle">
              <span className="settings-screen__item-label">
                {t("settings.newSettingsScreen")}
              </span>
              <input
                type="checkbox"
                checked={isV2}
                onChange={(e) => setNewSettingsScreenEnabled(e.target.checked)}
                className="settings-screen__toggle-input"
              />
              <span className="settings-screen__toggle-switch" />
            </label>
          </header>

          <SettingsProviderSummary />

          {isV2 ? (
            <div className="settings-v2">
              <SettingsNav
                query={query}
                onQueryChange={handleQueryChange}
                activeCategory={shownCategory}
                onSelectCategory={handleSelectCategory}
                matchCounts={matchCounts}
              />
              <div
                ref={contentRef}
                className="settings-screen__content settings-v2__content"
              >
                {matchedIds !== null && matchedIds.size === 0 && (
                  <div className="settings-v2__empty" role="status">
                    <p className="settings-v2__empty-text">
                      {t("settings.searchNoResults", { query: query.trim() })}
                    </p>
                    <button
                      type="button"
                      className="settings-v2__empty-clear"
                      onClick={() => handleQueryChange("")}
                    >
                      {t("settings.searchClear")}
                    </button>
                  </div>
                )}
                {sections}
              </div>
            </div>
          ) : (
            <div ref={contentRef} className="settings-screen__content">
              <p
                className="settings-screen__deprecated-notice"
                role="note"
                data-testid="settings-classic-deprecated"
              >
                {t("settings.classicDeprecated", {
                  version: CLASSIC_SETTINGS_REMOVAL_VERSION,
                })}
                <button
                  type="button"
                  className="settings-screen__terms-read"
                  onClick={() => setNewSettingsScreenEnabled(true)}
                >
                  {t("settings.classicSwitchToNew")}
                </button>
              </p>
              {sections}
            </div>
          )}
        </div>
      </SettingsViewContext.Provider>
      <ConfirmDialog
        open={autoGenerationConfirmOpen}
        title={t("settings.novelaiAutoGenerationConfirmTitle")}
        confirmLabel={t("settings.novelaiAutoGenerationConfirm")}
        cancelLabel={t("settings.novelaiAutoGenerationCancel")}
        onConfirm={() => {
          setAutoGenerationConfirmOpen(false);
          setNovelaiAutoGeneration(true);
        }}
        onCancel={() => setAutoGenerationConfirmOpen(false)}
        testId="novelai-auto-generation-confirm"
      >
        <p>{t("settings.novelaiAutoGenerationWarning")}</p>
        <p>
          <strong>{t("settings.novelaiAutoGenerationDisclaimer")}</strong>
        </p>
        <p>{t("settings.novelaiAutoGenerationConfirmBody")}</p>
      </ConfirmDialog>
    </MainLayout>
  );
}
