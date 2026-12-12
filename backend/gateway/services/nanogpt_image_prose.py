"""NanoGPT の画像モデルへ送るプロンプトを、英文の説明へ直す。

タグの並びだけを渡すと画風がぶれるモデル(書き方 prompt_style を持つモデル)向け。
画像を送る直前に文章生成を 1 回行い、場面と人物のタグを英文の説明へ直す。
書き出しと成人向けの印は nanogpt_image_prompt が決め、文章生成には本文だけを書かせる。
直せなかったときは None を返し、呼び出し側が書き出しにタグを続けた形で送る。
"""

from __future__ import annotations

import logging
from collections import OrderedDict

from ..consts.nanogpt import (
    NANOGPT_PROSE_MAX_CHARS,
    NANOGPT_PROSE_NSFW_RULE,
    NANOGPT_PROSE_SYSTEM,
    NanoGPTImageModel,
)
from . import nanogpt_client
from .cost_tracker import record_cost
from .nanogpt_image_prompt import NanoGPTPromptTags, build_nanogpt_prose_prompt

logger = logging.getLogger(__name__)

# 同じタグを描き直すときに、文章生成をやり直さないための控え
_CACHE_SIZE = 64
_cache: OrderedDict[tuple[str, bool, str], str] = OrderedDict()


def clear_cache() -> None:
    _cache.clear()


async def describe_prompt(
    tags: NanoGPTPromptTags, model: NanoGPTImageModel
) -> str | None:
    """タグを英文の説明へ直したプロンプトを返す。直せなかったら None。"""
    style = model.prompt_style
    if style is None or not tags.text:
        return None
    key = (model.id, tags.nsfw, tags.text)
    cached = _cache.get(key)
    if cached is not None:
        _cache.move_to_end(key)
        return cached

    system = NANOGPT_PROSE_SYSTEM.format(
        lead=style.lead, max_chars=NANOGPT_PROSE_MAX_CHARS
    )
    if tags.nsfw:
        system += NANOGPT_PROSE_NSFW_RULE
    try:
        result = await nanogpt_client.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": tags.text},
            ]
        )
    except nanogpt_client.NanoGPTError as exc:
        logger.warning(
            "NanoGPT prose prompt failed (%s); sending the tags instead", exc.kind
        )
        return None
    record_cost(result.charged_usd)

    prompt = build_nanogpt_prose_prompt(result.content, model, nsfw=tags.nsfw)
    if prompt is None:
        logger.warning("NanoGPT prose prompt was unusable; sending the tags instead")
        return None
    _cache[key] = prompt
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)
    return prompt
