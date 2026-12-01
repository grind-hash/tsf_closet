import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  HAKONIWA_ADDRESS_STYLES,
  HAKONIWA_PLAYER_PARTNER,
  type HakoniwaAddressStyle,
  type HakoniwaGender,
  type HakoniwaResident,
  type HakoniwaResidentInput,
} from "../../apis/hakoniwa";
import { useHakoniwa } from "../../contexts/HakoniwaContext";
import { useSettings } from "../../contexts/SettingsContext";
import ConfirmDialog from "../ui/ConfirmDialog";
import { GenderSegments } from "./HakoniwaCharacterAdder";
import HakoniwaErrorBanner from "./HakoniwaErrorBanner";
import HakoniwaLookFields from "./HakoniwaLookFields";
import { affinityLevel } from "./hakoniwaLabels";

const NAME_MAX = 30;
const PERSONALITY_MAX = 300;
const APPEARANCE_MAX = 300;
const GENDER_LABEL_MAX = 20;
const AFFINITY_MIN = -50;
const AFFINITY_MAX = 50;
const INTIMACY_MAX = 9999;

/** 前と変わった値だけを残す(住民どうしの値は相手の側にも入るため、触っていない値は送らない) */
function changedEntries(
  edited: Record<string, number>,
  initial: Record<string, number>,
): Record<string, number> | undefined {
  const changed = Object.entries(edited).filter(
    ([key, value]) => value !== (initial[key] ?? 0),
  );
  return changed.length > 0 ? Object.fromEntries(changed) : undefined;
}

function clampNumber(value: string, low: number, high: number): number {
  const parsed = Math.round(Number(value));
  if (!Number.isFinite(parsed)) return 0;
  return Math.min(high, Math.max(low, parsed));
}

interface HakoniwaResidentModalProps {
  /** 編集する住民。null なら新しく迎える */
  resident: HakoniwaResident | null;
  onClose: () => void;
}

/**
 * 住民の追加・編集。外見の説明はプレイヤーの文章のまま保存し、画像のタグは
 * 「説明からタグを作る」で作るか手で書く(欄のタグをそのまま保存する)。
 */
export default function HakoniwaResidentModal({
  resident,
  onClose,
}: HakoniwaResidentModalProps) {
  const { t } = useTranslation();
  const { world, saveResident, makeResidentTags, busy } = useHakoniwa();
  const {
    state: { nsfwMode },
  } = useSettings();
  const nameId = useId();
  const personalityId = useId();
  const genderId = useId();
  const genderLabelId = useId();
  const addressId = useId();
  const relationsId = useId();
  const [name, setName] = useState(resident?.name ?? "");
  const [personality, setPersonality] = useState(resident?.personality ?? "");
  const [gender, setGender] = useState<HakoniwaGender>(
    resident?.gender ?? "female",
  );
  const [genderLabel, setGenderLabel] = useState(resident?.gender_label ?? "");
  const [appearance, setAppearance] = useState(resident?.appearance_text ?? "");
  const [dress, setDress] = useState(resident?.dress_text ?? "");
  const [addressStyle, setAddressStyle] = useState<HakoniwaAddressStyle>(
    resident?.address_style ?? "given_san",
  );
  const [baseTags, setBaseTags] = useState(resident?.base_tags ?? "");
  const [dressTags, setDressTags] = useState(resident?.dress_tags ?? "");
  const [makingBase, setMakingBase] = useState(false);
  const [makingDress, setMakingDress] = useState(false);
  // 好感度・エッチの記録(編集のときだけ)。開閉式の節に置く
  const others = (world?.residents ?? []).filter(
    (item) => item.id !== resident?.id,
  );
  const initialPlayerAffinity = resident?.player_affinity ?? 0;
  const initialAffinities = Object.fromEntries(
    others.map((item) => [item.id, resident?.affinities[item.id] ?? 0]),
  );
  const initialIntimacy = Object.fromEntries(
    [HAKONIWA_PLAYER_PARTNER, ...others.map((item) => item.id)].map((key) => [
      key,
      resident?.intimacy?.[key]?.count ?? 0,
    ]),
  );
  const [relationsOpen, setRelationsOpen] = useState(false);
  const [playerAffinity, setPlayerAffinity] = useState(initialPlayerAffinity);
  const [affinities, setAffinities] =
    useState<Record<string, number>>(initialAffinities);
  const [intimacy, setIntimacy] =
    useState<Record<string, number>>(initialIntimacy);
  const saving = busy === "resident";
  const playerName = world?.player_name || t("hakoniwa.chat.you");

  const handleSave = async () => {
    const input: HakoniwaResidentInput = {
      name: name.trim(),
      personality: personality.trim(),
      gender,
      gender_label: genderLabel.trim(),
      appearance_text: appearance.trim(),
      dress_text: dress.trim(),
      address_style: addressStyle,
      base_tags: baseTags.trim(),
      dress_tags: dressTags.trim(),
    };
    if (resident) {
      if (playerAffinity !== initialPlayerAffinity) {
        input.player_affinity = playerAffinity;
      }
      input.affinities = changedEntries(affinities, initialAffinities);
      if (nsfwMode) input.intimacy = changedEntries(intimacy, initialIntimacy);
    }
    const saved = await saveResident(input, resident?.id);
    if (saved) onClose();
  };

  const affinityRow = (
    key: string,
    label: string,
    value: number,
    onChange: (value: number) => void,
  ) => (
    <div className="hakoniwa-relation-edit__row" key={key}>
      <span className="hakoniwa-relation-edit__name">{label}</span>
      <input
        type="range"
        min={AFFINITY_MIN}
        max={AFFINITY_MAX}
        value={value}
        aria-label={label}
        onChange={(event) =>
          onChange(clampNumber(event.target.value, AFFINITY_MIN, AFFINITY_MAX))
        }
      />
      <span className="hakoniwa-relation-edit__value">
        {t(`hakoniwa.residents.affinityLabels.${affinityLevel(value)}`)}（
        {value}）
      </span>
    </div>
  );

  return (
    <ConfirmDialog
      open
      className="hakoniwa-form-dialog"
      title={
        resident
          ? t("hakoniwa.residentForm.titleEdit")
          : t("hakoniwa.residentForm.titleAdd")
      }
      confirmLabel={
        saving
          ? t("hakoniwa.residentForm.saving")
          : t("hakoniwa.residentForm.save")
      }
      cancelLabel={t("hakoniwa.residentForm.cancel")}
      confirmDisabled={
        !name.trim() ||
        !personality.trim() ||
        !baseTags.trim() ||
        makingBase ||
        makingDress
      }
      busy={saving}
      onCancel={onClose}
      onConfirm={() => void handleSave()}
    >
      <div className="hakoniwa-form">
        <HakoniwaErrorBanner placement="dialog" clearOnMount />
        <label className="hakoniwa-field" htmlFor={nameId}>
          <span>{t("hakoniwa.residentForm.name")}</span>
          <input
            id={nameId}
            type="text"
            value={name}
            maxLength={NAME_MAX}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label className="hakoniwa-field" htmlFor={personalityId}>
          <span>{t("hakoniwa.residentForm.personality")}</span>
          <textarea
            id={personalityId}
            rows={3}
            value={personality}
            maxLength={PERSONALITY_MAX}
            placeholder={t("hakoniwa.residentForm.personalityPlaceholder")}
            onChange={(event) => setPersonality(event.target.value)}
          />
        </label>
        <div className="hakoniwa-field">
          <span id={genderId}>{t("hakoniwa.residentForm.gender")}</span>
          <GenderSegments
            value={gender}
            onChange={setGender}
            labelledBy={genderId}
          />
        </div>
        <label className="hakoniwa-field" htmlFor={genderLabelId}>
          <span>{t("hakoniwa.residentForm.genderLabel")}</span>
          <input
            id={genderLabelId}
            type="text"
            value={genderLabel}
            maxLength={GENDER_LABEL_MAX}
            placeholder={t("hakoniwa.residentForm.genderLabelPlaceholder")}
            onChange={(event) => setGenderLabel(event.target.value)}
          />
        </label>
        <p className="hakoniwa-note">
          {t("hakoniwa.residentForm.genderLabelNote")}
        </p>
        <label className="hakoniwa-field" htmlFor={addressId}>
          <span>{t("hakoniwa.residentForm.addressStyle")}</span>
          <select
            id={addressId}
            value={addressStyle}
            onChange={(event) =>
              setAddressStyle(event.target.value as HakoniwaAddressStyle)
            }
          >
            {HAKONIWA_ADDRESS_STYLES.map((style) => (
              <option key={style} value={style}>
                {t(`hakoniwa.residentForm.addressStyles.${style}`)}
              </option>
            ))}
          </select>
        </label>
        <p className="hakoniwa-note">
          {t("hakoniwa.residentForm.addressNote")}
        </p>
        <HakoniwaLookFields
          descriptionLabel={t("hakoniwa.residentForm.appearance")}
          description={appearance}
          onDescriptionChange={setAppearance}
          descriptionPlaceholder={t(
            "hakoniwa.residentForm.appearancePlaceholder",
          )}
          descriptionMax={APPEARANCE_MAX}
          note={t("hakoniwa.residentForm.appearanceNote")}
          tagsLabel={t("hakoniwa.residentForm.tags")}
          tags={baseTags}
          onTagsChange={setBaseTags}
          tagsPlaceholder={t("hakoniwa.residentForm.tagsPlaceholder")}
          required
          canMake={Boolean(appearance.trim())}
          onMake={() =>
            makeResidentTags({
              appearance_text: appearance.trim(),
              gender,
              dress: false,
            })
          }
          onMakingChange={setMakingBase}
        />
        <HakoniwaLookFields
          descriptionLabel={t("hakoniwa.residentForm.dress")}
          description={dress}
          onDescriptionChange={setDress}
          descriptionPlaceholder={t("hakoniwa.residentForm.dressPlaceholder")}
          descriptionMax={APPEARANCE_MAX}
          tagsLabel={t("hakoniwa.residentForm.dressTags")}
          tags={dressTags}
          onTagsChange={setDressTags}
          tagsPlaceholder={t("hakoniwa.residentForm.dressTagsPlaceholder")}
          showTagsNote={false}
          canMake={Boolean(dress.trim())}
          onMake={() =>
            makeResidentTags({
              appearance_text: dress.trim(),
              gender,
              dress: true,
            })
          }
          onMakingChange={setMakingDress}
        />
        {resident && (
          <section className="hakoniwa-advanced">
            <button
              type="button"
              className="hakoniwa-advanced__header"
              aria-expanded={relationsOpen}
              aria-controls={relationsId}
              onClick={() => setRelationsOpen((open) => !open)}
            >
              <span className="hakoniwa-advanced__chevron" aria-hidden>
                {relationsOpen ? "▾" : "▸"}
              </span>
              <span className="hakoniwa-advanced__title">
                {nsfwMode
                  ? t("hakoniwa.residentForm.relationsHeadingNsfw")
                  : t("hakoniwa.residentForm.relationsHeading")}
              </span>
            </button>
            <div
              id={relationsId}
              className="hakoniwa-advanced__body hakoniwa-relation-edit"
              hidden={!relationsOpen}
            >
              {affinityRow(
                HAKONIWA_PLAYER_PARTNER,
                t("hakoniwa.residentForm.playerAffinity", { name: playerName }),
                playerAffinity,
                setPlayerAffinity,
              )}
              {others.length > 0 && (
                <>
                  <h3>{t("hakoniwa.residentForm.residentAffinities")}</h3>
                  {others.map((item) =>
                    affinityRow(
                      item.id,
                      item.name,
                      affinities[item.id] ?? 0,
                      (value) =>
                        setAffinities((current) => ({
                          ...current,
                          [item.id]: value,
                        })),
                    ),
                  )}
                  <p className="hakoniwa-note">
                    {t("hakoniwa.residentForm.affinitiesNote")}
                  </p>
                </>
              )}
              {nsfwMode && (
                <>
                  <h3>{t("hakoniwa.residentForm.intimacy")}</h3>
                  {[
                    { id: HAKONIWA_PLAYER_PARTNER, name: playerName },
                    ...others,
                  ].map((item) => (
                    <label
                      className="hakoniwa-relation-edit__row is-count"
                      key={item.id}
                    >
                      <span className="hakoniwa-relation-edit__name">
                        {item.name}
                      </span>
                      <input
                        type="number"
                        min={0}
                        max={INTIMACY_MAX}
                        aria-label={t("hakoniwa.residentForm.intimacyFor", {
                          name: item.name,
                        })}
                        value={intimacy[item.id] ?? 0}
                        onChange={(event) =>
                          setIntimacy((current) => ({
                            ...current,
                            [item.id]: clampNumber(
                              event.target.value,
                              0,
                              INTIMACY_MAX,
                            ),
                          }))
                        }
                      />
                      <span className="hakoniwa-relation-edit__value">
                        {t("hakoniwa.residentForm.times")}
                      </span>
                    </label>
                  ))}
                  <p className="hakoniwa-note">
                    {t("hakoniwa.residentForm.intimacyNote")}
                  </p>
                </>
              )}
            </div>
          </section>
        )}
      </div>
    </ConfirmDialog>
  );
}
