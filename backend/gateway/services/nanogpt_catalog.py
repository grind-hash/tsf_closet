"""NanoGPT のモデル一覧の全件(モデルを探す画面と、選んだモデルの控えづくりに使う)。

NanoGPT から読んだ一覧を、画面と保存に要る値だけに縮めて持つ。取得は nanogpt_usage が行い、
ここは受け取った一覧の解釈と保持だけをする(通信しない)。

一覧の形は実機(2026-12-13)で確かめた:
- 文章(/api/v1/models?detailed=true): pricing.prompt / completion は USD / 100 万トークン。
  subscription.included と inputTokenMultiplier、capabilities.reasoning が載る
- 文章の対象外(/api/paid/v1/models?detailed=true): subscription の項目は無い
- 画像(/api/v1/image-models): supported_parameters.resolutions は "1024x1536" "1024*1536"
  のほか "auto" "2k" "16:9" などが混ざる。pricing.per_image は大きさごとの単価で、
  resolutions と区切り文字が違うことがある。seed を受けるかはほとんど載っていない
- 画像のうち、resolutions が "1k" "2k" "auto" のような段階で、縦横比を
  supported_parameters.aspect_ratio("2:3" など)に持つモデルは、size に段階、aspect_ratio に
  縦横比を送ると、その比の絵が返る(nano-banana-3 に "1k" と "2:3" を送り 832x1248)
"""

from __future__ import annotations

import re
import time
from collections.abc import Set
from dataclasses import dataclass
from typing import Any

from ..consts.nanogpt import (
    NANOGPT_MODEL_MAX_LENGTH,
    NANOGPT_SIZE_PRESETS,
    NANOGPT_UNVERIFIED_ASPECT,
    NANOGPT_UNVERIFIED_MAX_PIXELS,
    NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS,
    NANOGPT_UNVERIFIED_MAX_SIDE,
    NANOGPT_UNVERIFIED_MAX_TIER,
    NanoGPTImageModel,
    NanoGPTTextModel,
)

# 選べない理由
UNSUPPORTED_PRICE = "price"  # 単価を読み取れない
UNSUPPORTED_SIZES = "sizes"  # 縦長・横長・正方形の大きさを読み取れない
UNSUPPORTED_NEEDS_IMAGE = "needs_image"  # 絵の入力が要る(描き変え・拡大だけのモデル)
UNSUPPORTED_VECTOR = "vector"  # ベクター画像を返す

_SIZE_PATTERN = re.compile(r"^\s*(\d{2,5})\s*[x*×]\s*(\d{2,5})\s*$", re.IGNORECASE)
# 大きさの段階("1k" "1.5k" "2K")と、縦横比("2:3")
_TIER_PATTERN = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*k\s*$", re.IGNORECASE)
_RATIO_PATTERN = re.compile(r"^\s*(\d{1,3})\s*:\s*(\d{1,3})\s*$")
_AUTO_TIER = "auto"
_EDIT_NAME_PATTERN = re.compile(r"\bedit\b", re.IGNORECASE)
_TEXT_TO_IMAGE_TAGS = frozenset({"text-to-image"})
_VECTOR_TAGS = frozenset({"text-to-vector", "svg"})
_IMAGE_INPUT_TAGS = frozenset(
    {"image-edit", "image-to-image", "inpaint", "inpainting", "upscale"}
)

Size = tuple[int, int, str]


@dataclass(frozen=True)
class CatalogTextModel:
    id: str
    label: str
    # 従量課金の単価(USD / 100 万トークン)
    prompt_usd: float
    completion_usd: float
    # サブスクリプションの入力トークンの数え方
    input_multiplier: int
    # サブスクリプションの対象か
    included: bool
    # 一覧の上で、思考するモデルか
    reasoning: bool
    # 選べない理由(UNSUPPORTED_*)。選べるなら None
    unsupported: str | None = None


@dataclass(frozen=True)
class CatalogImageModel:
    id: str
    label: str
    # 従量課金の単価(USD / 枚)。選んだ 3 つの大きさのうち、いちばん高い値
    usd_per_image: float
    # サブスクリプションの対象か
    included: bool
    max_prompt_chars: int
    # プリセット名 -> API へ送る size。読み取れなければ None
    sizes: dict[str, str] | None
    # 選べない理由(UNSUPPORTED_*)。選べるなら None
    unsupported: str | None = None
    # プリセット名 -> API へ送る aspect_ratio。大きさを段階と縦横比で決めるモデルだけが持つ
    aspect_ratios: dict[str, str] | None = None


_text: dict[str, CatalogTextModel] = {}
_image: dict[str, CatalogImageModel] = {}
# 一覧を読めた時刻(エポック秒)。まだ読めていなければ None
_fetched_at: float | None = None


def reset_state() -> None:
    """読み込み済みの一覧を捨てる(テスト用)。"""
    global _fetched_at
    _text.clear()
    _image.clear()
    _fetched_at = None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _model_id(item: object) -> str:
    if not isinstance(item, dict):
        return ""
    text = str(item.get("id") or "").strip()
    return text if 0 < len(text) <= NANOGPT_MODEL_MAX_LENGTH else ""


def _label(item: dict[str, Any], model_id: str) -> str:
    return str(item.get("name") or "").strip() or model_id


def _section(item: dict[str, Any], key: str) -> dict[str, Any]:
    value = item.get(key)
    return value if isinstance(value, dict) else {}


def _text_model(item: dict[str, Any], model_id: str, *, paid: bool) -> CatalogTextModel:
    pricing = _section(item, "pricing")
    prompt = _number(pricing.get("prompt"))
    completion = _number(pricing.get("completion"))
    priced = prompt is not None and completion is not None
    subscription = _section(item, "subscription")
    included = subscription.get("included")
    multiplier = _number(subscription.get("inputTokenMultiplier"))
    return CatalogTextModel(
        id=model_id,
        label=_label(item, model_id),
        prompt_usd=max(0.0, prompt or 0.0) if priced else 0.0,
        completion_usd=max(0.0, completion or 0.0) if priced else 0.0,
        input_multiplier=int(multiplier) if multiplier and multiplier >= 1 else 1,
        # 対象外の一覧には subscription の項目が無い
        included=bool(included) if isinstance(included, bool) else not paid,
        reasoning=bool(_section(item, "capabilities").get("reasoning")),
        unsupported=None if priced else UNSUPPORTED_PRICE,
    )


def listed_ids(items: list[dict[str, Any]]) -> frozenset[str]:
    """一覧に載っているモデルの ID。"""
    return frozenset(model_id for item in items if (model_id := _model_id(item)))


def included_text_ids(items: list[dict[str, Any]]) -> frozenset[str]:
    """文章モデルの一覧(/api/v1/models)のうち、サブスクリプションの対象の ID。"""
    return frozenset(
        model_id
        for item in items
        if (model_id := _model_id(item))
        and _text_model(item, model_id, paid=False).included
    )


def parse_text_models(
    items: list[dict[str, Any]], paid_items: list[dict[str, Any]]
) -> dict[str, CatalogTextModel]:
    """文章モデルの一覧を縮める。items に無い ID だけを paid_items(対象外)から足す。"""
    models: dict[str, CatalogTextModel] = {}
    for paid, source in ((False, items), (True, paid_items)):
        for item in source:
            model_id = _model_id(item)
            if not model_id or model_id in models or item.get("available") is False:
                continue
            models[model_id] = _text_model(item, model_id, paid=paid)
    return models


def _parse_size(value: object) -> tuple[int, int] | None:
    if not isinstance(value, str):
        return None
    match = _SIZE_PATTERN.match(value)
    if match is None:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    return (width, height) if width > 0 and height > 0 else None


def _pick_size(pool: list[Size], preset: str) -> str:
    """同じ向きの候補から 1 つ選ぶ。

    長辺が上限以下の候補があれば、比が目標に近いもの、同じなら画素数の上限以下で
    いちばん大きいものを選ぶ。上限以下が無ければ、いちばん小さいものを選ぶ。
    """
    target = 1.0 if preset == "square" else NANOGPT_UNVERIFIED_ASPECT

    def aspect_gap(size: Size) -> float:
        width, height, _ = size
        return round(abs(max(width, height) / min(width, height) - target), 3)

    within = [
        size for size in pool if max(size[0], size[1]) <= NANOGPT_UNVERIFIED_MAX_SIDE
    ]
    if not within:
        return min(pool, key=lambda size: (max(size[0], size[1]), aspect_gap(size)))[2]

    def preference(size: Size) -> tuple[float, int, int]:
        pixels = size[0] * size[1]
        fits = pixels <= NANOGPT_UNVERIFIED_MAX_PIXELS
        return (aspect_gap(size), 0 if fits else 1, -pixels if fits else pixels)

    return min(within, key=preference)[2]


def derive_image_sizes(resolutions: object) -> dict[str, str] | None:
    """一覧の解像度から、3 つのプリセットで送る size を選ぶ。

    "幅x高さ" "幅*高さ" の書き方だけを解釈し、一覧の文字列のまま送る。縦長・横長・
    正方形のどれかが無ければ None。
    """
    if not isinstance(resolutions, list):
        return None
    pools: dict[str, list[Size]] = {preset: [] for preset in NANOGPT_SIZE_PRESETS}
    seen: set[tuple[int, int]] = set()
    for raw in resolutions:
        size = _parse_size(raw)
        if size is None or size in seen:
            continue
        seen.add(size)
        width, height = size
        preset = (
            "square"
            if width == height
            else "portrait"
            if height > width
            else "landscape"
        )
        pools[preset].append((width, height, raw.strip()))
    if not all(pools.values()):
        return None
    return {preset: _pick_size(pool, preset) for preset, pool in pools.items()}


def _pick_tier(resolutions: list[object]) -> str | None:
    """段階で書かれた解像度から、送る段階を選ぶ。

    "1k" のような段階のうち、上限以下でいちばん小さいものを選ぶ。段階が無く "auto" が
    あれば "auto"。どちらも無ければ None。
    """
    tiers: list[tuple[float, str]] = []
    auto: str | None = None
    for raw in resolutions:
        if not isinstance(raw, str):
            continue
        match = _TIER_PATTERN.match(raw)
        if match is not None:
            tiers.append((float(match.group(1)), raw.strip()))
        elif raw.strip().lower() == _AUTO_TIER and auto is None:
            auto = raw.strip()
    allowed = [tier for tier in tiers if 0 < tier[0] <= NANOGPT_UNVERIFIED_MAX_TIER]
    if allowed:
        return min(allowed, key=lambda tier: tier[0])[1]
    # 上限を超える段階しか無いモデルは、"auto" があっても大きな絵になりうるので選ばない
    return auto if not tiers else None


def _pick_ratio(ratios: list[tuple[int, int, str]], preset: str) -> str | None:
    """縦横比の候補から、プリセットの向きで目標の比にいちばん近いものを選ぶ。"""
    if preset == "square":
        pool = [ratio for ratio in ratios if ratio[0] == ratio[1]]
    elif preset == "portrait":
        pool = [ratio for ratio in ratios if ratio[1] > ratio[0]]
    else:
        pool = [ratio for ratio in ratios if ratio[0] > ratio[1]]
    if not pool:
        return None
    target = 1.0 if preset == "square" else NANOGPT_UNVERIFIED_ASPECT

    def gap(ratio: tuple[int, int, str]) -> float:
        width, height, _ = ratio
        return round(abs(max(width, height) / min(width, height) - target), 3)

    return min(pool, key=gap)[2]


def derive_aspect_sizes(
    resolutions: object, aspect_ratios: object
) -> tuple[dict[str, str], dict[str, str]] | None:
    """段階と縦横比で大きさを決めるモデルの、送る size と aspect_ratio を選ぶ。

    返すのは(プリセット名 -> size、プリセット名 -> aspect_ratio)。size はどのプリセットも
    同じ段階。段階を選べないか、縦長・横長・正方形のどれかの比が無ければ None。
    """
    if not isinstance(resolutions, list) or not isinstance(aspect_ratios, list):
        return None
    tier = _pick_tier(resolutions)
    if tier is None:
        return None
    ratios: list[tuple[int, int, str]] = []
    for raw in aspect_ratios:
        match = _RATIO_PATTERN.match(raw) if isinstance(raw, str) else None
        if match is None:
            continue
        width, height = int(match.group(1)), int(match.group(2))
        if width > 0 and height > 0:
            ratios.append((width, height, raw.strip()))
    chosen = {preset: _pick_ratio(ratios, preset) for preset in NANOGPT_SIZE_PRESETS}
    if not all(chosen.values()):
        return None
    return (
        {preset: tier for preset in NANOGPT_SIZE_PRESETS},
        {preset: str(ratio) for preset, ratio in chosen.items()},
    )


def image_price(per_image: object, sizes: dict[str, str] | None) -> float:
    """選んだ大きさの単価のうち、いちばん高い値。大きさごとに引けなければ一覧の最大。"""
    if not isinstance(per_image, dict):
        return 0.0
    by_size: dict[tuple[int, int], float] = {}
    # 段階("1k" など)で書かれた単価は、小文字にした名前で引く
    by_name: dict[str, float] = {}
    prices: list[float] = []
    for key, value in per_image.items():
        price = _number(value)
        if price is None or price < 0:
            continue
        prices.append(price)
        size = _parse_size(key)
        if size is not None:
            by_size[size] = max(price, by_size.get(size, 0.0))
        else:
            by_name[str(key).strip().lower()] = price
    chosen: list[float] = []
    for value in (sizes or {}).values():
        size = _parse_size(value)
        if size is not None and size in by_size:
            chosen.append(by_size[size])
        elif size is None and value.strip().lower() in by_name:
            chosen.append(by_name[value.strip().lower()])
    if chosen:
        return max(chosen)
    return max(prices, default=0.0)


def _image_unsupported(
    item: dict[str, Any], sizes: dict[str, str] | None, price: float
) -> str | None:
    tags = {str(tag).strip().lower() for tag in item.get("tags") or []}
    if tags & _VECTOR_TAGS:
        return UNSUPPORTED_VECTOR
    inputs = _section(item, "architecture").get("input_modalities")
    if isinstance(inputs, list) and "text" not in inputs:
        return UNSUPPORTED_NEEDS_IMAGE
    # 描き変え・拡大のタグだけが付いたモデルは、絵を渡さないと描けない
    if tags & _IMAGE_INPUT_TAGS and not tags & _TEXT_TO_IMAGE_TAGS:
        return UNSUPPORTED_NEEDS_IMAGE
    # タグが無くても、名前が「… Edit」のモデルは描き変え用(Nano Banana Edit など)
    if not tags & _TEXT_TO_IMAGE_TAGS and _EDIT_NAME_PATTERN.search(
        str(item.get("name") or "")
    ):
        return UNSUPPORTED_NEEDS_IMAGE
    if sizes is None:
        return UNSUPPORTED_SIZES
    if price <= 0:
        return UNSUPPORTED_PRICE
    return None


def parse_image_models(
    items: list[dict[str, Any]], included_ids: Set[str]
) -> dict[str, CatalogImageModel]:
    """画像モデルの一覧を縮める。included_ids はサブスクリプションの対象の ID。"""
    models: dict[str, CatalogImageModel] = {}
    for item in items:
        model_id = _model_id(item)
        if not model_id or model_id in models or item.get("available") is False:
            continue
        parameters = _section(item, "supported_parameters")
        sizes = derive_image_sizes(parameters.get("resolutions"))
        aspect_ratios: dict[str, str] | None = None
        if sizes is None:
            # 画素数で書かれていなければ、段階と縦横比で決めるモデルとして読む
            by_aspect = derive_aspect_sizes(
                parameters.get("resolutions"), parameters.get("aspect_ratio")
            )
            if by_aspect is not None:
                sizes, aspect_ratios = by_aspect
        price = image_price(_section(item, "pricing").get("per_image"), sizes)
        max_chars = _number(parameters.get("max_prompt_characters"))
        models[model_id] = CatalogImageModel(
            id=model_id,
            label=_label(item, model_id),
            usd_per_image=price,
            included=model_id in included_ids,
            max_prompt_chars=(
                int(max_chars)
                if max_chars and max_chars >= 1
                else NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS
            ),
            sizes=sizes,
            unsupported=_image_unsupported(item, sizes, price),
            aspect_ratios=aspect_ratios,
        )
    return models


def store(
    *, text: dict[str, CatalogTextModel], image: dict[str, CatalogImageModel]
) -> None:
    """読んだ一覧に入れ替える。"""
    global _fetched_at
    _text.clear()
    _text.update(text)
    _image.clear()
    _image.update(image)
    _fetched_at = time.time()


def fetched_at() -> float | None:
    """一覧を読めた時刻(エポック秒)。まだ読めていなければ None。"""
    return _fetched_at


def text_models() -> list[CatalogTextModel]:
    return list(_text.values())


def image_models() -> list[CatalogImageModel]:
    return list(_image.values())


def find_text(model_id: object) -> CatalogTextModel | None:
    return _text.get(str(model_id or "").strip())


def find_image(model_id: object) -> CatalogImageModel | None:
    return _image.get(str(model_id or "").strip())


def custom_text_model(entry: CatalogTextModel) -> NanoGPTTextModel:
    """一覧のモデルを、生成で使う形(自分で選んだモデルの控え)にする。"""
    return NanoGPTTextModel(
        id=entry.id,
        label=entry.label,
        input_multiplier=entry.input_multiplier,
        # 絵を読む生成には、確かめたモデルだけを使う
        vision=False,
        prompt_usd=entry.prompt_usd,
        completion_usd=entry.completion_usd,
        # 思考するモデルは、思考に使うぶん出力の上限を広げる
        thinks=entry.reasoning,
    )


def custom_image_model(entry: CatalogImageModel) -> NanoGPTImageModel:
    """一覧のモデルを、生成で使う形(自分で選んだモデルの控え)にする。

    seed と描き変えは、受け付けるかを確かめていないので使わない。品質などモデルごとの
    項目も送らず、モデルの既定に任せる。
    """
    assert entry.sizes is not None
    return NanoGPTImageModel(
        id=entry.id,
        label=entry.label,
        usd_per_image=entry.usd_per_image,
        edit=False,
        seed=False,
        max_prompt_chars=entry.max_prompt_chars,
        sizes=dict(entry.sizes),
        aspect_ratios=dict(entry.aspect_ratios or {}),
    )
