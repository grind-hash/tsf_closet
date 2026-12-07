"""NanoGPT の画像モデルへ送るプロンプトの組み立て。

手番の状態は NovelAI と同じタグのプロンプト(場面＋人物ごとのタグ)で持ち、送る直前に
ここで 1 本の文字列へ直す。NovelAI だけの書式(重み・強調のかっこ・品質タグ)を外し、
人物ごとのタグは立ち位置を添えて並べ、モデルの文字数の上限に収める。
人数タグ(1boy / 1girl など)は、成人を表す語(1man / 1woman)へ直す。
ネガティブプロンプトは、受け付けて効くモデルが無いため作らない。
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from ..consts.nanogpt import NANOGPT_STYLE_PREFIX, NanoGPTImageModel

# 重みつきの区間 "1.5::tag, tag::"。負の重みは「消す」指定なので中身ごと落とす
_WEIGHTED = re.compile(r"(-?\d+(?:\.\d+)?)::(.*?)::", re.DOTALL)
# 閉じられていない重みの書き出し "1.5::"
_WEIGHT_PREFIX = re.compile(r"-?\d+(?:\.\d+)?::")
_EMPHASIS = re.compile(r"[{}\[\]]")
# 誰が誰にする動作かを表す接頭辞 "source#hug" / "target#hug" / "mutual#hug"
_ACTION_PREFIX = re.compile(r"\b(?:source|target|mutual)#")
_SPACES = re.compile(r"\s+")

# NovelAI 向けの品質タグ。ほかのモデルでは意味を持たない
_NOVELAI_ONLY_TAGS = frozenset(
    {
        "very aesthetic",
        "best quality",
        "amazing quality",
        "masterpiece",
        "absurdres",
        "highres",
    }
)

# danbooru の人数タグ(1boy / 2girls / multiple boys など)。自然文として読むモデルでは
# boy / girl が未成年と読まれ、幼く描かれたり、chroma の内容フィルターに断られたりする
# (実機 2026-12-07)。人数タグ自体は年齢を表さず、登場人物は成人なので、成人を表す語で送る
_COUNT_TAG = re.compile(r"^(\d+\+?|multiple )(boy|girl)(s?)$", re.IGNORECASE)
_ADULT_WORDS = {
    ("boy", ""): "man",
    ("boy", "s"): "men",
    ("girl", ""): "woman",
    ("girl", "s"): "women",
}

# 画風をすでに書いてあるプロンプトには、既定の画風を足さない
_STYLE_WORDS = (
    "anime",
    "illustration",
    "manga",
    "photo",
    "realistic",
    "3d render",
    "pixel art",
    "painting",
    "sketch",
)


def strip_novelai_syntax(text: str) -> str:
    """NovelAI だけの書式(重み・強調のかっこ・動作の向きの接頭辞)を外す。"""

    def unwrap(match: re.Match[str]) -> str:
        return "" if match.group(1).startswith("-") else match.group(2)

    plain = _WEIGHTED.sub(unwrap, text or "")
    plain = _WEIGHT_PREFIX.sub("", plain).replace("::", "")
    plain = _ACTION_PREFIX.sub("", plain)
    return _EMPHASIS.sub("", plain)


def _adult_count_tag(tag: str) -> str:
    """人数タグの boy / girl を man / woman へ直す。人数タグでなければそのまま返す。"""
    match = _COUNT_TAG.match(tag)
    if not match:
        return tag
    word = _ADULT_WORDS[(match.group(2).lower(), match.group(3).lower())]
    return f"{match.group(1)}{word}"


def _tags(text: str) -> list[str]:
    """カンマ区切りのタグへ分け、NovelAI 向けの品質タグと重複を落とす。

    人数タグ(1boy / 1girl など)は、成人を表す語(1man / 1woman)へ直す。
    """
    result: list[str] = []
    seen: set[str] = set()
    for raw in strip_novelai_syntax(text).replace("\n", ",").split(","):
        tag = _adult_count_tag(_SPACES.sub(" ", raw).strip())
        key = tag.lower()
        if not tag or key in _NOVELAI_ONLY_TAGS or key in seen:
            continue
        seen.add(key)
        result.append(tag)
    return result


def _position_label(position: Any, index: int, count: int) -> str:
    """人物の立ち位置を表す語。座標が無ければ並び順から決める。"""
    x: float | None = None
    if isinstance(position, (tuple, list)) and position:
        try:
            x = float(position[0])
        except (TypeError, ValueError):
            x = None
    if x is None:
        x = (index + 0.5) / count
    if x < 0.4:
        return "left"
    if x > 0.6:
        return "right"
    return "center"


def _character_parts(characters: Sequence[dict[str, Any]]) -> list[str]:
    """人物ごとのタグを、1 人なら並びのまま、複数なら立ち位置を添えた文にする。"""
    entries = [
        (entry, _tags(str(entry.get("prompt") or "")))
        for entry in characters
        if isinstance(entry, dict)
    ]
    entries = [(entry, tags) for entry, tags in entries if tags]
    if len(entries) == 1:
        return [", ".join(entries[0][1])]
    count = len(entries)
    return [
        f"Character {index + 1} "
        f"({_position_label(entry.get('position'), index, count)}): {', '.join(tags)}"
        for index, (entry, tags) in enumerate(entries)
    ]


def _has_style(text: str) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in _STYLE_WORDS)


def build_nanogpt_image_prompt(
    prompt: str,
    characters: Sequence[dict[str, Any]] | None,
    model: NanoGPTImageModel,
    *,
    editing: bool = False,
) -> str:
    """場面のプロンプトと人物ごとのタグを、NanoGPT へ送る 1 本のプロンプトにする。

    editing(いまの絵を元に描き変える指示文)のときは、書式を外すだけで並べ替えない。
    長すぎるときは場面のタグを後ろから削り、人物のタグは残す。
    """
    limit = model.max_prompt_chars
    if editing:
        return _SPACES.sub(" ", strip_novelai_syntax(prompt)).strip()[:limit]

    scene_tags = _tags(prompt)
    people = _character_parts(characters or [])
    separator = ". " if len(people) > 1 else ", "
    people_text = separator.join(people)

    head = [] if _has_style(f"{prompt} {people_text}") else [NANOGPT_STYLE_PREFIX]
    if len(people) > 1:
        head.append(f"{len(people)} characters in one picture")

    def assemble(scene: list[str]) -> str:
        if len(people) > 1:
            # 人物の文の前に、画風・人数・場面を置く
            lead = ", ".join([*head, *scene])
            return f"{lead}. {people_text}" if lead else people_text
        return ", ".join([*head, *([people_text] if people_text else []), *scene])

    scene = list(scene_tags)
    text = assemble(scene)
    while len(text) > limit and scene:
        scene.pop()
        text = assemble(scene)
    return text[:limit]
