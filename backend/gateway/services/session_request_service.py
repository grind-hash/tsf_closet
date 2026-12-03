"""Request mode (依頼モード) for the normal game.

The character asks for the look they want to have: a visible wish and 2-3
hidden preferences. After each dress-up or reality turn the LLM judges the
new look only as a fit category and the ids of the satisfied preferences; the
satisfaction number, which preferences are revealed, and fulfilment are
decided here.

Generation and evaluation take plain character data, so a later salon mode
can reuse them for generated customers.
"""

from __future__ import annotations

import contextlib
import logging
import random
import re
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

from pydantic import (
    BaseModel,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from ..consts.sensitive_desires import (
    SENSITIVE_CRUSH_MOTIVE_RATE,
    SENSITIVE_DESIRE_CANDIDATES,
    SENSITIVE_DESIRES,
    SensitiveDesire,
)
from ..consts.session_request import (
    REQUEST_ANSWER_MAX,
    REQUEST_CLUE_LEVEL_DEFAULT,
    REQUEST_CLUE_LEVELS,
    REQUEST_EVALUATION_HINT_MAX,
    REQUEST_EXPERIENCE_BONUS,
    REQUEST_EXPERIENCE_MAX,
    REQUEST_FIT_SCORES,
    REQUEST_FITS,
    REQUEST_FULFILL_THRESHOLD,
    REQUEST_LISTENING_BONUS_MAX,
    REQUEST_LISTENING_BONUS_PER_ANSWER,
    REQUEST_PREFERENCE_HINT_MAX,
    REQUEST_PREFERENCE_TEXT_MAX,
    REQUEST_PREFERENCES_MAX,
    REQUEST_PREFERENCES_MIN,
    REQUEST_PREFERENCES_SCORE,
    REQUEST_QUESTION_LIMIT_DEFAULT,
    REQUEST_QUESTION_LIMIT_MAX,
    REQUEST_QUESTION_MAX,
    REQUEST_REACTION_MAX_TOKENS,
    REQUEST_STAGES,
    REQUEST_TURN_LIMIT_MAX,
    REQUEST_WISH_MAX,
)
from ..models import PersistedSession
from .adult_content_guard import find_minor_markers, has_minor_markers
from .aux_text_routing import aux_text_generation
from .characters import character_manager
from .clothing_layers import split_worn_under_layers
from .cost_tracker import begin_cost_tracking, record_cost
from .custom_sessions import load_custom_session_metadata
from .llm_json import (
    SECTION_MARKER,
    JsonSectionStream,
    StructuredOutputError,
    generate_validated,
    validate_model_json,
    validate_optional_json,
)
from .llm_service import llm_service
from .providers import novelai_main_text_limited
from .session import session_store
from .session_request_prompts import (
    EXPERIENCE_IMAGE_OUTFIT_RULE,
    build_experience_feeling_context,
    build_request_evaluation_prompt,
    build_request_feeling_context,
    build_request_generation_prompt,
    build_request_question_prompt,
    build_request_reaction_prompt,
    crush_partner_words,
)

logger = logging.getLogger(__name__)


_FEMALE_LOOK_PATTERN = re.compile(r"\b\d*girls?\b|\bfemale\b|\bwom[ae]n\b", re.I)
_MALE_LOOK_PATTERN = re.compile(r"\b\d*boys?\b|\bmale\b|\bm[ae]n\b", re.I)


def sensitive_body_options(current_look: str, *, returning: bool) -> tuple[str, ...]:
    """成人向けの依頼で願いうる姿の体(female / male)。

    前回の施術の姿のまま来たお客様は、いまの姿の体のまま次を願う。初めての来店は
    異性の体(TSF)も同性のまま理想の体もありうるので両方を返し、どちらにするかは
    生成で TSF への態度と性格から選ばせる。
    """
    if returning:
        if _FEMALE_LOOK_PATTERN.search(current_look):
            return ("female",)
        if _MALE_LOOK_PATTERN.search(current_look):
            return ("male",)
    return ("female", "male")


def pick_sensitive_motive(seed: str) -> str:
    """願いの動機。crush(意中の相手の好みに合わせたい) / self(自分の憧れ・好奇心)。"""
    return (
        "crush"
        if random.Random(seed).random() < SENSITIVE_CRUSH_MOTIVE_RATE
        else "self"
    )


def pick_sensitive_candidates(
    bodies: tuple[str, ...], seed: str, *, motive: str
) -> list[SensitiveDesire]:
    """生成に渡す行為のテーマの候補。体ごとに少なくとも1つずつ選び、残りの枠を埋める。

    意中の相手のための願いには、相手のいないテーマを入れない。
    """
    rng = random.Random(seed)
    pool = [
        desire
        for desire in SENSITIVE_DESIRES
        if desire.body in bodies and not (motive == "crush" and desire.solo)
    ]
    picked = [
        rng.choice([desire for desire in pool if desire.body == body])
        for body in bodies
    ]
    rest = [desire for desire in pool if desire not in picked]
    while len(picked) < SENSITIVE_DESIRE_CANDIDATES and rest:
        picked.append(rest.pop(rng.randrange(len(rest))))
    rng.shuffle(picked)
    return picked


class SessionRequestError(Exception):
    """依頼の作成を受け付けられないときの例外。

    next_stage は、生成に失敗したときに次の操作で試す段階(REQUEST_STAGES)。
    同じ段階をもう一度試すだけなら None。
    """

    def __init__(
        self, code: str, message: str, *, next_stage: str | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.next_stage = next_stage


@dataclass
class RequestReaction:
    """採点と反応を 1 回の生成で作った結果。評価は採点が読めなければ None。"""

    text: str = ""
    evaluation: dict[str, Any] | None = None


def _clip(value: Any, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit].strip()


class _GeneratedPreference(BaseModel):
    text: str
    hint: str = ""

    @field_validator("text", mode="before")
    @classmethod
    def clip_text(cls, value: Any) -> str:
        return _clip(value, REQUEST_PREFERENCE_TEXT_MAX)

    @field_validator("hint", mode="before")
    @classmethod
    def clip_hint(cls, value: Any) -> str:
        return _clip(value, REQUEST_PREFERENCE_HINT_MAX)


class GeneratedRequest(BaseModel):
    wish: str
    preferences: list[_GeneratedPreference]

    @field_validator("wish", mode="before")
    @classmethod
    def clip_wish(cls, value: Any) -> str:
        wish = _clip(value, REQUEST_WISH_MAX)
        if not wish:
            raise ValueError("wish が空です")
        return wish

    @field_validator("preferences", mode="before")
    @classmethod
    def keep_valid_preferences(cls, value: Any) -> Any:
        if not isinstance(value, list):
            raise ValueError("preferences は配列です")
        kept = [
            item
            for item in value
            if isinstance(item, dict) and _clip(item.get("text"), 1)
        ][:REQUEST_PREFERENCES_MAX]
        if len(kept) < REQUEST_PREFERENCES_MIN:
            raise ValueError(f"preferences は {REQUEST_PREFERENCES_MIN} 件以上必要です")
        return kept


# 意中の相手の呼び方ごとの (使うべき語, 使ってはいけない語)。「彼女」は「彼」を含むため、
# 男性は「彼」の後に「女」が続かない形で数える。男性の話し手の「あの子」は女の子に読める
_CRUSH_WORD_PATTERNS: dict[str, tuple[re.Pattern[str], re.Pattern[str] | None]] = {
    "彼": (re.compile(r"彼(?!女)"), re.compile(r"彼女|あの子|好きな子")),
    "彼女": (re.compile(r"彼女"), re.compile(r"彼(?!女)")),
    "him": (re.compile(r"\b(?:he|him|his|man)\b", re.IGNORECASE), None),
    "her": (re.compile(r"\b(?:she|her|hers|woman)\b", re.IGNORECASE), None),
}


def crush_wording_fits(wish: str, word: str) -> bool:
    """意中の相手を、テーマの相手の性別が分かる呼び方(word)で呼んでいるか。"""
    patterns = _CRUSH_WORD_PATTERNS.get(word)
    if patterns is None:
        return True
    required, forbidden = patterns
    return bool(required.search(wish)) and not (
        forbidden is not None and forbidden.search(wish)
    )


class GeneratedSensitiveRequest(GeneratedRequest):
    """成人向けの依頼。願いの姿でしたいこと(experience)も要る。

    desire_id は候補から選んだテーマ(記録用。候補外でも依頼は受け付ける)。
    検証の context に crush_partner_words({desire_id: 呼び方})があれば、願いと体験が
    意中の相手をその呼び方で呼んでいるかを確かめる(違えば修復を頼む)。
    """

    experience: str
    desire_id: str = ""

    @field_validator("experience", mode="before")
    @classmethod
    def clip_experience(cls, value: Any) -> str:
        experience = _clip(value, REQUEST_EXPERIENCE_MAX)
        if not experience:
            raise ValueError("experience が空です")
        return experience

    @model_validator(mode="after")
    def check_crush_wording(self, info: ValidationInfo) -> GeneratedSensitiveRequest:
        context = info.context if isinstance(info.context, dict) else {}
        word = (context.get("crush_partner_words") or {}).get(self.desire_id)
        if word and not (
            crush_wording_fits(self.wish, word)
            and crush_wording_fits(self.experience, word)
        ):
            raise ValueError(
                f"wish and experience must refer to the loved person as {word}, which "
                "shows their sex; never call them by a word for the other sex, and "
                "never call a man あの子 or 好きな子"
            )
        return self


class RequestEvaluationOutput(BaseModel):
    fit: str = "none"
    # 満たした好みと、その根拠として姿の説明から写した語句 [{id, evidence}]
    met_preferences: list[dict[str, str]] = []
    # 汲んだカウンセリングの答え(1 始まりの番号)と、その根拠の語句 [{index, evidence}]
    reflected_answers: list[dict[str, Any]] = []
    # 満たしていない好みごとのヒント [{id, text}]。どれを見せるかは Python が決める
    hints: list[dict[str, str]] = []
    # 旧形式(ヒント1文だけ)。どの好みのヒントか分からないので、未達が1つのときだけ使う
    hint: str = ""

    @field_validator("fit", mode="before")
    @classmethod
    def coerce_fit(cls, value: Any) -> str:
        fit = str(value or "").strip().lower()
        return fit if fit in REQUEST_FITS else "none"

    @field_validator("met_preferences", mode="before")
    @classmethod
    def coerce_met(cls, value: Any) -> list[dict[str, str]]:
        if not isinstance(value, list):
            return []
        return [
            {
                "id": str(item.get("id") or "").strip(),
                "evidence": str(item.get("evidence") or "").strip(),
            }
            for item in value
            if isinstance(item, dict) and str(item.get("id") or "").strip()
        ]

    @field_validator("reflected_answers", mode="before")
    @classmethod
    def coerce_reflected(cls, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list):
            return []
        reflected: list[dict[str, Any]] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            try:
                index = int(item.get("index"))
            except (TypeError, ValueError):
                continue
            reflected.append(
                {"index": index, "evidence": str(item.get("evidence") or "").strip()}
            )
        return reflected

    @field_validator("hints", mode="before")
    @classmethod
    def coerce_hints(cls, value: Any) -> list[dict[str, str]]:
        if not isinstance(value, list):
            return []
        hints: list[dict[str, str]] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            preference_id = str(item.get("id") or "").strip()
            text = _clip(item.get("text"), REQUEST_EVALUATION_HINT_MAX)
            if preference_id and text:
                hints.append({"id": preference_id, "text": text})
        return hints

    @field_validator("hint", mode="before")
    @classmethod
    def clip_hint(cls, value: Any) -> str:
        return _clip(value, REQUEST_EVALUATION_HINT_MAX)


def listening_bonus(reflected_count: int) -> int:
    """カウンセリングの答えを汲んだ数に応じた加点(上限あり)。"""
    return min(
        REQUEST_LISTENING_BONUS_MAX,
        REQUEST_LISTENING_BONUS_PER_ANSWER * max(0, reflected_count),
    )


def compute_satisfaction(
    fit: str, met_count: int, total: int, reflected_count: int = 0
) -> int:
    """願いへの近さ・満たした好みの割合・ヒアリングの反映から満足度(0〜100)を決める。"""
    fit_score = REQUEST_FIT_SCORES.get(fit, 0)
    preference_score = (
        round(REQUEST_PREFERENCES_SCORE * met_count / total) if total > 0 else 0
    )
    total_score = fit_score + preference_score + listening_bonus(reflected_count)
    return max(0, min(100, total_score))


def experience_bonus(experienced: bool) -> int:
    """お披露目の体験の場面まで描けたときの満足度への加点(体験が無ければ 0)。"""
    return REQUEST_EXPERIENCE_BONUS if experienced else 0


def with_experience(satisfaction: int, experienced: bool) -> int:
    """施術の満足度に体験の加点を足した、会計の満足度(0-100)。"""
    return max(0, min(100, satisfaction + experience_bonus(experienced)))


def _normalize_for_match(text: str) -> str:
    return " ".join(str(text or "").lower().split())


# 体の特徴を表す語。服や飾りの好みの根拠には使わせない(短い髪は丈の根拠にならない)
_BODY_WORDS = ("hair", "eye", "eyes", "skin", "face")
# 好み自体が髪・頭・目などに関わるときは、体の特徴のタグも根拠に使ってよい(例: 髪のリボン)
_BODY_PREFERENCE_WORDS = (
    "髪",
    "ヘア",
    "ヘッド",
    "頭",
    "目",
    "瞳",
    "肌",
    "顔",
    "hair",
    "head",
    "eye",
    "skin",
    "face",
)


# 好みが丈や色についてのものなら、根拠にもその種類の語が要る。
# 評価役は丈の好みに無関係な服のタグ(princess dress など)を根拠に挙げることがあるため。
# (好みの文に現れる語, 根拠に必要な語)
_ATTRIBUTE_VOCABULARY: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        (
            "丈",
            "短",
            "ミニ",
            "膝",
            "ロング",
            "床",
            "ミモレ",
            "マキシ",
            "length",
            "short",
            "mini",
            "knee",
            "midi",
            "maxi",
        ),
        (
            "short",
            "mini",
            "micro",
            "long",
            "knee",
            "thigh",
            "calf",
            "floor",
            "ankle",
            "maxi",
            "midi",
            "length",
            "cropped",
            "丈",
            "短",
            "長",
            "ミニ",
            "膝",
            "ロング",
        ),
    ),
    (
        ("色", "カラー", "パステル", "淡", "濃", "color", "colour", "pastel", "shade"),
        (
            "white",
            "black",
            "red",
            "blue",
            "pink",
            "green",
            "yellow",
            "purple",
            "orange",
            "brown",
            "grey",
            "gray",
            "silver",
            "gold",
            "beige",
            "navy",
            "cyan",
            "aqua",
            "teal",
            "turquoise",
            "lavender",
            "violet",
            "lilac",
            "cream",
            "ivory",
            "mint",
            "peach",
            "coral",
            "crimson",
            "scarlet",
            "magenta",
            "burgundy",
            "wine",
            "maroon",
            "rose",
            "champagne",
            "nude",
            "khaki",
            "olive",
            "emerald",
            "sapphire",
            "indigo",
            "azure",
            "sky",
            "charcoal",
            "tan",
            "pastel",
            "pale",
            "light",
            "dark",
            "vivid",
            "colorful",
            "multicolored",
            "monochrome",
            "色",
            "カラー",
            "パステル",
            "淡",
            "白",
            "黒",
            "赤",
            "青",
            "ピンク",
            "緑",
            "黄",
            "紫",
            "金",
            "銀",
        ),
    ),
)


# 丈の向き。短い丈の好みに長い丈の根拠を通さない(逆も)。評価役は丈の語があれば
# 向きを問わず根拠に挙げることがある(ミモレ丈の好みに blue miniskirt など)。
# 好みの文は短い側を先に見る(「膝上」は短い側、「膝丈」「膝下」は長い側)
_SHORT_LENGTH_PREFERENCE = ("短", "ミニ", "膝上", "マイクロ", "short", "mini", "micro")
_LONG_LENGTH_PREFERENCE = (
    "ロング",
    "長",
    "ミモレ",
    "マキシ",
    "膝丈",
    "膝下",
    "くるぶし",
    "床",
    "long",
    "midi",
    "maxi",
)
_SHORT_LENGTH_EVIDENCE = ("short", "mini", "micro", "thigh", "cropped")
_LONG_LENGTH_EVIDENCE = ("long", "midi", "maxi", "knee", "calf", "ankle", "floor")


def _length_direction_supported(preference_text: str, evidence: str) -> bool:
    """丈の好みに向きがあれば、根拠も同じ向きの丈を示しているか。向きが無ければ True。"""
    if any(word in preference_text for word in _SHORT_LENGTH_PREFERENCE):
        return any(word in evidence for word in _SHORT_LENGTH_EVIDENCE)
    if any(word in preference_text for word in _LONG_LENGTH_PREFERENCE):
        return any(word in evidence for word in _LONG_LENGTH_EVIDENCE)
    return True


def _clean_tag(raw: str) -> str:
    """NovelAI の強調記号({}・[]・1.2::…::)を外して小文字にそろえたタグ。"""
    tag = re.sub(r"^-?\d+(?:\.\d+)?::|::$", "", raw.strip())
    return _normalize_for_match(tag.strip("{}[]() "))


def _look_tags(look_text: str) -> set[str]:
    """タグ列の姿の説明を、強調の記号を外したタグの集合にする。"""
    return {
        tag
        for tag in (_clean_tag(raw) for raw in re.split(r"[,\n]", look_text or ""))
        if tag
    }


def _evidence_supports(
    evidence: str,
    preference: dict[str, Any],
    look_text: str,
    *,
    look_is_tags: bool,
) -> bool:
    parts = [_clean_tag(part) for part in evidence.split(",")]
    parts = [part for part in parts if part]
    if not parts:
        return False
    preference_text = _normalize_for_match(
        f"{preference.get('text') or ''} {preference.get('hint') or ''}"
    )
    allows_body = any(word in preference_text for word in _BODY_PREFERENCE_WORDS)
    joined = " ".join(parts)
    for preference_words, evidence_words in _ATTRIBUTE_VOCABULARY:
        if any(word in preference_text for word in preference_words) and not any(
            word in joined for word in evidence_words
        ):
            return False
    if not _length_direction_supported(preference_text, joined):
        return False
    tags = _look_tags(look_text) if look_is_tags else None
    look = _normalize_for_match(look_text)
    for part in parts:
        # タグ列では、タグの一部(例: short black hair の short)を根拠にさせない
        if tags is not None and part not in tags:
            return False
        if tags is None and part not in look:
            return False
        if not allows_body and any(
            re.search(rf"\b{word}\b", part) for word in _BODY_WORDS
        ):
            return False
    return True


def grounded_met_ids(
    output: RequestEvaluationOutput,
    preferences: list[dict[str, Any]],
    look_text: str,
    *,
    look_is_tags: bool = False,
) -> list[str]:
    """根拠が姿の説明で実際に示されている好みだけを、満たしたものとして残す。

    LLM は説明に無い属性(例: タグに無い丈)を、無関係な語(短い髪の short など)を根拠に
    満たしたと判定することがある。根拠が説明に無い・体の特徴で服を裏付けている判定は捨てる。
    未知の ID も捨て、順序は依頼の並びに揃える。
    """
    by_id = {item.get("id"): item for item in preferences}
    grounded = {
        item["id"]
        for item in output.met_preferences
        if item["id"] in by_id
        and _evidence_supports(
            item.get("evidence") or "",
            by_id[item["id"]],
            look_text,
            look_is_tags=look_is_tags,
        )
    }
    return [item["id"] for item in preferences if item.get("id") in grounded]


def _fallback_hint(preference: dict[str, Any], language: str) -> str:
    """LLM がヒントを書かなかったときに、注目する好みの分類から1文を作る。"""
    category = str(preference.get("hint") or "").strip()
    if not category:
        return ""
    if language == "ja":
        return f"「{category}」のあたりが、まだ少し気になっているようです"
    return f"Something about the {category} still seems to bother them"


def focus_preference(
    preferences: list[dict[str, Any]], met: list[str] | set[str]
) -> dict[str, Any] | None:
    """注目する好み: 満たしていない好みのうち先頭。ヒントと心境のほのめかしはこれだけを指す。

    満たすまで同じ好みを指し続けるので、手番ごとにヒントの向きが変わらない。
    """
    return next(
        (item for item in preferences if item.get("id") and item["id"] not in met),
        None,
    )


def _focus_hint(
    output: RequestEvaluationOutput,
    focus: dict[str, Any],
    unmet_count: int,
    language: str,
) -> str:
    """注目する好みのヒント文。LLM が書いていなければ分類から作る。"""
    written = next(
        (item["text"] for item in output.hints if item["id"] == focus["id"]), ""
    )
    if written:
        return written
    if output.hint and unmet_count == 1:
        return output.hint
    return _fallback_hint(focus, language)


def evaluation_record(
    output: RequestEvaluationOutput,
    preferences: list[dict[str, Any]],
    *,
    look_text: str,
    look_is_tags: bool = False,
    language: str = "ja",
    questions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """LLM の判定を、履歴へ保存する評価にする。根拠が姿の説明に無い判定は捨てる。"""
    met = grounded_met_ids(output, preferences, look_text, look_is_tags=look_is_tags)
    reflected = grounded_reflected_answers(
        output, questions or [], look_text, look_is_tags=look_is_tags
    )
    # ヒントは、根拠の検証を通した後の「満たしていない好み」から Python が1つ選ぶ
    focus = focus_preference(preferences, met)
    unmet_count = len(preferences) - len(met)
    hint = "" if focus is None else _focus_hint(output, focus, unmet_count, language)
    return {
        "satisfaction": compute_satisfaction(
            output.fit, len(met), len(preferences), len(reflected)
        ),
        "fit": output.fit,
        "met_preference_ids": met,
        "reflected_answers": reflected,
        "listening_bonus": listening_bonus(len(reflected)),
        "hint": hint,
        "focus_preference_id": focus["id"] if focus else None,
    }


def grounded_reflected_answers(
    output: RequestEvaluationOutput,
    questions: list[dict[str, Any]],
    look_text: str,
    *,
    look_is_tags: bool = False,
) -> list[int]:
    """姿の根拠で裏付けられた、汲んだカウンセリングの答えの番号(1 始まり・昇順)。

    根拠の照合は好みと同じ規則で行う(答えが色や丈の話なら、根拠にもその語が要る)。
    """
    reflected: set[int] = set()
    for item in output.reflected_answers:
        index = item["index"]
        if not 1 <= index <= len(questions):
            continue
        qa = questions[index - 1]
        pseudo_preference = {
            "text": f"{qa.get('question') or ''} {qa.get('answer') or ''}"
        }
        if _evidence_supports(
            item.get("evidence") or "",
            pseudo_preference,
            look_text,
            look_is_tags=look_is_tags,
        ):
            reflected.add(index)
    return sorted(reflected)


def scored_evaluations(evaluations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """評価に失敗した手番(手数には数える)を除いた、満足度を持つ評価。"""
    return [item for item in evaluations if not item.get("failed")]


def turns_remaining(
    request: dict[str, Any], evaluations: list[dict[str, Any]]
) -> int | None:
    """残りの施術の手数。上限なしは None。評価に失敗した手番も使った手数に数える。"""
    limit = request.get("turn_limit")
    if limit is None:
        return None
    return max(0, int(limit) - len(evaluations))


def questions_remaining(request: dict[str, Any]) -> int:
    return max(
        0, int(request.get("question_limit") or 0) - len(request.get("questions", []))
    )


def normalize_turn_limit(value: int | None) -> int | None:
    if value is None:
        return None
    return max(1, min(REQUEST_TURN_LIMIT_MAX, int(value)))


def normalize_question_limit(value: int | None) -> int:
    if value is None:
        return REQUEST_QUESTION_LIMIT_DEFAULT
    return max(0, min(REQUEST_QUESTION_LIMIT_MAX, int(value)))


def normalize_clue_level(value: str | None) -> str:
    level = str(value or "").strip()
    return level if level in REQUEST_CLUE_LEVELS else REQUEST_CLUE_LEVEL_DEFAULT


def question_target(
    preferences: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    topic_id: str | None = None,
) -> dict[str, Any] | None:
    """カウンセリングの答えに手掛かりを滲ませる好み。

    プレイヤーが分類を選んで聞いたらその好み、自由な質問なら、これまでの答えで
    手掛かりを出した回数が一番少ない好み(同数なら先頭)。どの質問でも1つは手掛かりが出る。
    """
    candidates = [item for item in preferences if item.get("id")]
    if not candidates:
        return None
    if topic_id:
        chosen = next((item for item in candidates if item["id"] == topic_id), None)
        if chosen is not None:
            return chosen
    counts = {item["id"]: 0 for item in candidates}
    for item in questions:
        target = item.get("target_id")
        if target in counts:
            counts[target] += 1
    return min(candidates, key=lambda item: counts[item["id"]])


def previous_satisfaction(evaluations: list[dict[str, Any]]) -> int | None:
    """直近の評価済み手番の満足度。まだ評価が無ければ None。"""
    scored = scored_evaluations(evaluations)
    return int(scored[-1].get("satisfaction") or 0) if scored else None


def satisfaction_trend(current: int, previous: int | None) -> str | None:
    """前の手番からの満足度の動き(up / down / same)。前の手番が無ければ None。"""
    if previous is None:
        return None
    if current > previous:
        return "up"
    if current < previous:
        return "down"
    return "same"


def is_fulfilled(evaluation: dict[str, Any] | None) -> bool:
    return bool(evaluation) and (
        int(evaluation.get("satisfaction") or 0) >= REQUEST_FULFILL_THRESHOLD
    )


async def experience_blocked_for(
    store: Any, request: dict[str, Any], session_id: str
) -> bool:
    """成人向けの依頼で、今の姿・願い・体験の指示に未成年を思わせる目印があるか。

    目印があれば体験の場面は描かない（成人にもある見た目の特徴は目印にしない）。
    """
    if not request.get("sensitive"):
        return False
    latest = await store.get_latest_history(session_id)
    return has_minor_markers(
        latest.after_description if latest else None,
        str(request.get("wish") or ""),
        str(request.get("experience") or ""),
    )


# 依頼主の設定のうち、未成年の目印を確かめる項目(人物パネルの項目を含む)
_CUSTOMER_SETTING_KEYS = (
    "personality",
    "description",
    "tsf_attitude",
    "memo",
    "knowledge",
    "speech_style",
    "sample_lines",
    "greeting",
)


async def customer_minor_markers(
    store: Any, session_id: str, profile: dict[str, Any], appearance: str
) -> list[str]:
    """成人向けの依頼を作る前に、依頼主の設定と来店時の姿にある未成年の目印を返す。

    設定は性格・経歴の言い回し(子どもっぽい性格・子どもの頃など)を目印にしない。
    姿は願い・体験の指示と同じく除外なしで見る。
    """
    panel = await store.get_protagonist_profile(session_id) or {}
    settings = [
        str(source.get(key) or "")
        for source in (profile, panel)
        for key in _CUSTOMER_SETTING_KEYS
    ]
    interests = panel.get("interests")
    if isinstance(interests, list):
        settings.extend(str(item) for item in interests)
    markers = find_minor_markers(*settings, character_setting=True)
    markers += [m for m in find_minor_markers(appearance) if m not in markers]
    return markers


def public_request_view(
    request: dict[str, Any],
    evaluations: list[dict[str, Any]],
    *,
    can_regenerate: bool,
    experience_blocked: bool = False,
) -> dict[str, Any]:
    """フロントへ配信する依頼。伏せた好みの本文は一度満たされるまで送らない。

    experience_blocked なら体験の場面の指示を送らず、描かないことだけを伝える。
    """
    sensitive = bool(request.get("sensitive"))
    blocked = sensitive and experience_blocked
    scored = scored_evaluations(evaluations)
    revealed: set[str] = set()
    for evaluation in scored:
        revealed.update(str(item) for item in evaluation.get("met_preference_ids", []))
    latest = scored[-1] if scored else None
    current_met = set(latest.get("met_preference_ids", [])) if latest else set()
    reflected_answers = set(latest.get("reflected_answers", [])) if latest else set()
    preferences = request.get("preferences", [])
    # 注目する好みの記録が無い評価(以前の手番)は、満たしていない好みの先頭とみなす
    focus_id = (
        (
            latest.get("focus_preference_id")
            or (focus_preference(preferences, current_met) or {}).get("id")
        )
        if latest
        else None
    )
    return {
        "wish": request["wish"],
        "status": request.get("status") or "active",
        "satisfaction": int(latest.get("satisfaction") or 0) if latest else 0,
        "previous_satisfaction": int(scored[-2].get("satisfaction") or 0)
        if len(scored) >= 2
        else None,
        "threshold": REQUEST_FULFILL_THRESHOLD,
        "fit": latest.get("fit") if latest else None,
        "hint": str(latest.get("hint") or "") if latest else "",
        "focus_preference_id": focus_id,
        "preferences": [
            {
                "id": item["id"],
                "hint": str(item.get("hint") or ""),
                "text": str(item.get("text") or "") if item["id"] in revealed else None,
                "met": item["id"] in current_met,
            }
            for item in preferences
            if item.get("id")
        ],
        "evaluated_turns": len(scored),
        "turn_limit": request.get("turn_limit"),
        "turns_used": len(evaluations),
        "turns_remaining": turns_remaining(request, evaluations),
        "question_limit": int(request.get("question_limit") or 0),
        "questions": [
            {
                "question": str(item.get("question") or ""),
                "answer": str(item.get("answer") or ""),
                "reflected": index in reflected_answers,
                "target_id": item.get("target_id"),
            }
            for index, item in enumerate(request.get("questions", []), start=1)
        ],
        "listening_bonus": int(latest.get("listening_bonus") or 0) if latest else 0,
        "questions_remaining": questions_remaining(request),
        "can_regenerate": can_regenerate,
        "emphasize_hints": bool(request.get("emphasize_hints")),
        "clue_level": normalize_clue_level(request.get("clue_level")),
        "sensitive": sensitive,
        "experience": str(request.get("experience") or "")
        if sensitive and not blocked
        else "",
        "experience_blocked": blocked,
    }


def feeling_context(
    request: dict[str, Any],
    evaluation: dict[str, Any] | None,
    language: str,
    *,
    previous: int | None = None,
) -> str:
    """心境プロンプトに添える依頼ブロック。評価が無ければ願いだけを伝える。

    ほのめかすのは評価が選んだ注目する好みだけにし、画面のヒントと同じ好みを指させる。
    previous(前の手番の満足度)があれば、満足度の上下を反応の明暗に合わせさせる。
    """
    preferences = request.get("preferences", [])
    met_ids = set(evaluation.get("met_preference_ids", [])) if evaluation else set()
    focus = None
    if evaluation:
        focus_id = evaluation.get("focus_preference_id")
        focus = next(
            (item for item in preferences if item.get("id") == focus_id), None
        ) or focus_preference(preferences, met_ids)
    return build_request_feeling_context(
        wish=request["wish"],
        met_texts=[item["text"] for item in preferences if item["id"] in met_ids],
        unmet_texts=[item["text"] for item in preferences if item["id"] not in met_ids],
        fit=evaluation.get("fit") if evaluation else None,
        questions=list(request.get("questions", [])),
        language=language,
        emphasize_hints=bool(request.get("emphasize_hints")),
        focus_text=str(focus.get("text") or "") if focus else None,
        trend=satisfaction_trend(int(evaluation.get("satisfaction") or 0), previous)
        if evaluation
        else None,
    )


def _parses_without_crush_check(raw: str) -> bool:
    """意中の相手の呼び方を除けば、成人向けの依頼として読めるか。"""
    try:
        validate_model_json(GeneratedSensitiveRequest, raw)
    except ValidationError:
        return False
    return True


def experience_feeling_context(request: dict[str, Any], language: str) -> str:
    """体験の場面(成人向けの依頼の行動の手番)の心境に添えるブロック。他の依頼では空。"""
    if not request.get("sensitive"):
        return ""
    return build_experience_feeling_context(wish=request["wish"], language=language)


def experience_image_context(request: dict[str, Any]) -> str:
    """体験の場面の画像指示に添える一文(仕上げた服を残す)。他の依頼では空。"""
    return EXPERIENCE_IMAGE_OUTFIT_RULE if request.get("sensitive") else ""


async def _generate_text(
    system_prompt: str, user_prompt: str, *, novelai_model: str | None
) -> str:
    # 補助判定も本文生成と同じプロバイダ・テキストモデルに従わせる
    result = await llm_service.generate_feeling(
        system_prompt,
        user_prompt,
        novelai_model_override=novelai_model,
        max_tokens=1024,
    )
    record_cost(result.cost_usd)
    return result.content


async def _character_profile(session: PersistedSession) -> dict[str, Any]:
    if session.character_id:
        character = character_manager.get_by_id(session.character_id)
        if character is not None:
            return {
                "name": character.name,
                "pronoun": character.pronoun,
                "gender": character.gender,
                "personality": character.personality,
                "description": character.description,
                "tsf_attitude": character.tsf_attitude,
            }
    metadata = load_custom_session_metadata(session.id) or {}
    return {
        "name": metadata.get("name") or "",
        "pronoun": metadata.get("pronoun") or "",
        "gender": metadata.get("gender") or "",
        "personality": metadata.get("personality") or "",
        "description": metadata.get("description") or "",
        "tsf_attitude": metadata.get("tsf_attitude") or "",
    }


async def _request_profile(session: PersistedSession) -> dict[str, Any]:
    """依頼の生成・質問の答えに使う人物像。TSF への態度は人物パネルの主人公を優先する。"""
    profile = await _character_profile(session)
    panel_profile = await session_store.get_protagonist_profile(session.id) or {}
    if str(panel_profile.get("tsf_attitude") or "").strip():
        profile["tsf_attitude"] = panel_profile["tsf_attitude"]
    return profile


async def session_profile(session_id: str) -> dict[str, Any] | None:
    """セッションの主人公(依頼主)の人物像。サロンの口コミなど、依頼の外でも使う。"""
    session = await session_store.get_session_by_id(session_id)
    if session is None:
        return None
    return await _request_profile(session)


async def generate_customer_text(
    system_prompt: str, user_prompt: str, *, novelai_model: str | None
) -> str:
    """依頼主の言葉を生成する(本文と同じプロバイダー・テキストモデル)。料金は記録する。"""
    return await _generate_text(system_prompt, user_prompt, novelai_model=novelai_model)


class SessionRequestService:
    async def get_request_view(self, session_id: str) -> dict[str, Any] | None:
        request = await session_store.get_session_request(session_id)
        if request is None:
            return None
        session = await session_store.get_session_by_id(session_id)
        evaluations = await session_store.get_request_evaluations(session_id)
        return public_request_view(
            request,
            evaluations,
            can_regenerate=bool(session) and session.transformation_count == 0,
            experience_blocked=await experience_blocked_for(
                session_store, request, session_id
            ),
        )

    async def create_request(
        self,
        session_id: str,
        *,
        language: str,
        turn_limit: int | None = None,
        question_limit: int | None = None,
        emphasize_hints: bool = False,
        clue_level: str | None = None,
        previous_visit: dict[str, Any] | None = None,
        sensitive: bool = False,
        target_body: str | None = None,
        stage: str | None = None,
    ) -> tuple[dict[str, Any], float]:
        """依頼を生成して保存し、(公開ビュー, API 料金 USD) を返す。

        作り直しは最初の着せ替えの前だけ許す。turn_limit が None なら施術の手数は上限なし。
        emphasize_hints なら、心境の中のヒントの一文に目印を付けさせる。
        clue_level はカウンセリングの答えの手掛かりの強さ(None は既定の normal)。
        previous_visit({wish, review})があれば、今の姿を土台にした追加の要望にする。
        sensitive なら成人向けの依頼にする。依頼主の設定か来店時の姿に未成年の目印があれば
        全年齢の依頼にする。モデルが応じず JSON にならなければ、同じプロバイダーで全年齢の
        依頼を作り直す。どちらも公開ビューの sensitive_fallback を True にし、理由を
        sensitive_fallback_reason(minor_markers / generation_failed)に入れる。
        target_body(female / male)は願う体(サロンの来客の種類)。前回の姿のまま来た
        お客様には効かせない(いまの姿の体のまま次を願う)。

        本文の生成が制限つきで NovelAI へ向かう構成では、1 回の呼び出しで生成を 1 回だけ
        試す。JSON にならなければ SessionRequestError(generation_failed)を送出し、
        成人向けの依頼では次に試す段階を next_stage に入れる。呼び出し側は次の操作で
        stage にそれを渡す(成人向け → 動機を自分の憧れに変えた成人向け → 全年齢)。
        """
        if target_body not in ("female", "male") or previous_visit is not None:
            target_body = None
        session = await session_store.get_session_by_id(session_id)
        if session is None:
            raise SessionRequestError("session_not_found", "セッションが見つかりません")
        if session.self_mode:
            raise SessionRequestError(
                "self_mode", "自分自身モードでは依頼を受けられません"
            )
        existing = await session_store.get_session_request(session_id)
        if existing is not None and session.transformation_count > 0:
            raise SessionRequestError(
                "request_locked", "最初の着せ替えの後は依頼を作り直せません"
            )
        profile = await _request_profile(session)
        latest = await session_store.get_latest_history(session_id)
        appearance = (
            (latest.after_description or latest.before_description or "")
            if latest
            else ""
        )
        user_settings = await session_store.get_user_settings()
        novelai_model = user_settings.get("novelai_text_model")
        tracker = begin_cost_tracking()

        # 未成年を思わせる依頼主には、アプリから成人向けの願いを作らない(全年齢に切り替える)
        fallback_reason: str | None = None
        if sensitive:
            markers = await customer_minor_markers(
                session_store, session_id, profile, appearance
            )
            if markers:
                logger.warning(
                    "Adult request skipped for customer: minor markers=%s", markers
                )
                sensitive = False
                fallback_reason = "minor_markers"

        async def generate(system: str, user: str) -> str:
            return await _generate_text(system, user, novelai_model=novelai_model)

        # 願う行為の候補と動機は Python が選ぶ(LLM に任せると穏当な願いに寄り、毎回同じになる)。
        # 候補のどれにするか(異性になるか同性のままか)は、生成が TSF への態度と性格から選ぶ
        motive = pick_sensitive_motive(f"{session_id}:motive")
        desires = (
            pick_sensitive_candidates(
                (target_body,)
                if target_body
                else sensitive_body_options(
                    appearance, returning=previous_visit is not None
                ),
                f"{session_id}:desire",
                motive=motive,
            )
            if sensitive
            else []
        )

        async def generate_request(adult: bool, motive: str) -> GeneratedRequest:
            system_prompt, user_prompt = build_request_generation_prompt(
                profile,
                appearance,
                language,
                previous_visit,
                sensitive=adult,
                desires=desires if adult else None,
                motive=motive,
                target_body=target_body,
            )
            return await generate_validated(
                GeneratedSensitiveRequest if adult else GeneratedRequest,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                context={
                    "crush_partner_words": crush_partner_words(
                        desires, motive, language
                    )
                }
                if adult
                else None,
            )

        if novelai_main_text_limited():
            generated, staged_reason = await self._generate_one_stage(
                generate_request,
                sensitive=sensitive,
                motive=motive,
                stage=stage,
            )
            fallback_reason = fallback_reason or staged_reason
        elif sensitive:
            try:
                generated = await generate_request(True, motive)
            except StructuredOutputError as error:
                generated = None
                if motive == "crush" and _parses_without_crush_check(error.repaired):
                    # 修復しても意中の相手の呼び方だけが合わない: 相手の性別を取り違えたまま
                    # 出さない(男性の体に「彼」など)よう、動機を自分の憧れにして作り直す
                    logger.warning(
                        "Crush wording still off after repair; retrying as self: %s",
                        error,
                    )
                    with contextlib.suppress(StructuredOutputError):
                        generated = await generate_request(True, "self")
                if generated is None:
                    logger.warning(
                        "Sensitive request generation failed; falling back to all-ages: %s",
                        error,
                    )
                    fallback_reason = "generation_failed"
                    generated = await generate_request(False, motive)
        else:
            generated = await generate_request(False, motive)
        experience = (
            generated.experience
            if isinstance(generated, GeneratedSensitiveRequest)
            else None
        )
        saved = await session_store.save_session_request(
            session_id,
            wish=generated.wish,
            preferences=[
                {"id": f"p{index}", "text": item.text, "hint": item.hint}
                for index, item in enumerate(generated.preferences, start=1)
            ],
            language=language,
            turn_limit=normalize_turn_limit(turn_limit),
            question_limit=normalize_question_limit(question_limit),
            emphasize_hints=emphasize_hints,
            clue_level=normalize_clue_level(clue_level),
            sensitive=experience is not None,
            experience=experience,
        )
        view = public_request_view(
            saved,
            [],
            can_regenerate=True,
            experience_blocked=await experience_blocked_for(
                session_store, saved, session_id
            ),
        )
        view["sensitive_fallback"] = fallback_reason is not None
        view["sensitive_fallback_reason"] = fallback_reason
        return view, tracker.total_usd

    @staticmethod
    async def _generate_one_stage(
        generate_request: Any,
        *,
        sensitive: bool,
        motive: str,
        stage: str | None,
    ) -> tuple[GeneratedRequest, str | None]:
        """依頼の生成を 1 回だけ試し、(依頼, 全年齢に切り替えた理由か None) を返す。

        JSON にならなければ、次に試す段階を添えた SessionRequestError を送出する。
        """
        current = stage if sensitive and stage in REQUEST_STAGES else None
        if current is None:
            current = "adult" if sensitive else "all_ages"
        try:
            if current == "all_ages":
                generated = await generate_request(False, motive)
                return generated, "generation_failed" if sensitive else None
            generated = await generate_request(
                True, "self" if current == "self" else motive
            )
            return generated, None
        except StructuredOutputError as error:
            next_stage: str | None = None
            if current == "adult":
                # 意中の相手の呼び方だけが合わないなら、動機を自分の憧れにして作り直す
                wording_only = motive == "crush" and _parses_without_crush_check(
                    error.repaired or error.raw
                )
                next_stage = "self" if wording_only else "all_ages"
            elif current == "self":
                next_stage = "all_ages"
            logger.warning(
                "Request generation failed at stage %s (next=%s): %s",
                current,
                next_stage,
                error,
            )
            raise SessionRequestError(
                "generation_failed",
                "依頼を受け取れませんでした",
                next_stage=next_stage,
            ) from error

    async def ask_question(
        self,
        session_id: str,
        question: str,
        *,
        language: str,
        topic_id: str | None = None,
    ) -> tuple[dict[str, Any], float]:
        """カウンセリングの質問に、本人の口調で答えさせて記録する。

        手掛かりを滲ませる好みは Python が1つ選ぶ(topic_id はプレイヤーが選んだ分類の好み)。
        好みは名指しさせない。(公開ビュー, 料金 USD) を返す。
        """
        session = await session_store.get_session_by_id(session_id)
        if session is None:
            raise SessionRequestError("session_not_found", "セッションが見つかりません")
        request = await session_store.get_session_request(session_id)
        if request is None:
            raise SessionRequestError("request_not_found", "依頼がありません")
        text = _clip(question, REQUEST_QUESTION_MAX)
        if not text:
            raise SessionRequestError("empty_question", "質問を入力してください")
        if questions_remaining(request) <= 0:
            raise SessionRequestError(
                "request_question_limit", "これ以上は質問できません"
            )
        target = question_target(
            request.get("preferences", []), request.get("questions", []), topic_id
        )
        profile = await _request_profile(session)
        user_settings = await session_store.get_user_settings()
        tracker = begin_cost_tracking()
        system_prompt, user_prompt = build_request_question_prompt(
            profile=profile,
            wish=request["wish"],
            target=target,
            previous=request.get("questions", []),
            question=text,
            language=language,
            clue_level=normalize_clue_level(request.get("clue_level")),
            sensitive=bool(request.get("sensitive")),
        )
        raw = await _generate_text(
            system_prompt,
            user_prompt,
            novelai_model=user_settings.get("novelai_text_model"),
        )
        answer = _clip(raw.strip().strip('「」"'), REQUEST_ANSWER_MAX)
        if not answer:
            raise SessionRequestError("answer_failed", "答えを受け取れませんでした")
        saved = await session_store.append_request_question(
            session_id,
            question=text,
            answer=answer,
            target_id=target.get("id") if target else None,
        )
        evaluations = await session_store.get_request_evaluations(session_id)
        view = public_request_view(
            saved or request,
            evaluations,
            can_regenerate=session.transformation_count == 0,
            experience_blocked=await experience_blocked_for(
                session_store, saved or request, session_id
            ),
        )
        return view, tracker.total_usd

    @aux_text_generation
    async def evaluate_turn(
        self,
        request: dict[str, Any],
        *,
        current_look: str,
        instruction: str,
        language: str,
        novelai_model: str | None,
        previous_look: str | None = None,
        look_is_tags: bool = False,
    ) -> dict[str, Any] | None:
        """この手番の姿を評価する。失敗しても手番は止めず None を返す。

        重ね着の記録(WORN_UNDER_LAYERS の行)は見えない下着の在庫なので、評価には渡さない。
        """
        visible_look = split_worn_under_layers(current_look)[0]
        visible_previous = split_worn_under_layers(previous_look or "")[0] or None
        system_prompt, user_prompt = build_request_evaluation_prompt(
            wish=request["wish"],
            preferences=request.get("preferences", []),
            current_look=visible_look,
            instruction=instruction,
            language=language,
            previous_look=visible_previous,
            questions=request.get("questions", []),
            sensitive=bool(request.get("sensitive")),
        )

        async def generate(system: str, user: str) -> str:
            return await _generate_text(system, user, novelai_model=novelai_model)

        try:
            output = await generate_validated(
                RequestEvaluationOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        except Exception as error:
            logger.warning(
                "Request evaluation failed: %s: %s", type(error).__name__, error
            )
            return None
        return evaluation_record(
            output,
            request.get("preferences", []),
            look_text=f"{visible_previous or ''}\n{visible_look}",
            look_is_tags=look_is_tags,
            language=language,
            questions=request.get("questions", []),
        )

    async def stream_reaction_with_evaluation(
        self,
        request: dict[str, Any],
        reaction: RequestReaction,
        *,
        feeling_system: str,
        feeling_user: str,
        current_look: str,
        instruction: str,
        language: str,
        novelai_model: str | None,
        previous_look: str | None = None,
        look_is_tags: bool = False,
        previous_evaluation: dict[str, Any] | None = None,
    ) -> AsyncGenerator[str, None]:
        """この手番の姿の採点と、採点に合った本人の反応を 1 回の生成で作る。

        補助の生成も NovelAI へ向かう構成で、採点(evaluate_turn)と反応を別々に
        呼ばないための経路。反応の本文だけを少しずつ返し、終わったら reaction に本文と
        評価を入れる。採点の JSON が読めなければ評価は None で、反応はそのまま使う。
        feeling_system / feeling_user は依頼のブロックを足す前の心境のプロンプト。
        生成そのものの失敗は呼び出し側へ送る。
        """
        visible_look = split_worn_under_layers(current_look)[0]
        visible_previous = split_worn_under_layers(previous_look or "")[0] or None
        preferences = request.get("preferences", [])
        questions = request.get("questions", [])
        system_prompt, user_prompt = build_request_reaction_prompt(
            feeling_system=feeling_system,
            feeling_user=feeling_user,
            marker=SECTION_MARKER,
            wish=request["wish"],
            preferences=preferences,
            current_look=visible_look,
            instruction=instruction,
            language=language,
            previous_look=visible_previous,
            questions=questions,
            sensitive=bool(request.get("sensitive")),
            emphasize_hints=bool(request.get("emphasize_hints")),
            previous_fit=(previous_evaluation or {}).get("fit"),
            previous_met_count=len(previous_evaluation.get("met_preference_ids", []))
            if previous_evaluation
            else None,
        )
        sections = JsonSectionStream("head")
        async for chunk in llm_service.generate_feeling_stream(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            novelai_model_override=novelai_model,
            max_tokens=REQUEST_REACTION_MAX_TOKENS,
            usage_callback=record_cost,
        ):
            visible = sections.feed(chunk)
            if visible:
                yield visible
        rest = sections.flush()
        if rest:
            yield rest
        reaction.text, raw_evaluation = sections.finish()
        output = validate_optional_json(RequestEvaluationOutput, raw_evaluation)
        if output is None:
            logger.warning("Request evaluation was not readable in the reaction")
            reaction.evaluation = None
            return
        reaction.evaluation = evaluation_record(
            output,
            preferences,
            look_text=f"{visible_previous or ''}\n{visible_look}",
            look_is_tags=look_is_tags,
            language=language,
            questions=questions,
        )


session_request_service = SessionRequestService()
