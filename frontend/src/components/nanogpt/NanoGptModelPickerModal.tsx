/**
 * NanoGPT のモデルを一覧の全件から探して選ぶ画面と、それを開くボタン。
 * 設定画面「NanoGPT」と通常プレイの右パネルの、モデルの選択欄の下に置く。
 * 選んだモデルは選択欄と同じ設定に保存し、選択欄の「自分で選んだモデル」に残る。
 */
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type {
  NanogptCatalogImageModel,
  NanogptCatalogKind,
  NanogptCatalogTextModel,
} from "../../apis/nanogpt";
import { useSettings } from "../../contexts/SettingsContext";
import { useNanogptCatalog } from "../../hooks/useNanogptCatalog";
import type { NanogptSettingsData } from "../../hooks/useNanogptSettings";
import {
  formatNanogptResetTime,
  formatNanogptUnitUsd,
  nanogptHasNoAllowance,
} from "../../utils/nanogptUsage";
import {
  NANOGPT_REASON_LABELS,
  nanogptSaveErrorText,
} from "./nanogptModelReasons";
import "./NanoGptModelPickerModal.css";

type Row = NanogptCatalogTextModel | NanogptCatalogImageModel;
type FilterId = "all" | "verified" | "included" | "selectable";
type SortId = "name" | "price";

/** 一度に描く行の数(一覧は数百件ある) */
const PAGE_SIZE = 100;

const FILTER_LABELS = {
  all: "settings.nanogpt.picker.filterAll",
  verified: "settings.nanogpt.picker.filterVerified",
  included: "settings.nanogpt.picker.filterIncluded",
  selectable: "settings.nanogpt.picker.filterSelectable",
} as const;

// 開き直したときに戻す絞り込みと並び順(種類ごと)。ページを読み込み直すまで覚える
const remembered: Record<
  NanogptCatalogKind,
  { filter: FilterId | null; sort: SortId }
> = {
  text: { filter: null, sort: "name" },
  image: { filter: null, sort: "name" },
};

function isTextRow(row: Row): row is NanogptCatalogTextModel {
  return "prompt_usd" in row;
}

function matchesFilter(row: Row, filter: FilterId): boolean {
  if (filter === "verified") return row.verified !== false;
  if (filter === "included") return row.included;
  if (filter === "selectable") return row.selectable;
  return true;
}

/** 単価の安い順に並べる値。単価を読み取れない行は末尾へ送る */
function priceKey(row: Row): [number, number] {
  if (row.reason === "price") return [Number.POSITIVE_INFINITY, 0];
  return isTextRow(row)
    ? [row.prompt_usd, row.completion_usd]
    : [row.usd_per_image, 0];
}

function compareRows(a: Row, b: Row, sort: SortId): number {
  if (sort === "price") {
    const [a1, a2] = priceKey(a);
    const [b1, b2] = priceKey(b);
    if (a1 !== b1) return a1 - b1;
    if (a2 !== b2) return a2 - b2;
  }
  return a.label.localeCompare(b.label, undefined, { sensitivity: "base" });
}

interface NanoGptModelPickerModalProps {
  kind: NanogptCatalogKind;
  open: boolean;
  onClose: () => void;
  /** 選択欄と同じ、モデルの選択と保存 */
  data: NanogptSettingsData;
}

export function NanoGptModelPickerModal({
  kind,
  open,
  onClose,
  data,
}: NanoGptModelPickerModalProps) {
  const { t } = useTranslation();
  const { nanogpt } = useSettings();
  const titleId = useId();
  const { catalog, loading, failed, reload } = useNanogptCatalog(kind, open);
  const searchRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterId>(
    () => remembered[kind].filter ?? (kind === "image" ? "selectable" : "all"),
  );
  const [sort, setSort] = useState<SortId>(() => remembered[kind].sort);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [choosing, setChoosing] = useState<string | null>(null);
  const [chooseFailed, setChooseFailed] = useState(false);

  // 従量課金専用のキーでは、文章はどのモデルでも残高から支払う(入力トークンの枠を使わない)
  const paygOnly = nanogpt?.usage?.payg_only === true;
  // どのモデルを選んでも残高から支払うか。画像は、サブスクリプションが有効なら対象のモデルで枠を使う
  const allFromBalance =
    kind === "text" ? paygOnly : nanogptHasNoAllowance(nanogpt?.usage ?? null);
  const subscriptionOnly = nanogpt?.usage?.subscription_only === true;
  const selectedId = kind === "text" ? data.textModel : data.imageModel;
  const defaultId =
    kind === "text"
      ? data.models?.default_text_model
      : data.models?.default_image_model;

  const rows: Row[] = useMemo(
    () =>
      kind === "text"
        ? (catalog?.text_models ?? [])
        : (catalog?.image_models ?? []),
    [catalog, kind],
  );

  // 開くたびに、検索の語と前の失敗の表示を消して、検索欄から打てるようにする
  useEffect(() => {
    if (!open) return;
    setQuery("");
    setVisibleCount(PAGE_SIZE);
    setChooseFailed(false);
    searchRef.current?.focus();
  }, [open]);

  const filters = useMemo<FilterId[]>(() => {
    if (kind === "image") return ["all", "verified", "selectable"];
    return paygOnly ? ["all", "verified"] : ["all", "verified", "included"];
  }, [kind, paygOnly]);
  // キーの種類が分かって絞り込みの候補が減ったら、無くなった絞り込みを外す
  const activeFilter = filters.includes(filter) ? filter : "all";

  const searched = useMemo(() => {
    const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (terms.length === 0) return rows;
    return rows.filter((row) => {
      const haystack = `${row.label} ${row.id}`.toLowerCase();
      return terms.every((term) => haystack.includes(term));
    });
  }, [rows, query]);

  const listed = useMemo(
    () =>
      searched
        .filter((row) => matchesFilter(row, activeFilter))
        .sort((a, b) => compareRows(a, b, sort)),
    [searched, activeFilter, sort],
  );

  if (!open) return null;

  const current = rows.find((row) => row.id === selectedId) ?? null;
  const busy =
    choosing !== null || data.saving !== null || data.removing !== null;
  const saveError =
    chooseFailed && data.saveError?.kind === kind ? data.saveError : null;

  const changeFilter = (next: FilterId) => {
    remembered[kind].filter = next;
    setFilter(next);
    setVisibleCount(PAGE_SIZE);
  };

  const changeSort = (next: SortId) => {
    remembered[kind].sort = next;
    setSort(next);
    setVisibleCount(PAGE_SIZE);
  };

  const choose = async (row: Row) => {
    if (!row.selectable || busy) return;
    if (row.id === selectedId) {
      onClose();
      return;
    }
    setChoosing(row.id);
    setChooseFailed(false);
    const saved = await (kind === "text"
      ? data.selectTextModel(row.id)
      : data.selectImageModel(row.id));
    setChoosing(null);
    if (saved) onClose();
    else setChooseFailed(true);
  };

  const priceText = (row: Row) => {
    if (row.reason === "price") return "";
    return isTextRow(row)
      ? t("settings.nanogpt.picker.textPrice", {
          prompt: formatNanogptUnitUsd(row.prompt_usd),
          completion: formatNanogptUnitUsd(row.completion_usd),
        })
      : t("settings.nanogpt.picker.imagePrice", {
          amount: formatNanogptUnitUsd(row.usd_per_image),
        });
  };

  const badges = (row: Row) => {
    const verified = row.verified !== false;
    return [
      {
        key: "verified",
        tone: verified ? "verified" : "unverified",
        text: t(
          verified
            ? "settings.nanogpt.picker.verified"
            : "settings.nanogpt.picker.unverified",
        ),
      },
      row.id === defaultId
        ? {
            key: "default",
            tone: "plain",
            text: t("settings.nanogpt.picker.defaultModel"),
          }
        : null,
      !paygOnly && isTextRow(row) && row.input_multiplier > 1
        ? {
            key: "multiplier",
            tone: "plain",
            text: t("settings.nanogpt.picker.inputMultiplier", {
              multiplier: row.input_multiplier,
            }),
          }
        : null,
      !isTextRow(row) && row.edit
        ? {
            key: "edit",
            tone: "plain",
            text: t("settings.nanogpt.picker.edit"),
          }
        : null,
      // 残高からも支払えるキーでは、対象外のモデルも選べる(料金がかかる)
      !allFromBalance && !subscriptionOnly && !row.included
        ? {
            key: "balance",
            tone: "warning",
            text: t("settings.nanogpt.picker.paidFromBalance"),
          }
        : null,
    ].filter((badge) => badge !== null);
  };

  const rowBody = (row: Row) => (
    <>
      <span className="nanogpt-picker__row-main">
        <span className="nanogpt-picker__row-name">{row.label}</span>
        <span className="nanogpt-picker__row-id">{row.id}</span>
        {row.reason && (
          <span className="nanogpt-picker__row-reason">
            {t(NANOGPT_REASON_LABELS[row.reason])}
          </span>
        )}
      </span>
      <span className="nanogpt-picker__row-price">{priceText(row)}</span>
      <span className="nanogpt-picker__row-badges">
        {badges(row).map((badge) => (
          <span
            key={badge.key}
            className={`nanogpt-picker__badge nanogpt-picker__badge--${badge.tone}`}
          >
            {badge.text}
          </span>
        ))}
      </span>
    </>
  );

  const fetchedTime =
    catalog?.fetched_at != null
      ? formatNanogptResetTime(catalog.fetched_at * 1000)
      : null;
  // 一覧を NanoGPT から読めなかった(このアプリのバックエンドから受け取れなかったときも含む)
  const listFailed = failed || catalog?.failed === true;
  const shown = listed.slice(0, visibleCount);

  return (
    <div
      className="nanogpt-picker-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      onClick={onClose}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.stopPropagation();
          onClose();
        }
      }}
      data-testid={`nanogpt-picker-${kind}`}
    >
      <div
        className="nanogpt-picker"
        role="document"
        onClick={(event) => event.stopPropagation()}
        onKeyDown={() => {}}
      >
        <header className="nanogpt-picker__header">
          <h3 id={titleId} className="nanogpt-picker__title">
            {t(
              kind === "text"
                ? "settings.nanogpt.picker.textTitle"
                : "settings.nanogpt.picker.imageTitle",
            )}
          </h3>
          <button
            type="button"
            className="nanogpt-picker__close"
            onClick={onClose}
            aria-label={t("settings.nanogpt.picker.close")}
            title={t("settings.nanogpt.picker.close")}
          >
            ✕
          </button>
        </header>

        <div className="nanogpt-picker__controls">
          <input
            ref={searchRef}
            type="search"
            className="nanogpt-picker__search"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setVisibleCount(PAGE_SIZE);
            }}
            placeholder={t("settings.nanogpt.picker.search")}
            aria-label={t("settings.nanogpt.picker.search")}
            data-testid="nanogpt-picker-search"
          />
          <select
            className="nanogpt-picker__sort"
            value={sort}
            onChange={(event) => changeSort(event.target.value as SortId)}
            aria-label={t("settings.nanogpt.picker.sort")}
            data-testid="nanogpt-picker-sort"
          >
            <option value="name">
              {t("settings.nanogpt.picker.sortName")}
            </option>
            <option value="price">
              {t(
                kind === "text"
                  ? "settings.nanogpt.picker.sortPriceText"
                  : "settings.nanogpt.picker.sortPriceImage",
              )}
            </option>
          </select>
        </div>

        <div
          className="nanogpt-picker__chips"
          role="group"
          aria-label={t("settings.nanogpt.picker.filter")}
        >
          {filters.map((id) => (
            <button
              key={id}
              type="button"
              className={`nanogpt-picker__chip${id === activeFilter ? " is-active" : ""}`}
              aria-pressed={id === activeFilter}
              onClick={() => changeFilter(id)}
              data-testid={`nanogpt-picker-filter-${id}`}
            >
              {t("settings.nanogpt.picker.chip", {
                label: t(FILTER_LABELS[id]),
                count: searched.filter((row) => matchesFilter(row, id)).length,
              })}
            </button>
          ))}
        </div>

        <p className="nanogpt-picker__note">
          {[
            t("settings.nanogpt.picker.noteUnverified"),
            kind === "text"
              ? t("settings.nanogpt.picker.noteTextPrice")
              : t("settings.nanogpt.picker.noteImage"),
            allFromBalance ? "" : t("settings.nanogpt.picker.noteSubscription"),
          ]
            .filter(Boolean)
            .join(" ")}
        </p>

        {current && (
          <div
            className="nanogpt-picker__current"
            data-testid="nanogpt-picker-current"
          >
            <span className="nanogpt-picker__current-label">
              {t("settings.nanogpt.picker.current")}
            </span>
            <div className="nanogpt-picker__row nanogpt-picker__row--static">
              {rowBody(current)}
            </div>
          </div>
        )}

        <div className="nanogpt-picker__list-wrap">
          {loading && rows.length === 0 ? (
            <p className="nanogpt-picker__status" role="status">
              <span className="nanogpt-picker__spinner" aria-hidden="true" />
              {t("settings.nanogpt.picker.loading")}
            </p>
          ) : listed.length === 0 ? (
            <p className="nanogpt-picker__status">
              {t("settings.nanogpt.picker.empty")}
            </p>
          ) : (
            <ul
              className="nanogpt-picker__list"
              data-testid="nanogpt-picker-list"
            >
              {shown.map((row) => (
                <li key={row.id}>
                  <button
                    type="button"
                    className={`nanogpt-picker__row${row.id === selectedId ? " is-selected" : ""}`}
                    onClick={() => void choose(row)}
                    disabled={!row.selectable || busy}
                    aria-current={row.id === selectedId ? "true" : undefined}
                    aria-busy={choosing === row.id}
                    data-testid={`nanogpt-picker-row-${row.id}`}
                  >
                    {rowBody(row)}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {listed.length > shown.length && (
            <button
              type="button"
              className="nanogpt-picker__more"
              onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}
              data-testid="nanogpt-picker-more"
            >
              {t("settings.nanogpt.picker.more", {
                count: listed.length - shown.length,
              })}
            </button>
          )}
        </div>

        <footer className="nanogpt-picker__footer">
          <div className="nanogpt-picker__footer-text">
            {saveError && (
              <p className="nanogpt-picker__error" role="alert">
                {nanogptSaveErrorText(
                  t,
                  saveError,
                  rows.find((row) => row.id === saveError.id)?.label ??
                    saveError.id,
                )}
              </p>
            )}
            {listFailed ? (
              <p className="nanogpt-picker__error" role="alert">
                {fetchedTime
                  ? t("settings.nanogpt.picker.stale", { time: fetchedTime })
                  : t("settings.nanogpt.picker.loadFailed")}
              </p>
            ) : (
              fetchedTime && (
                <p className="nanogpt-picker__fetched">
                  {t("settings.nanogpt.picker.fetchedAt", {
                    time: fetchedTime,
                  })}
                </p>
              )
            )}
          </div>
          <button
            type="button"
            className="nanogpt-picker__reload"
            onClick={reload}
            disabled={loading}
            aria-busy={loading}
            data-testid="nanogpt-picker-reload"
          >
            {loading && (
              <span className="nanogpt-picker__spinner" aria-hidden="true" />
            )}
            {t(
              loading
                ? "settings.nanogpt.picker.reloading"
                : "settings.nanogpt.picker.reload",
            )}
          </button>
        </footer>
      </div>
    </div>
  );
}

interface NanoGptModelPickerProps {
  kind: NanogptCatalogKind;
  data: NanogptSettingsData;
  /** ボタンの見た目(置く場所が決める) */
  buttonClassName: string;
  testId: string;
}

/**
 * 「ほかのモデルを探す」ボタンと、押すと開く画面。
 * 一覧の取得は API キーを使うので、キーが未設定・利用の同意の前は押せない。
 */
export default function NanoGptModelPicker({
  kind,
  data,
  buttonClassName,
  testId,
}: NanoGptModelPickerProps) {
  const { t } = useTranslation();
  const { state, nanogpt } = useSettings();
  const [open, setOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const available = state.nanogptConfigured && nanogpt?.consentGiven === true;

  const close = () => {
    setOpen(false);
    buttonRef.current?.focus();
  };

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className={buttonClassName}
        onClick={() => setOpen(true)}
        disabled={!available}
        title={
          available ? undefined : t("settings.nanogpt.picker.openUnavailable")
        }
        aria-haspopup="dialog"
        data-testid={testId}
      >
        {t("settings.nanogpt.picker.open")}
      </button>
      <NanoGptModelPickerModal
        kind={kind}
        open={open}
        onClose={close}
        data={data}
      />
    </>
  );
}
