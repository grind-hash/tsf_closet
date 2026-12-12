"""NanoGPT の利用状況と、従量課金に換算した参考額の台帳。

サブスクリプションの枠内のリクエストは NanoGPT が料金 0 を返すため、既存の料金の
集計(cost_tracker)には載らない。ここでは生成のたびにトークン数・枚数へ単価を掛けた
参考額を積み、利用状況の API(/api/nanogpt/usage)でまとめて返す。
台帳はプロセスの中だけに持つ。画面は boot_id を見て、起動し直しをまたいで合計を続ける。
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

from ..consts.nanogpt import (
    NANOGPT_CATALOG_MAX_AGE_SECONDS,
    NANOGPT_IMAGE_MODELS,
    NANOGPT_TEXT_MODELS,
    NANOGPT_USAGE_MAX_AGE_SECONDS,
    NANOGPT_USAGE_MIN_INTERVAL_SECONDS,
    find_image_model,
    find_text_model,
)
from .nanogpt_config import nanogpt_configured

logger = logging.getLogger(__name__)

_SUBSCRIPTION_ONLY = "subscription_only"


@dataclass
class _Ledger:
    boot_id: str
    # 従量課金に換算した参考額(USD)
    reference_usd: float = 0.0
    # NanoGPT が実際に請求した額(USD)。サブスクリプションの枠内は 0
    charged_usd: float = 0.0
    text_requests: int = 0
    images: int = 0
    # サブスクリプションの枠の数え方での入力トークン(モデルごとの倍率を掛けた数)
    weighted_input_tokens: int = 0
    # 生成のたびに増える。利用状況を読み直すかの判断に使う
    revision: int = 0


_ledger = _Ledger(boot_id=uuid.uuid4().hex)

# モデル一覧から読んだ単価と倍率(読めていないモデルは定数の値を使う)
_text_catalog: dict[str, tuple[float, float, int]] = {}
_image_catalog: dict[str, float] = {}
_catalog_at: float | None = None

# 直近に NanoGPT から読んだ利用状況(整形済み)
_snapshot: dict[str, Any] | None = None
_snapshot_at = 0.0
_snapshot_revision = -1
# 直近に読んだ時点の台帳の値。読み直すまでの生成ぶんを、手元で枠から引くために使う
_snapshot_images = 0
_snapshot_weighted_tokens = 0
# 直近の問い合わせが失敗したときの種類。次に読めるまで残し、前回の値を返すときにも付ける
_last_error: str | None = None


def reset_state() -> None:
    """台帳と読み込み済みの値を捨てる(テスト用)。"""
    global _ledger, _catalog_at, _snapshot, _snapshot_at, _snapshot_revision
    global _snapshot_images, _snapshot_weighted_tokens, _last_error
    _ledger = _Ledger(boot_id=uuid.uuid4().hex)
    _text_catalog.clear()
    _image_catalog.clear()
    _catalog_at = None
    _snapshot = None
    _snapshot_at = 0.0
    _snapshot_revision = -1
    _snapshot_images = 0
    _snapshot_weighted_tokens = 0
    _last_error = None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def text_pricing(model_id: str) -> tuple[float, float, int]:
    """文章モデルの (入力の単価, 出力の単価, 入力トークンの倍率)。単価は USD / 100 万トークン。"""
    cached = _text_catalog.get(model_id)
    if cached is not None:
        return cached
    model = find_text_model(model_id)
    if model is not None:
        return model.prompt_usd, model.completion_usd, model.input_multiplier
    return 0.0, 0.0, 1


def image_pricing(model_id: str) -> float:
    """画像モデルの単価(USD / 枚)。"""
    cached = _image_catalog.get(model_id)
    if cached is not None:
        return cached
    model = find_image_model(model_id)
    return model.usd_per_image if model is not None else 0.0


def record_text(
    model_id: str,
    prompt_tokens: int,
    completion_tokens: int,
    charged_usd: float | None,
) -> None:
    """文章の生成 1 回を台帳に積む。"""
    prompt_usd, completion_usd, multiplier = text_pricing(model_id)
    _ledger.reference_usd += (
        max(0, prompt_tokens) * prompt_usd + max(0, completion_tokens) * completion_usd
    ) / 1_000_000
    _ledger.weighted_input_tokens += max(0, prompt_tokens) * multiplier
    _ledger.charged_usd += max(0.0, float(charged_usd or 0.0))
    _ledger.text_requests += 1
    _ledger.revision += 1


def record_image(model_id: str, count: int, charged_usd: float | None) -> None:
    """画像の生成を台帳に積む。"""
    _ledger.reference_usd += max(0, count) * image_pricing(model_id)
    _ledger.charged_usd += max(0.0, float(charged_usd or 0.0))
    _ledger.images += max(0, count)
    _ledger.revision += 1


def ledger_snapshot() -> dict[str, Any]:
    data = asdict(_ledger)
    data.pop("revision")
    data.pop("weighted_input_tokens")
    return data


def apply_text_catalog(items: list[dict[str, Any]]) -> None:
    """モデル一覧(/api/v1/models?detailed=true の data)から単価と倍率を読む。"""
    for item in items:
        if not isinstance(item, dict) or find_text_model(item.get("id")) is None:
            continue
        pricing = item.get("pricing") if isinstance(item.get("pricing"), dict) else {}
        prompt = _number(pricing.get("prompt"))
        completion = _number(pricing.get("completion"))
        if prompt is None or completion is None:
            continue
        subscription = item.get("subscription")
        multiplier = (
            _number(subscription.get("inputTokenMultiplier"))
            if isinstance(subscription, dict)
            else None
        )
        fallback = text_pricing(str(item["id"]))[2]
        _text_catalog[str(item["id"])] = (
            prompt,
            completion,
            int(multiplier) if multiplier and multiplier >= 1 else fallback,
        )


def apply_image_catalog(items: list[dict[str, Any]]) -> None:
    """画像モデルの一覧から単価(いちばん高い解像度の値)を読む。"""
    for item in items:
        if not isinstance(item, dict) or find_image_model(item.get("id")) is None:
            continue
        pricing = item.get("pricing") if isinstance(item.get("pricing"), dict) else {}
        per_image = pricing.get("per_image")
        if not isinstance(per_image, dict):
            continue
        prices = [price for price in map(_number, per_image.values()) if price]
        if prices:
            _image_catalog[str(item["id"])] = max(prices)


async def refresh_catalog(*, force: bool = False) -> bool:
    """単価と倍率を NanoGPT のモデル一覧から読み直す。読めたら True。

    読めないときは前に読んだ値(無ければ定数)を使い続ける。
    """
    global _catalog_at
    if not nanogpt_configured():
        return False
    now = time.monotonic()
    fresh = (
        _catalog_at is not None and now - _catalog_at < NANOGPT_CATALOG_MAX_AGE_SECONDS
    )
    if fresh and not force:
        return True
    from . import nanogpt_client

    # 失敗しても短い間隔で繰り返さない
    _catalog_at = now
    try:
        apply_text_catalog(await nanogpt_client.fetch_text_catalog())
        apply_image_catalog(await nanogpt_client.fetch_image_catalog())
    except nanogpt_client.NanoGPTError as exc:
        logger.warning("NanoGPT catalog fetch failed: %s (%s)", exc.kind, exc)
        return False
    return True


def text_model_entries() -> list[dict[str, Any]]:
    """設定画面に出す文章モデルの一覧。"""
    entries = []
    for model in NANOGPT_TEXT_MODELS:
        prompt_usd, completion_usd, multiplier = text_pricing(model.id)
        entries.append(
            {
                "id": model.id,
                "label": model.label,
                "input_multiplier": multiplier,
                "vision": model.vision,
                "prompt_usd": prompt_usd,
                "completion_usd": completion_usd,
            }
        )
    return entries


def image_model_entries() -> list[dict[str, Any]]:
    """設定画面に出す画像モデルの一覧。"""
    return [
        {
            "id": model.id,
            "label": model.label,
            "usd_per_image": image_pricing(model.id),
            "edit": model.edit,
        }
        for model in NANOGPT_IMAGE_MODELS
    ]


def _quota(raw: object, limit: object) -> dict[str, Any] | None:
    """枠 1 つ分(使用量・上限・残り・リセット時刻)。読めないときは None。"""
    if not isinstance(raw, dict):
        return None
    used = _number(raw.get("used"))
    remaining = _number(raw.get("remaining"))
    limit_value = _number(limit)
    if limit_value is None and used is not None and remaining is not None:
        limit_value = used + remaining
    reset_at = _number(raw.get("resetAt"))
    return {
        "used": int(used) if used is not None else None,
        "limit": int(limit_value) if limit_value is not None else None,
        "remaining": int(remaining) if remaining is not None else None,
        # エポックからのミリ秒
        "reset_at": int(reset_at) if reset_at is not None else None,
    }


def normalize_usage(payload: object) -> dict[str, Any]:
    """NanoGPT の利用状況(/api/subscription/v1/usage)を画面向けの形にする。"""
    data = payload if isinstance(payload, dict) else {}
    limits = data.get("limits") if isinstance(data.get("limits"), dict) else {}
    routing = data.get("routing") if isinstance(data.get("routing"), dict) else {}
    billing_mode = routing.get("billingMode")
    weekly = _quota(data.get("weeklyInputTokens"), limits.get("weeklyInputTokens"))
    images = _quota(data.get("dailyImages"), limits.get("dailyImages"))
    return {
        "active": bool(data.get("active")),
        "state": str(data["state"]) if data.get("state") else None,
        "weekly_input_tokens": weekly,
        "daily_images": images,
        "billing_mode": str(billing_mode) if billing_mode else None,
        "subscription_only": (
            billing_mode == _SUBSCRIPTION_ONLY if billing_mode else None
        ),
        # 数えられなかった枠がある(NanoGPT 側の一時的な不調)
        "degraded": bool(data.get("degraded")) or weekly is None or images is None,
    }


def _empty_usage() -> dict[str, Any]:
    return {
        "active": False,
        "state": None,
        "weekly_input_tokens": None,
        "daily_images": None,
        "billing_mode": None,
        "subscription_only": None,
        "degraded": False,
    }


def _reset_passed(snapshot: dict[str, Any] | None) -> bool:
    """前回の値を読んだあとに、枠のリセットの時刻を過ぎたか。

    過ぎていれば枠が戻っているので読み直す。読んだ時点ですでに過ぎていた時刻は
    数えない(古い時刻を返され続けても、問い合わせを繰り返さない)。
    """
    if snapshot is None:
        return False
    fetched_at = snapshot.get("fetched_at")
    if not isinstance(fetched_at, (int, float)):
        return False
    now_ms = time.time() * 1000
    for key in ("weekly_input_tokens", "daily_images"):
        quota = snapshot.get(key)
        reset_at = quota.get("reset_at") if isinstance(quota, dict) else None
        if (
            isinstance(reset_at, (int, float))
            and fetched_at * 1000 < reset_at <= now_ms
        ):
            return True
    return False


def _spend(quota: object, spent: int) -> object:
    """枠から、読み直すまでに手元で数えた使用量を引いた写しを返す。"""
    if not isinstance(quota, dict) or spent <= 0:
        return quota
    adjusted = dict(quota)
    used, limit, remaining = (
        adjusted.get(key) for key in ("used", "limit", "remaining")
    )
    if used is not None:
        adjusted["used"] = used + spent if limit is None else min(limit, used + spent)
    if remaining is not None:
        adjusted["remaining"] = max(0, remaining - spent)
    return adjusted


def _with_pending_spend(snapshot: dict[str, Any]) -> dict[str, Any]:
    """前回の値に、そのあとの生成ぶんを足した利用状況。

    NanoGPT へは最短の間隔を空けて問い合わせるので、そのあいだも画面の残りと
    「枠を使い切ったら止める」判定が生成に追いつくようにする。
    """
    images = _ledger.images - _snapshot_images
    tokens = _ledger.weighted_input_tokens - _snapshot_weighted_tokens
    if images <= 0 and tokens <= 0:
        return snapshot
    return {
        **snapshot,
        "daily_images": _spend(snapshot.get("daily_images"), images),
        "weekly_input_tokens": _spend(snapshot.get("weekly_input_tokens"), tokens),
    }


async def get_usage(*, force: bool = False) -> dict[str, Any]:
    """利用状況と台帳を返す。

    NanoGPT へ問い合わせ直すのは、前回のあとに生成があったとき・枠のリセットの時刻を
    過ぎたとき・force のとき(いずれも最短の間隔は空ける)と、前回から時間が経ったとき。
    問い合わせに失敗したら前回の値を返し、error に失敗の種類を入れる。error は次に
    読めるまで残す(間隔を空けるあいだに前回の値を返すときも、新しい値として扱わせない)。
    """
    global _snapshot, _snapshot_at, _snapshot_revision
    global _snapshot_images, _snapshot_weighted_tokens, _last_error
    if not nanogpt_configured():
        return {
            **_empty_usage(),
            "configured": False,
            "fetched_at": None,
            "error": None,
            "ledger": ledger_snapshot(),
        }

    now = time.monotonic()
    age = now - _snapshot_at
    stale = (
        _snapshot is None
        or age >= NANOGPT_USAGE_MAX_AGE_SECONDS
        or (
            (
                force
                or _snapshot_revision != _ledger.revision
                or _reset_passed(_snapshot)
            )
            and age >= NANOGPT_USAGE_MIN_INTERVAL_SECONDS
        )
    )
    if stale:
        from . import nanogpt_client

        revision = _ledger.revision
        images = _ledger.images
        weighted_tokens = _ledger.weighted_input_tokens
        try:
            payload = await nanogpt_client.fetch_usage()
        except nanogpt_client.NanoGPTError as exc:
            logger.warning("NanoGPT usage fetch failed: %s (%s)", exc.kind, exc)
            _last_error = exc.kind
            if _snapshot is not None:
                # 失敗を短い間隔で繰り返さない
                _snapshot_at = now
        else:
            _snapshot = {**normalize_usage(payload), "fetched_at": time.time()}
            _snapshot_at = now
            _snapshot_revision = revision
            _snapshot_images = images
            _snapshot_weighted_tokens = weighted_tokens
            _last_error = None

    base = (
        _with_pending_spend(_snapshot)
        if _snapshot is not None
        else {**_empty_usage(), "fetched_at": None}
    )
    return {
        **base,
        "configured": True,
        "error": _last_error,
        "ledger": ledger_snapshot(),
    }


def image_quota_exhausted(usage: dict[str, Any]) -> bool:
    """今日の画像の枠を使い切っていて、従量課金にもあふれない設定か。

    枠が読めないとき・サブスクリプション専用のキーか分からないときは止めない
    (NanoGPT 側の判断に任せる)。
    """
    images = usage.get("daily_images")
    if not usage.get("subscription_only") or not isinstance(images, dict):
        return False
    remaining = images.get("remaining")
    return remaining is not None and remaining <= 0
