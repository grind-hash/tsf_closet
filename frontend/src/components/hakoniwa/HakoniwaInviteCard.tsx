import { useTranslation } from "react-i18next";
import type { HakoniwaChatInvite } from "../../apis/hakoniwa";
import { useHakoniwa } from "../../contexts/HakoniwaContext";

interface HakoniwaInviteCardProps {
  invite: HakoniwaChatInvite;
  /** 誘った住民の名前 */
  name: string;
}

/**
 * 好感度が高い住民が会話の返事に添えた誘い(デート・エッチ)。
 * あなたの性別をボタンで選んで受けると、住民とあなたが一緒に過ごす出来事を作って ADV で開く。
 */
export default function HakoniwaInviteCard({
  invite,
  name,
}: HakoniwaInviteCardProps) {
  const { t } = useTranslation();
  const { world, busy, acceptInvite, declineInvite, openAdv } = useHakoniwa();
  const answering = busy === "invite";
  const locked = busy !== null;
  const place = world?.locations.find((item) => item.id === invite.location);
  const acceptedEvent =
    invite.status === "accepted" && invite.event_id
      ? world?.events.find((item) => item.id === invite.event_id)
      : undefined;

  return (
    <section
      className={`hakoniwa-invite is-${invite.kind}${invite.status === "open" ? " is-open" : ""}`}
      aria-label={t(`hakoniwa.invite.kind.${invite.kind}`, { name })}
      data-testid="hakoniwa-invite"
    >
      <span className="hakoniwa-invite__label">
        {t(`hakoniwa.invite.kind.${invite.kind}`, { name })}
      </span>
      <p className="hakoniwa-invite__line">
        {t("hakoniwa.chronicle.line", { text: invite.line })}
      </p>
      {place && (
        <p className="hakoniwa-invite__place">
          {t("hakoniwa.invite.place", { place: place.name })}
        </p>
      )}
      {invite.status === "open" ? (
        answering ? (
          <p className="hakoniwa-invite__progress" role="status">
            <span className="hakoniwa-spinner" aria-hidden />
            {t("hakoniwa.invite.writing", { name })}
          </p>
        ) : (
          <>
            <div className="hakoniwa-invite__actions">
              {invite.genders.map((gender) => (
                <button
                  key={gender}
                  type="button"
                  className="hakoniwa-button hakoniwa-button--primary"
                  disabled={locked}
                  onClick={() => void acceptInvite(invite.id, gender)}
                >
                  {gender === "male"
                    ? t("hakoniwa.invite.acceptAsMale")
                    : t("hakoniwa.invite.acceptAsFemale")}
                </button>
              ))}
              <button
                type="button"
                className="hakoniwa-button hakoniwa-button--ghost"
                disabled={locked}
                onClick={() => void declineInvite(invite.id)}
              >
                {t("hakoniwa.invite.decline")}
              </button>
            </div>
            <p className="hakoniwa-note">
              {t("hakoniwa.invite.note", { name })}
            </p>
          </>
        )
      ) : (
        <p className="hakoniwa-invite__status">
          {invite.status === "accepted"
            ? t("hakoniwa.invite.accepted")
            : t("hakoniwa.invite.declined")}
          {acceptedEvent && (
            <button
              type="button"
              className="hakoniwa-button hakoniwa-button--ghost"
              onClick={() => openAdv(acceptedEvent.id)}
            >
              {t("hakoniwa.invite.viewScene")}
            </button>
          )}
        </p>
      )}
    </section>
  );
}
