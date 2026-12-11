"""AI箱庭モードのテキスト生成(出来事・一言・変身のタグ変換と反応)。

本文生成と同じプロバイダ・テキストモデルを使い、別のプロバイダへは切り替えない。
生成に失敗したら定型の出来事・一言に落とす(変身のタグ変換と、書き手が指示した
出来事だけは失敗を返す)。
"""

from __future__ import annotations

import json
import logging
import random
import re
from dataclasses import dataclass, field, replace
from typing import Any

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
)

from ..consts.adventure_bgm import coerce_bgm_key, get_hakoniwa_event_bgm_keys
from ..consts.hakoniwa import (
    GENERIC_GREETINGS,
    HAKONIWA_ADDRESS_STYLE_DEFAULT,
    HAKONIWA_APPEARANCE_TEXT_MAX,
    HAKONIWA_CONVERT_TAGS_MAX_ATTEMPTS,
    HAKONIWA_EVENT_LINE_TEXT_MAX,
    HAKONIWA_EVENT_LINES_MAX,
    HAKONIWA_EVENT_LOOK_DESC_MAX,
    HAKONIWA_EVENT_NARRATION_MAX,
    HAKONIWA_EVENT_TITLE_MAX,
    HAKONIWA_GENDER_LABEL_MAX,
    HAKONIWA_GREETING_MAX,
    HAKONIWA_LOCATION_MAP,
    HAKONIWA_PERSONALITY_MAX,
    HAKONIWA_PLAYER_PARTNER,
    HAKONIWA_RECENT_EVENTS_CONTEXT,
    HAKONIWA_RESIDENT_NAME_MAX,
    HAKONIWA_SCENE_ATTIRES,
    HAKONIWA_TAGS_MAX_LENGTH,
    HAKONIWA_TEMPLATES,
    event_location,
)
from ..consts.hakoniwa_fusion import (
    FUSION_REACTION_TEMPLATES,
    HAKONIWA_FUSION_AGE_MAX,
    HAKONIWA_FUSION_JOB_MAX,
    HAKONIWA_FUSION_PRONOUN_MAX,
    HAKONIWA_FUSION_STORY_MAX,
    HAKONIWA_FUSION_VOICE_MAX,
    HAKONIWA_MEMO_FUSION_GROUPS_MAX,
    HAKONIWA_MEMO_FUSION_NOTE_MAX,
)
from ..consts.hakoniwa_play import (
    CHAT_FALLBACKS,
    HAKONIWA_CHAT_MESSAGE_MAX,
    HAKONIWA_CHAT_REPLY_MAX,
    HAKONIWA_INVITE_LINE_MAX,
    TOUCH_REACTION_TEMPLATES,
    TOUCH_TOLERANT_MOOD,
)
from ..consts.hakoniwa_random import (
    HAKONIWA_RANDOM_AGE_MAX,
    HAKONIWA_RANDOM_JOB_MAX,
    HAKONIWA_RANDOM_PRONOUN_MAX,
)
from . import hakoniwa_play as play
from . import hakoniwa_story as story
from . import hakoniwa_web_search as web_search
from .aux_text_routing import aux_text_generation
from .cost_tracker import record_cost
from .hakoniwa_errors import HakoniwaError
from .hakoniwa_logic import (
    body_gender,
    clean_address_style,
    ensure_gender_token,
    find_resident,
    fusion_originals,
    is_male_in_feminine_form,
    resident_name,
    resident_text,
    set_gender_token,
    settle_event_location,
    stashed_sources,
    tags_gender,
)
from .hakoniwa_prompts import (
    CHAT_REFERENCE_DEPTH,
    DIRECTED_EVENT_RETRY_NOTE,
    RULE_FOCUS_RETRY_NOTE,
    DayEventPlan,
    alteration_prompts,
    appearance_is_risque,
    appearance_tags_prompts,
    chat_reply_prompts,
    chat_turn_prompts,
    confrontation_prompts,
    current_appearance_summary,
    day_events_prompts,
    event_look_prompts,
    event_system_prompt,
    event_user_prompt,
    fusion_member_entries,
    fusion_plan_prompts,
    greeting_prompts,
    invite_event_prompts,
    invite_plan_prompts,
    memo_fusion_prompts,
    memo_look_prompts,
    player_impression_prompts,
    random_residents_prompts,
    rule_look_tags_prompts,
    scene_tags_prompts,
    touch_prompts,
    transform_impression_prompts,
    transform_reaction_prompts,
    transform_tags_prompts,
)
from .hakoniwa_random import name_key
from .hakoniwa_scene import SceneAction
from .hakoniwa_text import SIMPLIFIED_ONLY_CHARS, normalize_output
from .llm_json import (
    extract_json_object,
    generate_validated,
    salvage_json_objects,
    split_prose_and_json,
)
from .llm_service import LLMServiceError, llm_service
from .lmstudio_config import lmstudio_adult_note_scope
from .providers import novelai_aux_text_limited, text_attempts

logger = logging.getLogger(__name__)


async def _generate_text(
    system_prompt: str,
    user_prompt: str,
    *,
    novelai_model: str | None,
    max_tokens: int = 1400,
) -> str:
    # 本文生成と同じプロバイダ・テキストモデルに従わせる(料金は記録する)
    result = await llm_service.generate_feeling(
        system_prompt,
        user_prompt,
        novelai_model_override=novelai_model,
        max_tokens=max_tokens,
    )
    record_cost(result.cost_usd)
    return result.content


# --- 出来事の検証 ---


def _norm_name(name: str) -> str:
    """名前の照合用に空白(全角を含む)を取り除く。"""
    return "".join(str(name or "").split())


def _within_one_edit(written: str, name: str) -> bool:
    """1 文字の置き換え・抜け・余りまでの違いか。"""
    if abs(len(written) - len(name)) > 1:
        return False
    index = 0
    while index < len(written) and index < len(name) and written[index] == name[index]:
        index += 1
    if len(written) == len(name):
        return written[index + 1 :] == name[index + 1 :]
    longer, shorter = (written, name) if len(written) > len(name) else (name, written)
    return longer[index + 1 :] == shorter[index:]


def _is_miswritten(written: str, name: str) -> bool:
    """written が name の書き損じと見なせるか。

    空白を除いて 1 文字違い(高瀬 葉 / 高瀬 葵)か、姓・名の片方が同じでもう片方だけが
    違う・欠けている(高瀬 葉子 / 高瀬 葵、葵 / 高瀬 葵)ものを書き損じとする。
    """
    a = _norm_name(written).casefold()
    b = _norm_name(name).casefold()
    if not a or not b:
        return False
    if max(len(a), len(b)) >= 3 and _within_one_edit(a, b):
        return True
    tokens = [token.casefold() for token in str(name).split()]
    if len(tokens) < 2:
        return False
    first, last = tokens[0], tokens[-1]
    if a in (first, last):
        return True
    # 同じ姓(名)に続く部分の長さが大きく違うもの(高瀬さんのお母さん)は別人として扱う
    if abs(len(a) - len(b)) > 1:
        return False
    return (len(first) >= 2 and a.startswith(first)) or (
        len(last) >= 2 and a.endswith(last)
    )


def _cast_name(written: str, allowed: list[str], known: Any = None) -> str | None:
    """生成が書いた名前を allowed の名前へ対応づける。対応づけられなければ None。

    一致しない名前は、書き損じと見なせる相手が allowed に 1 人だけのときに、その名前として
    読む(相手が 2 人以上なら決めない)。known にある別の人物の名前そのものは読み替えない
    (その場にいない住民の台詞を、名前の似た住民のものにしないため)。
    """
    key = _norm_name(written)
    for name in allowed:
        if _norm_name(name) == key:
            return name
    others = {_norm_name(name) for name in known or [] if isinstance(name, str)}
    if key in others:
        return None
    candidates = [name for name in allowed if _is_miswritten(written, name)]
    return candidates[0] if len(candidates) == 1 else None


def _cast_context(
    state: dict[str, Any],
    language: str,
    names: list[str],
    *,
    speakers: list[str] | None = None,
) -> dict[str, Any]:
    """EventOutput の検証へ渡す文脈。known は世界の住民とプレイヤーの名前(_cast_name 参照)。"""
    known = [
        resident_name(resident, language) for resident in state.get("residents") or []
    ]
    player = play.player_name(state)
    if player:
        known.append(player)
    context: dict[str, Any] = {"names": names, "known": known}
    if speakers:
        context["speakers"] = speakers
    return context


class _Line(BaseModel):
    speaker: str
    text: str = Field(min_length=1)


class EventOutput(BaseModel):
    """生成された出来事。話者と参加者は context の names と一致しなければならない。

    名前の書き損じは、相手が 1 人に決まるときだけ住民の名前として読む(_cast_name)。
    """

    title: str = Field(min_length=1)
    narration: str = Field(min_length=10)
    lines: list[_Line] = Field(min_length=1, max_length=HAKONIWA_EVENT_LINES_MAX)
    participants: list[str] | None = None
    # 出来事の場所の id。一覧に無ければ Python が無視して起きたエリアにする
    location: Any = None
    mood_delta: dict[str, Any] = Field(default_factory=dict)
    affinity_delta: Any = 0
    # 性的な行為をした組(名前の組)。形が崩れていても修復は起こさず、Python で照合して捨てる
    intimate_pairs: Any = None
    # 出来事を見せる間の BGM のキー。候補に無ければ None(ふだんの曲のまま)にし、修復を起こさない
    bgm: str | None = None
    # 変身の反応で、本人のプレイヤーへの好感度の動きも書かせたときの値(形が崩れていれば 0)
    player_delta: Any = None

    @field_validator("bgm", mode="before")
    @classmethod
    def _bgm_key(cls, value: Any) -> str | None:
        return coerce_bgm_key(value, get_hakoniwa_event_bgm_keys())

    @field_validator("lines")
    @classmethod
    def _speakers_in_cast(cls, lines: list[_Line], info: ValidationInfo) -> list[_Line]:
        # speakers があれば住民以外(誘いを受けたプレイヤー)の話し手も許す
        context = info.context or {}
        allowed = list(context.get("speakers") or context.get("names") or [])
        if not allowed:
            return lines
        names = {_norm_name(name) for name in allowed}
        for line in lines:
            if _norm_name(line.speaker) in names:
                continue
            name = _cast_name(line.speaker, allowed, context.get("known"))
            if name is None:
                raise ValueError(
                    f"speaker '{line.speaker}' is not one of {sorted(names)}"
                )
            logger.info("Hakoniwa speaker '%s' read as '%s'", line.speaker, name)
            line.speaker = name
        return lines

    @field_validator("participants")
    @classmethod
    def _participants_match(
        cls, participants: list[str] | None, info: ValidationInfo
    ) -> list[str] | None:
        context = info.context or {}
        allowed = list(context.get("names") or [])
        names = {_norm_name(name) for name in allowed}
        if participants is None or not names:
            return participants
        written = {
            _norm_name(_cast_name(item, allowed, context.get("known")) or item)
            for item in participants
        }
        if written != names:
            raise ValueError(f"participants must be exactly {sorted(names)}")
        return participants


def _int_delta(value: Any, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return 0


def _event_from_output(
    output: EventOutput,
    group: tuple[dict[str, Any], ...],
    language: str,
    *,
    mood_range: int = 20,
    player_name: str | None = None,
) -> dict[str, Any]:
    """player_name があれば、その名前の台詞は話し手 "player"(プレイヤー)にする。"""
    id_by_name = {
        _norm_name(resident_name(resident, language)): resident["id"]
        for resident in group
    }
    speaker_ids = dict(id_by_name)
    if player_name:
        speaker_ids.setdefault(_norm_name(player_name), HAKONIWA_PLAYER_PARTNER)
    mood_delta = {
        id_by_name[_norm_name(name)]: _int_delta(value, -mood_range, mood_range)
        for name, value in output.mood_delta.items()
        if _norm_name(name) in id_by_name
    }
    return {
        "title": normalize_output(output.title.strip(), language)[
            :HAKONIWA_EVENT_TITLE_MAX
        ],
        "narration": normalize_output(output.narration.strip(), language)[
            :HAKONIWA_EVENT_NARRATION_MAX
        ],
        "lines": [
            {
                "speaker": speaker_ids[_norm_name(line.speaker)],
                "text": normalize_output(line.text.strip(), language)[
                    :HAKONIWA_EVENT_LINE_TEXT_MAX
                ],
            }
            for line in output.lines
        ],
        "participants": [resident["id"] for resident in group],
        "mood_delta": mood_delta,
        "affinity_delta": _int_delta(output.affinity_delta, -15, 15)
        if len(group) >= 2
        else 0,
        "source": "llm",
        **({"bgm": output.bgm} if output.bgm else {}),
        **_intimate_pairs(output.intimate_pairs, id_by_name),
    }


def _intimate_pairs(raw: Any, id_by_name: dict[str, str]) -> dict[str, Any]:
    """LLM の intimate_pairs を参加者の住民 id の組にする。照合できない組は捨てる。"""
    pairs: list[list[str]] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, list | tuple) or len(item) != 2:
            continue
        ids = [id_by_name.get(_norm_name(str(name))) for name in item]
        if ids[0] and ids[1] and ids[0] != ids[1] and sorted(ids) not in pairs:
            pairs.append(sorted(ids))
    return {"intimate_pairs": pairs} if pairs else {}


# --- 定型の出来事 ---


def _lang(language: str) -> str:
    return "ja" if language == "ja" else "en"


def _instantiate(
    template: dict[str, Any], keys: dict[str, dict[str, Any]], language: str
) -> dict[str, Any]:
    names = {key: resident_name(resident, language) for key, resident in keys.items()}
    return {
        "title": template["title"],
        "narration": template["narration"].format(**names),
        "lines": [
            {"speaker": keys[speaker]["id"], "text": text.format(**names)}
            for speaker, text in template["lines"]
            if speaker in keys
        ],
        "participants": [resident["id"] for resident in keys.values()],
        "mood_delta": {
            keys[key]["id"]: int(value)
            for key, value in template.get("mood_delta", {}).items()
            if key in keys
        },
        "affinity_delta": int(template.get("affinity_delta", 0))
        if len(keys) >= 2
        else 0,
        "source": "template",
    }


def is_swap_group(state: dict[str, Any], group: tuple[dict[str, Any], ...]) -> bool:
    pair = state.get("swap_pair")
    return (
        "swap" in state.get("active_rules", [])
        and bool(pair)
        and len(group) == 2
        and {group[0]["id"], group[1]["id"]} == set(pair)
    )


def template_event(
    state: dict[str, Any],
    group: tuple[dict[str, Any], ...],
    language: str,
    rng: random.Random,
    *,
    recent_titles: set[str] | None = None,
) -> dict[str, Any]:
    """定型の出来事。人数で候補を変え、入れ替わりの当事者なら専用の定型を優先する。"""
    templates = HAKONIWA_TEMPLATES[_lang(language)]
    if len(group) == 1:
        candidates = list(templates["solo"])
        weights = [1.0] * len(candidates)
    elif len(group) >= 3:
        candidates = list(templates["trio"])
        weights = [1.0] * len(candidates)
    else:
        candidates = list(templates["pair"])
        weights = [1.0] * len(candidates)
        if is_swap_group(state, group):
            candidates = list(templates["swap"]) + candidates
            weights = [3.0] * len(templates["swap"]) + weights
        if story.is_investigation_group(state, group):
            candidates = list(templates["investigation"]) + candidates
            weights = [3.0] * len(templates["investigation"]) + weights
    if recent_titles:
        filtered = [
            (item, weight)
            for item, weight in zip(candidates, weights, strict=True)
            if item["title"] not in recent_titles
        ]
        if filtered:
            candidates = [item for item, _ in filtered]
            weights = [weight for _, weight in filtered]
    template = rng.choices(candidates, weights=weights, k=1)[0]
    if template in templates.get("investigation", []):
        # 調査の定型は調べ役を {a} にする
        lead = story.investigator(state)
        group = tuple(
            sorted(group, key=lambda item: item["id"] != (lead or {}).get("id"))
        )
    keys = dict(zip(("a", "b", "c"), group, strict=False))
    return _instantiate(template, keys, language)


def transform_reaction_template(
    target: dict[str, Any],
    bystanders: list[dict[str, Any]],
    language: str,
    *,
    reality: bool = False,
) -> dict[str, Any]:
    templates = HAKONIWA_TEMPLATES[_lang(language)]
    key = "reality" if reality else "reaction"
    if bystanders:
        return _instantiate(
            templates[key][0],
            {"target": target, "other": bystanders[0]},
            language,
        )
    return _instantiate(templates[f"{key}_solo"][0], {"target": target}, language)


def fusion_reaction_template(
    target: dict[str, Any], bystanders: list[dict[str, Any]], language: str
) -> dict[str, Any]:
    """融合の直後の定型の場面(target は融合した住民)。"""
    templates = FUSION_REACTION_TEMPLATES[_lang(language)]
    if bystanders:
        return _instantiate(
            templates["fusion"], {"target": target, "other": bystanders[0]}, language
        )
    return _instantiate(templates["fusion_solo"], {"target": target}, language)


# --- 生成 ---


async def generate_event(
    state: dict[str, Any],
    group: tuple[dict[str, Any], ...],
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
    rule_focus_rule_id: str | None = None,
    others_today: list[list[str]] | None = None,
    recent_titles: set[str] | None = None,
    area_id: str | None = None,
    arc_focus_id: str | None = None,
    arc_climax: bool = False,
    intervention: str | None = None,
    include_theme: bool = True,
    use_web_search: bool = False,
) -> dict[str, Any]:
    """出来事を1件生成する。失敗したら定型の出来事にする(例外は投げない)。

    自作の掟を中心にする出来事だけ、検証に落ちたら指示を再掲してもう一度だけ生成する。
    """
    names = [resident_name(resident, language) for resident in group]
    system_prompt = event_system_prompt(group, state, language, nsfw=nsfw)
    user_prompt = event_user_prompt(
        state,
        group,
        language,
        nsfw=nsfw,
        rule_focus_rule_id=rule_focus_rule_id,
        others_today=others_today,
        area_id=area_id,
        arc_focus_id=arc_focus_id,
        arc_climax=arc_climax,
        intervention=intervention,
        include_theme=include_theme,
    )

    async def generate(system: str, user: str) -> str:
        return await _generate_text(system, user, novelai_model=novelai_model)

    @aux_text_generation
    async def plan_search(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=250
        )

    search = (
        await web_search.lookup(state, group, language, plan_search)
        if use_web_search
        else None
    )
    if search:
        system_prompt += web_search.REFERENCE_RULE
        user_prompt += search.prompt(daily=True)

    attempts = text_attempts(2) if rule_focus_rule_id else 1
    for attempt in range(attempts):
        prompt = user_prompt if attempt == 0 else user_prompt + RULE_FOCUS_RETRY_NOTE
        try:
            output = await generate_validated(
                EventOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=prompt,
                context=_cast_context(state, language, names),
            )
            event = _event_from_output(output, group, language)
            if search:
                event["web_search"] = search.for_output(generated=True)
            return settle_event_location(event, area_id, output.location)
        except Exception as error:
            logger.warning(
                "Hakoniwa event generation failed: %s: %s", type(error).__name__, error
            )
    event = template_event(state, group, language, rng, recent_titles=recent_titles)
    event["area"] = area_id
    if search:
        event["web_search"] = search.for_output(generated=False)
    return event


# 1日ぶんの出来事をまとめて書かせるときの出力の上限(出来事1件あたりの目安の3件ぶん)
DAY_EVENTS_MAX_TOKENS = 3600


def _assign_day_events(
    items: list[dict[str, Any]],
    plans: list[DayEventPlan],
    language: str,
    state: dict[str, Any],
) -> dict[int, EventOutput]:
    """まとめて生成された出来事を、割り当て(主役の組)に対応づける。

    同じ順番の組で検証し、合わなければ、まだ埋まっていない別の組で検証する
    (順番を入れ替えて書かれても拾う)。どの組にも合わない要素は捨てる。
    """
    names = [
        [resident_name(resident, language) for resident in plan.group] for plan in plans
    ]
    assigned: dict[int, EventOutput] = {}
    for position, item in enumerate(items):
        order = [position, *(i for i in range(len(plans)) if i != position)]
        for index in order:
            if index >= len(plans) or index in assigned:
                continue
            try:
                assigned[index] = EventOutput.model_validate(
                    item, context=_cast_context(state, language, names[index])
                )
            except ValidationError:
                continue
            break
    return assigned


async def generate_day_events(
    state: dict[str, Any],
    plans: list[DayEventPlan],
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
    intervention: str | None = None,
    recent_titles: set[str] | None = None,
    news_index: int | None = None,
) -> list[dict[str, Any]]:
    """その日の出来事を 1 回の生成でまとめて作る(割り当てと同じ順で返す)。

    1 回の操作で NovelAI へ送る文章を 1 回にするための経路。読めた要素だけを使い、
    欠けた・検証に落ちた出来事は定型にする。やり直しも修復もしない(例外は投げない)。

    news_index は現実の話題を混ぜる出来事の番号。検索語を LLM に作らせると 2 回目の
    生成になるので、補助の生成も NovelAI へ向かう構成では固定の話題の一覧から選ぶ。
    """
    if not plans:
        return []
    search = None
    if news_index is not None and 0 <= news_index < len(plans):
        if novelai_aux_text_limited():
            search = await web_search.lookup_fixed_topic(state, language, rng)
        else:

            @aux_text_generation
            async def plan_search(system: str, user: str) -> str:
                return await _generate_text(
                    system, user, novelai_model=novelai_model, max_tokens=250
                )

            search = await web_search.lookup(
                state, plans[news_index].group, language, plan_search
            )
    if search and news_index is not None:
        plans = list(plans)
        plans[news_index] = replace(
            plans[news_index], reference=search.prompt(daily=True)
        )
    system_prompt, user_prompt = day_events_prompts(
        state, plans, language, nsfw=nsfw, intervention=intervention
    )
    if search:
        system_prompt += web_search.REFERENCE_RULE
    try:
        raw = await _generate_text(
            system_prompt,
            user_prompt,
            novelai_model=novelai_model,
            max_tokens=DAY_EVENTS_MAX_TOKENS,
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa day generation failed: %s: %s", type(error).__name__, error
        )
        raw = ""
    assigned = _assign_day_events(
        salvage_json_objects(raw, "events"), plans, language, state
    )
    if raw and len(assigned) < len(plans):
        logger.warning(
            "Hakoniwa day generation gave %d of %d events; the rest use templates",
            len(assigned),
            len(plans),
        )
    used_titles = set(recent_titles or ())
    events: list[dict[str, Any]] = []
    for index, plan in enumerate(plans):
        output = assigned.get(index)
        if output is not None:
            event = settle_event_location(
                _event_from_output(output, plan.group, language),
                plan.area_id,
                output.location,
            )
        else:
            event = template_event(
                state, plan.group, language, rng, recent_titles=used_titles
            )
            event["area"] = plan.area_id
        if search and index == news_index:
            event["web_search"] = search.for_output(generated=output is not None)
        used_titles.add(event["title"])
        events.append(event)
    return events


async def generate_directed_event(
    state: dict[str, Any],
    group: tuple[dict[str, Any], ...],
    instruction: str,
    language: str,
    *,
    novelai_model: str | None,
    nsfw: bool,
    area_id: str | None,
    location_id: str | None = None,
    previous_event: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """書き手が指示した出来事を1件生成する。

    location_id はプレイヤーが決めた場所(無ければ内容に合う場所を生成が選ぶ)。
    previous_event は続きを指示した元の出来事。直前の場面として渡し、生成が場所を
    示さなければ同じ場所で続ける。

    指示を無視した場面を積まないよう、定型の出来事には落とさない。検証に落ちたら指示を
    再掲してもう一度だけ生成し、それも落ちたら event_generation_failed を投げる
    (本文の生成が制限つきで NovelAI へ向かう構成では、やり直さずに 1 回で投げる)。
    """
    names = [resident_name(resident, language) for resident in group]
    system_prompt = event_system_prompt(
        group, state, language, nsfw=nsfw, directed=True
    )
    user_prompt = event_user_prompt(
        state,
        group,
        language,
        nsfw=nsfw,
        area_id=area_id,
        include_theme=False,
        directed_instruction=instruction,
        location_id=location_id,
        continues_event=previous_event,
    )
    stay = event_location(previous_event)["id"] if previous_event else None

    async def generate(system: str, user: str) -> str:
        return await _generate_text(system, user, novelai_model=novelai_model)

    provider_message: str | None = None
    for attempt in range(text_attempts(2)):
        prompt = (
            user_prompt if attempt == 0 else user_prompt + DIRECTED_EVENT_RETRY_NOTE
        )
        try:
            output = await generate_validated(
                EventOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=prompt,
                context=_cast_context(state, language, names),
            )
        except Exception as error:
            logger.warning(
                "Hakoniwa directed event generation failed: %s: %s",
                type(error).__name__,
                error,
            )
            # 提供元の失敗(枠切れ・混雑など)は、指示の文を変えても直らないので理由を出す
            if isinstance(error, LLMServiceError) and error.user_message:
                provider_message = error.user_message
                if not error.retryable:
                    break
            else:
                provider_message = None
            continue
        event = _event_from_output(output, group, language)
        return settle_event_location(
            event, area_id, location_id or output.location, fallback=stay
        )
    raise HakoniwaError(
        "event_generation_failed",
        provider_message
        or "出来事を生成できませんでした。指示の文を変えてお試しください",
    )


def recent_titles(state: dict[str, Any]) -> set[str]:
    return {
        str(event.get("title") or "")
        for event in state["events"][-HAKONIWA_RECENT_EVENTS_CONTEXT:]
    }


_GREETING_QUOTES = "「」『』\"'“”"


def _clean_greeting(raw: str) -> str | None:
    text = " ".join(str(raw or "").split()).strip(_GREETING_QUOTES + " ")
    if not text:
        return None
    return text[:HAKONIWA_GREETING_MAX]


def greeting_fallback(
    resident: dict[str, Any], language: str, rng: random.Random
) -> str:
    greetings = (
        resident_text(resident, language)["greetings"]
        or GENERIC_GREETINGS[_lang(language)]
    )
    return rng.choice(greetings)


async def generate_greeting(
    state: dict[str, Any],
    resident: dict[str, Any],
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, str]:
    """住民の一言。失敗したら定型の一言にする。"""
    system_prompt, user_prompt = greeting_prompts(state, resident, language, nsfw=nsfw)
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=300
        )
        cleaned = _clean_greeting(raw)
        if cleaned:
            return {"text": normalize_output(cleaned, language), "source": "llm"}
    except Exception as error:
        logger.warning(
            "Hakoniwa greeting generation failed: %s: %s", type(error).__name__, error
        )
    return {"text": greeting_fallback(resident, language, rng), "source": "template"}


_TAG_CHARS = re.compile(r"^[A-Za-z0-9 ,.\-'()/:_]+$")
_JAPANESE_CHARS = re.compile(r"[぀-ヿ㐀-鿿ｦ-ﾟ]")


def clean_tags(raw: str) -> str | None:
    """LLM の応答を英語のタグ列に整える。英語のタグでなければ None。"""
    text = str(raw or "").strip()
    if not text:
        return None
    line = text.splitlines()[0].strip().strip("`\"' ")
    if line.lower().startswith("tags:"):
        line = line[5:].strip()
    if not line or not _TAG_CHARS.match(line):
        return None
    tags = [tag.strip() for tag in line.split(",") if tag.strip()]
    if not tags:
        return None
    return _join_within_limit(tags)


def _join_within_limit(tags: list[str]) -> str:
    """タグをつなげる。長さの上限を超える分は、タグの途中で切らずに後ろから落とす。"""
    kept: list[str] = []
    length = 0
    for tag in tags:
        added = len(tag) + (2 if kept else 0)
        if length + added > HAKONIWA_TAGS_MAX_LENGTH:
            break
        kept.append(tag)
        length += added
    return ", ".join(kept)


def needs_tag_expansion(text: str) -> bool:
    """日本語の文章ならタグへの変換が要る(英語のタグはそのまま使う)。"""
    return bool(_JAPANESE_CHARS.search(str(text or "")))


@aux_text_generation
async def convert_change_to_tags(
    instruction: str, base_tags: str, *, novelai_model: str | None
) -> str | None:
    """変身の指定文と今のタグから、変身後の姿の全タグを作る。失敗したら None。"""
    system_prompt, user_prompt = transform_tags_prompts(instruction, base_tags)
    for _ in range(text_attempts(HAKONIWA_CONVERT_TAGS_MAX_ATTEMPTS, aux=True)):
        try:
            with lmstudio_adult_note_scope():
                raw = await _generate_text(
                    system_prompt,
                    user_prompt,
                    novelai_model=novelai_model,
                    max_tokens=400,
                )
        except Exception as error:
            logger.warning(
                "Hakoniwa tag conversion failed: %s: %s", type(error).__name__, error
            )
            continue
        tags = clean_tags(raw)
        if tags:
            return tags
    return None


# 掟の見た目のタグから外す、人物そのものの性別・人数のタグ
_PERSON_TAG = re.compile(
    r"^(?:\d*\+?(?:girl|boy)s?|solo|multiple (?:girls|boys)|woman|man|female|male)$",
    re.IGNORECASE,
)


def clean_look_tags(raw: str) -> str | None:
    """掟の見た目のタグを整える(英語のタグだけ・人物の性別と人数のタグは外す)。"""
    tags = clean_tags(raw)
    if not tags:
        return None
    kept = [
        tag.strip() for tag in tags.split(",") if not _PERSON_TAG.match(tag.strip())
    ]
    return ", ".join(kept) or None


def _manual_tag_list(raw: str) -> list[str]:
    """プレイヤーが手で書いたタグを分ける。改行もカンマと同じに扱い、切り詰めずに断る。"""
    text = ", ".join(line.strip() for line in str(raw or "").splitlines())
    tags = [tag.strip() for tag in text.split(",") if tag.strip()]
    if not tags or not all(_TAG_CHARS.match(tag) for tag in tags):
        raise HakoniwaError(
            "invalid_tags",
            "タグは英語(半角の英数字と記号)のカンマ区切りで書いてください",
        )
    if len(", ".join(tags)) > HAKONIWA_TAGS_MAX_LENGTH:
        raise HakoniwaError(
            "too_many_tags",
            f"タグが長すぎます({HAKONIWA_TAGS_MAX_LENGTH}文字まで)",
        )
    return tags


def clean_manual_tags(raw: str, gender: str) -> str:
    """プレイヤーが手で書いた住民のタグ(いつもの姿・ドレス姿)を整える。

    性別トークンが無ければ補う(無いと女性寄りに描かれる)。住民の性別と逆の性別トークンは断る。
    """
    tags = ", ".join(_manual_tag_list(raw))
    found = tags_gender(tags)
    if found is not None and found != gender:
        raise HakoniwaError(
            "tags_gender_mismatch",
            "タグの性別(1girl / 1boy)が住民の性別と合っていません",
        )
    return ensure_gender_token(tags, gender)


def clean_manual_look_tags(raw: str) -> str:
    """プレイヤーが手で書いた掟の見た目のタグを整える(人物の性別と人数のタグは外す)。"""
    tags = _manual_tag_list(raw)
    kept = [tag for tag in tags if not _PERSON_TAG.match(tag)]
    if not kept:
        raise HakoniwaError(
            "invalid_tags",
            "掟の見た目のタグには、服装や髪型などの見た目を書いてください",
        )
    return ", ".join(kept)


def clean_manual_memo_tags(raw: str) -> str:
    """プレイヤーが手で直したメモの姿のタグを整える。空なら見た目は変えない("")。

    人物の性別と人数のタグは外す(体の性別は別に選ぶ)。それしか書かれていなければ断る。
    """
    if not str(raw or "").strip():
        return ""
    kept = [tag for tag in _manual_tag_list(raw) if not _PERSON_TAG.match(tag)]
    if not kept:
        raise HakoniwaError(
            "invalid_tags",
            "メモの姿のタグには、服装や体つきなどの見た目を書いてください",
        )
    return ", ".join(kept)


class MemoLookGroupOutput(BaseModel):
    """世界のメモが、本来の性別が同じ住民たちの見た目をどう変えるか。"""

    appearance_tags: str = ""
    body_gender: str | None = None

    @field_validator("appearance_tags", mode="before")
    @classmethod
    def _tags(cls, value: Any) -> str:
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return value if isinstance(value, str) else ""

    @field_validator("body_gender", mode="before")
    @classmethod
    def _body(cls, value: Any) -> str | None:
        return value if value in ("female", "male") else None


class MemoLookOutput(MemoLookGroupOutput):
    """世界のメモが住民の見た目を変えるかの判断(本来の性別ごと)。

    female・male が無く appearance_tags・body_gender だけの出力は、両方の性別に同じ姿とみなす。
    """

    changes_look: bool = False
    female: MemoLookGroupOutput | None = None
    male: MemoLookGroupOutput | None = None

    @field_validator("female", "male", mode="before")
    @classmethod
    def _group(cls, value: Any) -> Any:
        return value if isinstance(value, dict) else None


# 人物を指す語で終わるタグ(beautiful girl など)と、性別の語を含むタグ(female body など)。
# 性別の判定に拾われ、体の性別を変えない姿でも別の性別で描かれるため、メモの姿からは外す
_PERSON_NOUN_TAG = re.compile(
    r"\b(?:girls?|boys?|wom[ae]n|m[ae]n)$|\b(?:fe)?males?\b", re.IGNORECASE
)
# 服の種類を言わない漠然とした服のタグ(women's clothes など)。画像では服として描かれず、
# 変換で住民の服だけが外れて裸に近い姿になるため、メモの姿からは外す(普段の服のまま)
_VAGUE_CLOTHING_TAG = re.compile(
    r"^(?:(?:wom[ae]n'?s?|lad(?:y|ie)s?'?s?|feminine|girl'?s?|casual|everyday|"
    r"normal|regular)\s+)?(?:clothes|clothing|outfit|fashion|wear|attire)$",
    re.IGNORECASE,
)


# 服の下に着る下着のタグ。上に着る服と一緒なら見えないので外す(下着だけなら下着姿の常識)
_UNDERWEAR_TAG = re.compile(
    r"^(?:bra|brassiere|panties|underwear|lingerie|briefs|boxers|boxer briefs)$",
    re.IGNORECASE,
)
_OUTER_CLOTHING_TAG = re.compile(
    r"(?:shirt|blouse|skirt|dress|pants|trousers|jeans|shorts|jacket|coat|sweater|"
    r"cardigan|hoodie|uniform|kimono|yukata|outfit|suit|apron|overalls|leotard)\b",
    re.IGNORECASE,
)


def _memo_group(output: MemoLookGroupOutput | None) -> dict[str, Any] | None:
    if output is None:
        return None
    tags = [
        tag
        for tag in (clean_look_tags(output.appearance_tags) or "").split(", ")
        if tag
        and not _PERSON_NOUN_TAG.search(tag.replace("_", " "))
        and not _VAGUE_CLOTHING_TAG.match(tag.replace("_", " "))
    ]
    if any(_OUTER_CLOTHING_TAG.search(tag) for tag in tags):
        tags = [tag for tag in tags if not _UNDERWEAR_TAG.match(tag)]
    if not tags and output.body_gender is None:
        return None
    return {"tags": ", ".join(tags), "body_gender": output.body_gender}


@aux_text_generation
async def plan_memo_look(
    memo: str, *, novelai_model: str | None
) -> dict[str, dict[str, Any] | None]:
    """世界のメモが住民の見た目を変えるかを本来の性別ごとに判断し、
    {female|male: {tags, body_gender} | None} を返す。

    姿に関わらなければ両方 None。生成に失敗したら HakoniwaError。
    """
    system_prompt, user_prompt = memo_look_prompts(memo)

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=300
        )

    try:
        output = await generate_validated(
            MemoLookOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa memo look plan failed: %s: %s", type(error).__name__, error
        )
        raise HakoniwaError(
            "memo_look_failed",
            "世界のメモが姿に関わるかを確かめられませんでした。もう一度お試しください",
        ) from error
    if not output.changes_look:
        return {"female": None, "male": None}
    if output.female is None and output.male is None:
        # 性別ごとに分けずに答えたときは、全員に同じ姿とみなす
        same = _memo_group(output)
        return {"female": same, "male": same}
    return {"female": _memo_group(output.female), "male": _memo_group(output.male)}


# --- 融合 ---


class FusionPlanOutput(BaseModel):
    """融合した住民の人物像と姿。名前は出させない(割合が最大の住民から引き継ぐ)。

    性別・一人称などの短い項目は、形が崩れていても修復を起こさず Python で決め直す。
    """

    gender: Any = None
    gender_label: Any = None
    age: Any = None
    job: Any = None
    personality: str = Field(min_length=1)
    pronoun: Any = None
    voice: Any = None
    story: str = Field(min_length=1)
    appearance: Any = None
    appearance_tags: str = Field(min_length=1)

    @field_validator("appearance_tags", mode="before")
    @classmethod
    def _tags(cls, value: Any) -> Any:
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return value

    @field_validator("appearance_tags")
    @classmethod
    def _english_tags(cls, value: str) -> str:
        if not clean_tags(value):
            raise ValueError(
                "appearance_tags must be English comma-separated tags on one line"
            )
        return value


# 体の性別と食い違う、性別を表すタグ(元の住民の姿のタグから持ち込まれる)
_OTHER_SEX_TAGS = {
    "female": frozenset({"male focus", "bishounen", "otoko no ko"}),
    "male": frozenset({"female focus", "bishoujo"}),
}
# 人物ではなく、場所・背景・光を表すタグ(立ち絵の土台になるタグには入れない)
_SCENERY_TAG = re.compile(
    r"(?:^|\s)(?:background|backdrop|lighting|interior|exterior|scenery|indoors|"
    r"outdoors|sunlight|foliage)$",
    re.IGNORECASE,
)


# 髪の長さを表す語(長さがぶつかったタグから外す)
_HAIR_LENGTH_WORDS = frozenset(
    {"very", "absurdly", "long", "short", "bob", "cut", "pixie", "hair"}
)


def _hair_length(tag: str) -> str:
    """タグが表す髪の長さ("long" / "short")。長さを決めないタグは空文字。"""
    words = set(tag.replace("_", " ").lower().split())
    long_hair = "long" in words and "hair" in words
    short_hair = ("short" in words and "hair" in words) or bool(
        words & {"bob", "pixie"}
    )
    if long_hair == short_hair:
        return ""
    return "long" if long_hair else "short"


def _one_hair_length(tags: list[str]) -> list[str]:
    """長い髪と短い髪のタグが混ざっていたら、先に書かれた側の長さにそろえる。

    元の住民の髪型を両方とも書いてくることがあり、そのままだと絵ごとに髪の長さが変わる。
    ぶつかった側のタグは長さの語だけを外す(色が付いたタグは色を残す)。
    """
    chosen = next((length for tag in tags if (length := _hair_length(tag))), "")
    result: list[str] = []
    for tag in tags:
        length = _hair_length(tag)
        if not length or length == chosen:
            result.append(tag)
            continue
        rest = [
            word
            for word in tag.replace("_", " ").split()
            if word.lower() not in _HAIR_LENGTH_WORDS
        ]
        recolored = " ".join([*rest, "hair"])
        if rest and recolored.lower() not in {item.lower() for item in tags}:
            result.append(recolored)
    return result


def _fusion_tags(raw: str, gender: str) -> str | None:
    """融合した住民の姿のタグ。人数・性別のタグを外し、体の性別のトークンと solo を先頭に置く。

    体の性別と食い違う性別のタグと、背景・光のタグも外し、髪の長さを1つにそろえる。
    """
    tags = clean_tags(raw)
    if not tags:
        return None
    other_sex = _OTHER_SEX_TAGS.get(gender, frozenset())
    kept = []
    for tag in tags.split(", "):
        plain = tag.replace("_", " ").strip().lower()
        if (
            not plain
            or _PERSON_TAG.match(plain)
            or plain in other_sex
            or _SCENERY_TAG.search(plain)
        ):
            continue
        kept.append(tag)
    kept = _one_hair_length(kept)
    if not kept:
        return None
    return set_gender_token(", ".join(["solo", *kept]), gender)


# 文の中の引用符。話し方の見本などに書かれると、この文を載せた先の生成で、
# 出力の JSON の区切りに書き写されて壊れることがある
_QUOTE_MARKS = str.maketrans("", "", '「」『』"“”')


def _fusion_text(value: Any, limit: int, language: str) -> str:
    text = " ".join(str(value).split()) if isinstance(value, str) else ""
    text = text.replace("」「", "、").replace("』『", "、").translate(_QUOTE_MARKS)
    return _cut_at_sentence(normalize_output(text, language), limit)


def fusion_profile(
    output: FusionPlanOutput,
    *,
    fallback_gender: str,
    fallback_pronoun: str,
    pronouns: set[str],
    instruction: str,
    language: str,
) -> dict[str, str] | None:
    """融合の計画の出力を、住民の定義に使える形へ整える。姿のタグが使えなければ None。

    性別は female / male 以外なら fallback_gender。一人称は、元の住民の一人称(pronouns)か
    指示に出てくる語でなければ fallback_pronoun(体に合わせて変えてしまうのを防ぐ)。
    性別の呼び名は、指示に書かれた語だけを通す。
    """
    gender = output.gender if output.gender in ("female", "male") else fallback_gender
    tags = _fusion_tags(output.appearance_tags, gender)
    if not tags:
        return None
    pronoun = _fusion_text(output.pronoun, HAKONIWA_FUSION_PRONOUN_MAX + 1, language)
    if (
        not pronoun
        or len(pronoun) > HAKONIWA_FUSION_PRONOUN_MAX
        or (pronoun not in pronouns and pronoun not in instruction)
    ):
        pronoun = fallback_pronoun
    label = _fusion_text(output.gender_label, HAKONIWA_GENDER_LABEL_MAX + 1, language)
    if len(label) > HAKONIWA_GENDER_LABEL_MAX or label not in instruction:
        label = ""
    return {
        "gender": gender,
        "gender_label": label,
        "age": _fusion_text(output.age, HAKONIWA_FUSION_AGE_MAX, language),
        "job": _fusion_text(output.job, HAKONIWA_FUSION_JOB_MAX, language),
        "personality": _fusion_text(
            output.personality, HAKONIWA_PERSONALITY_MAX, language
        ),
        "pronoun": pronoun,
        "voice": _fusion_text(output.voice, HAKONIWA_FUSION_VOICE_MAX, language),
        "story": _fusion_text(output.story, HAKONIWA_FUSION_STORY_MAX, language),
        "appearance_text": _fusion_text(
            output.appearance, HAKONIWA_APPEARANCE_TEXT_MAX, language
        ),
        "base_tags": tags,
    }


@aux_text_generation
async def plan_fusion(
    state: dict[str, Any],
    member_ids: list[str],
    outcome: dict[str, Any],
    instruction: str,
    language: str,
    *,
    novelai_model: str | None,
) -> dict[str, str]:
    """融合した住民の人物像と姿を作る(hakoniwa_fusion.fuse_residents の profile)。

    outcome は hakoniwa_fusion.fusion_outcome の結果(割合が最大の住民・住民ごとの割合・
    元の住民の控え)。材料は融合する住民のいまの姿と人物像で、すでに融合している住民も
    いまの1人として混ぜる。生成に失敗したら HakoniwaError(定型の人物像では埋めない)。
    """
    members = [find_resident(state, member_id) for member_id in member_ids]
    main = find_resident(state, outcome["main_id"])
    # 一人称は、控えている住民(重ねた融合の内側も)のものも選べる
    pronouns = {
        str(resident_text(resident, language)["pronoun"])
        for resident in [
            *members,
            *(
                item["resident"]
                for member in members
                for item in stashed_sources(member)
            ),
        ]
    } - {""}
    system_prompt, user_prompt = fusion_plan_prompts(
        fusion_member_entries(state, members, outcome["weights"], language),
        instruction,
        language,
    )

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=1200
        )

    message = "融合した姿を作れませんでした。もう一度お試しください"
    try:
        with lmstudio_adult_note_scope():
            output = await generate_validated(
                FusionPlanOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
    except Exception as error:
        logger.warning(
            "Hakoniwa fusion plan failed: %s: %s", type(error).__name__, error
        )
        raise HakoniwaError("fusion_plan_failed", message) from error
    profile = fusion_profile(
        output,
        fallback_gender=body_gender(state, main),
        fallback_pronoun=str(resident_text(main, language)["pronoun"]),
        pronouns=pronouns,
        instruction=instruction,
        language=language,
    )
    if profile is None:
        raise HakoniwaError("fusion_plan_failed", message)
    return profile


class MemoFusionOutput(BaseModel):
    """世界のメモから読み取った融合の組。組の中身は Python で確かめ、崩れた組は捨てる。"""

    fusions: list[Any] = Field(default_factory=list)

    @field_validator("fusions", mode="before")
    @classmethod
    def _list(cls, value: Any) -> Any:
        return value if isinstance(value, list) else []


def memo_fusion_candidates(state: dict[str, Any], language: str) -> dict[str, str]:
    """世界のメモの融合で名指しできる住民 {名前: 住民 id}。

    融合した住民が控えている元の住民も、元の住民の id で引ける(元に戻したあとも同じ組を
    指せる)。融合した住民の名前(いまの住民も、重ねた融合の内側に控えた住民も)は、元の住民の
    名前と重ならないときだけ足す。
    """
    names: dict[str, str] = {}
    for sources_of in (fusion_originals, stashed_sources):
        for resident in state["residents"]:
            for source in sources_of(resident):
                original = source["resident"]
                names.setdefault(resident_name(original, language), str(original["id"]))
    for resident in state["residents"]:
        names.setdefault(resident_name(resident, language), str(resident["id"]))
    names.pop("", None)
    return names


def _memo_fusion_weights(raw: list[Any]) -> list[int]:
    """メモに書かれた割合。1つでも正の数でなければ、割合なし(均等)にする。"""
    weights: list[int] = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            return []
        weights.append(max(1, round(value)))
    return weights


def memo_fusion_groups(
    raw: list[Any], candidates: dict[str, str], language: str
) -> list[dict[str, Any]]:
    """読み取った融合の組を、住民 id の組 [{member_ids, weights, note}] に直す。

    一覧に無い名前は外し、2人に満たない組は捨てる。1人の住民は1つの組にだけ入れる。
    """
    by_key = {_norm_name(name): member_id for name, member_id in candidates.items()}
    used: set[str] = set()
    groups: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("members"), list):
            continue
        names = item["members"]
        raw_weights = item.get("weights")
        given = (
            raw_weights
            if isinstance(raw_weights, list) and len(raw_weights) == len(names)
            else []
        )
        member_ids: list[str] = []
        weights: list[Any] = []
        for index, name in enumerate(names):
            member_id = by_key.get(_norm_name(str(name)))
            if not member_id or member_id in used or member_id in member_ids:
                continue
            member_ids.append(member_id)
            if given:
                weights.append(given[index])
        if len(member_ids) < 2:
            continue
        used.update(member_ids)
        note = item.get("note")
        groups.append(
            {
                "member_ids": member_ids,
                "weights": _memo_fusion_weights(weights),
                "note": normalize_output(
                    " ".join(note.split()) if isinstance(note, str) else "", language
                )[:HAKONIWA_MEMO_FUSION_NOTE_MAX],
            }
        )
        if len(groups) >= HAKONIWA_MEMO_FUSION_GROUPS_MAX:
            break
    return groups


@aux_text_generation
async def plan_memo_fusion(
    state: dict[str, Any], language: str, *, novelai_model: str | None
) -> list[dict[str, Any]]:
    """世界のメモに住民どうしを融合させる記述があるかを読み取り、
    融合の組 [{member_ids, weights, note}] を返す(無ければ空)。

    生成に失敗したら HakoniwaError。
    """
    memo = play.world_memo(state)
    candidates = memo_fusion_candidates(state, language)
    if not memo or len(candidates) < 2:
        return []
    system_prompt, user_prompt = memo_fusion_prompts(memo, list(candidates))

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=400
        )

    try:
        output = await generate_validated(
            MemoFusionOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa memo fusion plan failed: %s: %s", type(error).__name__, error
        )
        raise HakoniwaError(
            "memo_fusion_failed",
            "世界のメモの融合を読み取れませんでした。もう一度お試しください",
        ) from error
    return memo_fusion_groups(output.fusions, candidates, language)


@aux_text_generation
async def generate_rule_look_tags(
    name: str, text: str, description: str, *, novelai_model: str | None
) -> str | None:
    """自作の掟(と見た目の説明)から、見た目のタグを作る。失敗したら None。"""
    system_prompt, user_prompt = rule_look_tags_prompts(name, text, description)
    for _ in range(text_attempts(HAKONIWA_CONVERT_TAGS_MAX_ATTEMPTS, aux=True)):
        try:
            raw = await _generate_text(
                system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=200
            )
        except Exception as error:
            logger.warning(
                "Hakoniwa rule look tags failed: %s: %s", type(error).__name__, error
            )
            continue
        tags = clean_look_tags(raw)
        if tags:
            return tags
    return None


@aux_text_generation
async def expand_appearance_tags(
    description: str, gender: str, *, dress: bool, novelai_model: str | None
) -> str | None:
    """住民の外見の説明(日本語の文章)を英語のタグにする。失敗したら None。"""
    system_prompt, user_prompt = appearance_tags_prompts(
        description, gender, dress=dress
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=400
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa appearance expansion failed: %s: %s", type(error).__name__, error
        )
        return None
    return clean_tags(raw)


async def generate_transform_reaction(
    state: dict[str, Any],
    target: dict[str, Any],
    change_text: str,
    bystanders: list[dict[str, Any]],
    language: str,
    *,
    novelai_model: str | None,
    nsfw: bool,
    reality: bool = False,
    fusion: bool = False,
    judge_player: bool = False,
) -> dict[str, Any]:
    """変身の直後の反応の出来事。失敗したら定型の反応にする。

    reality=True は住民の改変の直後で、昔からそうだったように過ごす一場面にする。
    fusion=True は融合の直後で、target は融合した住民(change_text は融合の指示)。
    judge_player=True なら、本人のプレイヤーへの好感度の動きも同じ生成で決めさせ、
    出来事の "player_delta" に入れて返す(年代記に積む前に呼び出し側が取り出す)。
    """
    group = (target, *bystanders)
    names = [resident_name(resident, language) for resident in group]
    system_prompt, user_prompt = transform_reaction_prompts(
        state,
        target,
        change_text,
        bystanders,
        language,
        nsfw=nsfw,
        reality=reality,
        fusion=fusion,
        judge_player=judge_player,
    )

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=900
        )

    try:
        output = await generate_validated(
            EventOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            context=_cast_context(state, language, names),
        )
        event = _event_from_output(output, group, language, mood_range=10)
        event["affinity_delta"] = 0
        if judge_player:
            event["player_delta"] = play.clamp_talk_affinity_delta(output.player_delta)
        return event
    except Exception as error:
        logger.warning(
            "Hakoniwa transform reaction failed: %s: %s", type(error).__name__, error
        )
    if fusion:
        return fusion_reaction_template(target, bystanders, language)
    return transform_reaction_template(target, bystanders, language, reality=reality)


async def generate_confrontation_event(
    state: dict[str, Any],
    language: str,
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, Any] | None:
    """住民が書き手へ呼びかける対面の出来事。失敗したら定型。住民が2人未満なら None。"""
    pair = story.confrontation_pair(state)
    if pair is None:
        return None
    names = [resident_name(resident, language) for resident in pair]
    system_prompt, user_prompt = confrontation_prompts(state, pair, language, nsfw=nsfw)

    async def generate(system: str, user: str) -> str:
        return await _generate_text(system, user, novelai_model=novelai_model)

    try:
        output = await generate_validated(
            EventOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            context=_cast_context(state, language, names),
        )
        event = _event_from_output(output, pair, language)
    except Exception as error:
        logger.warning(
            "Hakoniwa confrontation generation failed: %s: %s",
            type(error).__name__,
            error,
        )
        template = HAKONIWA_TEMPLATES[_lang(language)]["confrontation"][0]
        event = _instantiate(template, {"a": pair[0], "b": pair[1]}, language)
    event["kind"] = "confrontation"
    event["area"] = pair[0].get("current_area")
    return event


# 場面のタグの個数の上限
SCENE_TAGS_MAX_COUNT = 12
# 場面の絵で着せる服(outfits)のタグの上限
SCENE_OUTFIT_TAGS_MAX_COUNT = 8


class _SceneTagsOutput(BaseModel):
    tags: str = Field(min_length=1)
    attire: dict[str, Any] = Field(default_factory=dict)
    # 任意項目。形が崩れていても tags・attire は生かす(使えない値は捨てる)
    outfits: Any = None
    action: Any = None


@dataclass(frozen=True)
class SceneTags:
    """場面の絵の動作・構図のタグと、住民 id ごとのその場面での服装。"""

    tags: str
    attire: dict[str, str]
    # いつもの服でも服装の一覧でもない、その場面で着ている服のタグ(住民 id ごと)
    outfits: dict[str, str] = field(default_factory=dict)
    action: SceneAction | None = None


@aux_text_generation
async def convert_scene_to_tags(
    event: dict[str, Any],
    names: dict[str, str],
    area_label: str,
    *,
    novelai_model: str | None,
    nsfw: bool = False,
) -> SceneTags | None:
    """出来事の山場の動作・表情・構図のタグと、参加者ごとの場面の服装を作る。

    失敗したら None(呼び出し側が定型のタグ・いまの服にする)。服装は一覧にある id だけを残す。
    """
    system_prompt, user_prompt = scene_tags_prompts(event, names, area_label, nsfw=nsfw)

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=400
        )

    try:
        with lmstudio_adult_note_scope():
            output = await generate_validated(
                _SceneTagsOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
    except Exception as error:
        logger.warning(
            "Hakoniwa scene tags failed: %s: %s", type(error).__name__, error
        )
        return None
    tags = clean_tags(output.tags)
    if not tags:
        return None
    id_by_name = {
        _norm_name(names.get(str(resident_id), "")): str(resident_id)
        for resident_id in event.get("participants") or []
    }
    attire = {
        id_by_name[_norm_name(name)]: str(value).strip()
        for name, value in output.attire.items()
        if _norm_name(name) in id_by_name
        and str(value).strip() in HAKONIWA_SCENE_ATTIRES
    }
    outfits: dict[str, str] = {}
    raw_outfits = output.outfits if isinstance(output.outfits, dict) else {}
    for name, value in raw_outfits.items():
        resident_id = id_by_name.get(_norm_name(name))
        cleaned = clean_tags(str(value or "")) if resident_id else None
        if resident_id and cleaned:
            outfits[resident_id] = ", ".join(
                cleaned.split(", ")[:SCENE_OUTFIT_TAGS_MAX_COUNT]
            )
    return SceneTags(
        ", ".join(tags.split(", ")[:SCENE_TAGS_MAX_COUNT]),
        attire,
        outfits,
        _scene_action(output.action, id_by_name),
    )


def _scene_action(raw: Any, id_by_name: dict[str, str]) -> SceneAction | None:
    """LLM の action を住民 id にする。名前が分からない・同じ人・タグが無ければ None。"""
    if not isinstance(raw, dict):
        return None
    tag = clean_tags(str(raw.get("tag") or ""))
    source_id = id_by_name.get(_norm_name(str(raw.get("by") or "")))
    target_id = id_by_name.get(_norm_name(str(raw.get("to") or "")))
    if not tag or not source_id or not target_id or source_id == target_id:
        return None
    return SceneAction(
        tag=tag.split(", ")[0],
        source_id=source_id,
        target_id=target_id,
        mutual=raw.get("mutual") is True,
    )


class _EventLookChange(BaseModel):
    name: str
    tags: str = ""
    description: str = ""

    @field_validator("tags", mode="before")
    @classmethod
    def _tags(cls, value: Any) -> str:
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return value if isinstance(value, str) else ""

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, value: Any) -> str:
        return value if isinstance(value, str) else ""


class _EventLooksOutput(BaseModel):
    changes: list[_EventLookChange] = Field(default_factory=list)


def _same_tags(left: str, right: str) -> bool:
    def normalized(tags: str) -> set[str]:
        return {tag.strip().lower() for tag in tags.split(",") if tag.strip()}

    return normalized(left) == normalized(right)


@aux_text_generation
async def plan_event_looks(
    event: dict[str, Any],
    names: dict[str, str],
    looks: dict[str, str],
    language: str,
    *,
    novelai_model: str | None,
) -> list[dict[str, str]]:
    """出来事の結果として姿が変わった参加者ごとの {resident_id, tags, description}。

    looks は住民 id ごとの出来事の前の姿のタグ。誰の姿も変わらなければ空のリスト。
    タグにできなかった参加者・前と同じタグの参加者は載せない。生成に失敗したら HakoniwaError。
    """
    system_prompt, user_prompt = event_look_prompts(event, names, looks, language)

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=900
        )

    try:
        output = await generate_validated(
            _EventLooksOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa event look plan failed: %s: %s", type(error).__name__, error
        )
        raise HakoniwaError(
            "event_look_failed",
            "出来事で姿が変わったかを確かめられませんでした。もう一度お試しください",
        ) from error
    id_by_name = {
        _norm_name(names.get(str(resident_id), "")): str(resident_id)
        for resident_id in event.get("participants") or []
    }
    fallback = str(event.get("instruction") or event.get("title") or "")
    plan: dict[str, dict[str, str]] = {}
    for change in output.changes:
        resident_id = id_by_name.get(_norm_name(change.name))
        tags = clean_tags(change.tags)
        if resident_id is None or resident_id in plan or not tags:
            continue
        if _same_tags(tags, looks.get(resident_id, "")):
            continue
        description = " ".join(change.description.split()) or fallback
        plan[resident_id] = {
            "resident_id": resident_id,
            "tags": tags,
            "description": normalize_output(description, language)[
                :HAKONIWA_EVENT_LOOK_DESC_MAX
            ],
        }
    return list(plan.values())


# --- タッチ ---


def touch_tone(state: dict[str, Any], resident: dict[str, Any], part: str) -> str:
    """定型の反応の調子。

    胸・腰は 男性の戸惑い → プレイヤーを嫌う → 好き → 際どい姿 → 機嫌が良い → 通常、
    頭は プレイヤーを嫌う → 好き → 男性の戸惑い → 通常 の順。
    """
    tier = play.player_affinity_tier(resident)
    averse = tier in ("hostile", "wary")
    fond = tier in ("friendly", "close")
    if part != "head":
        if is_male_in_feminine_form(state, resident):
            return "confused"
        if averse:
            return "averse"
        if fond:
            return "fond"
        if appearance_is_risque(state, resident):
            return "risque"
        if int(resident.get("mood") or 50) >= TOUCH_TOLERANT_MOOD:
            return "tolerant"
        return "standard"
    if averse:
        return "averse"
    if fond:
        return "fond"
    return "confused" if is_male_in_feminine_form(state, resident) else "standard"


def touch_reaction_template(
    state: dict[str, Any],
    resident: dict[str, Any],
    part: str,
    language: str,
    rng: random.Random,
) -> str:
    pools = TOUCH_REACTION_TEMPLATES[_lang(language)]
    pool = (
        pools.get((part, touch_tone(state, resident, part)))
        or pools[(part, "standard")]
    )
    return rng.choice(pool)


async def generate_touch_reaction(
    state: dict[str, Any],
    resident: dict[str, Any],
    part: str,
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, str]:
    """触られた住民のその場の一言。失敗したら定型。"""
    system_prompt, user_prompt = touch_prompts(
        state, resident, part, language, nsfw=nsfw
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=300
        )
        cleaned = _clean_greeting(raw)
        if cleaned:
            return {"text": normalize_output(cleaned, language), "source": "llm"}
    except Exception as error:
        logger.warning(
            "Hakoniwa touch reaction failed: %s: %s", type(error).__name__, error
        )
    return {
        "text": touch_reaction_template(state, resident, part, language, rng),
        "source": "template",
    }


# --- 会話 ---


_SENTENCE_END = re.compile(r"[。！？!?…」』）)]|\.(?=\s|$)")


def _cut_at_sentence(text: str, limit: int) -> str:
    """limit 字を超える返事を、上限内の最後の文末で切る。文末が無ければ上限で切る。"""
    if len(text) <= limit:
        return text
    head = text[:limit]
    ends = [match.end() for match in _SENTENCE_END.finditer(head)]
    return (head[: ends[-1]] if ends else head).rstrip()


def _clean_chat_reply(raw: str) -> str | None:
    text = re.sub(r"^```\w*\s*|\s*```$", "", str(raw or "").strip()).strip()
    if not text or text.startswith(("{", "[")):
        return None
    if text[0] in '「“"' and text[-1] in '」”"':
        text = text[1:-1].strip()
    if not text:
        return None
    return _cut_at_sentence(text, HAKONIWA_CHAT_REPLY_MAX) or None


def chat_fallback(resident: dict[str, Any], language: str, rng: random.Random) -> str:
    if rng.random() < 0.5:
        return greeting_fallback(resident, language, rng)
    return rng.choice(CHAT_FALLBACKS[_lang(language)])


async def generate_chat_reply(
    state: dict[str, Any],
    resident: dict[str, Any],
    history: list[dict[str, Any]],
    message: str,
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, Any]:
    """住民本人としての会話の返事。失敗したら定型の相槌。"""

    @aux_text_generation
    async def plan_search(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=250
        )

    search = await web_search.lookup(
        state, (resident,), language, plan_search, message=message, history=history
    )
    system_prompt, user_prompt = chat_reply_prompts(
        state, resident, history, message, language, nsfw=nsfw
    )
    if search:
        system_prompt += web_search.REFERENCE_RULE
        if search.metadata.get("status") == "used":
            system_prompt += CHAT_REFERENCE_DEPTH
        user_prompt += search.prompt()
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model
        )
        cleaned = _clean_chat_reply(raw)
        if cleaned:
            return {
                "text": normalize_output(cleaned, language),
                "source": "llm",
                "web_search": search.for_output(generated=True) if search else None,
            }
    except Exception as error:
        logger.warning(
            "Hakoniwa chat reply failed: %s: %s", type(error).__name__, error
        )
    return {
        "text": chat_fallback(resident, language, rng),
        "source": "template",
        "web_search": search.for_output(generated=False) if search else None,
    }


async def generate_chat_turn(
    state: dict[str, Any],
    resident: dict[str, Any],
    history: list[dict[str, Any]],
    message: str,
    language: str,
    rng: random.Random,
    *,
    novelai_model: str | None,
    nsfw: bool,
    invite_kinds: list[str],
    judge_alteration: bool,
) -> dict[str, Any]:
    """会話の返事と、発言についての判断を 1 回の生成で作る。

    1 回の操作で NovelAI へ送る文章を 1 回にするための経路(Web 検索は使わない)。
    戻り値は {text, source, web_search, delta, invite, alteration}。JSON が読めなければ
    返事だけを使い、好感度は動かさず、誘いも変身の指示も無かったものとする。
    返事が使えなければ定型の相槌にし、判断も捨てる。
    """
    none = {"action": "none", "instruction": ""}
    system_prompt, user_prompt = chat_turn_prompts(
        state,
        resident,
        history,
        message,
        language,
        nsfw=nsfw,
        invite_kinds=invite_kinds,
        judge_alteration=judge_alteration,
    )
    cleaned = None
    data: Any = None
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model
        )
        prose, data_raw = split_prose_and_json(raw)
        cleaned = _clean_chat_reply(prose)
        if cleaned and data_raw:
            try:
                data = json.loads(extract_json_object(data_raw))
            except ValueError as error:
                logger.warning("Hakoniwa chat turn data was not usable: %s", error)
    except Exception as error:
        logger.warning("Hakoniwa chat turn failed: %s: %s", type(error).__name__, error)
    if not cleaned:
        return {
            "text": chat_fallback(resident, language, rng),
            "source": "template",
            "web_search": None,
            "delta": 0,
            "invite": None,
            "alteration": none,
        }
    if not isinstance(data, dict):
        data = {}
    alteration = (
        _alteration_from(data.get("alteration"), message) if judge_alteration else None
    )
    return {
        "text": normalize_output(cleaned, language),
        "source": "llm",
        "web_search": None,
        "delta": play.clamp_talk_affinity_delta(data.get("delta")),
        "invite": clean_invite(data, invite_kinds, language) if invite_kinds else None,
        "alteration": alteration or none,
    }


def _parse_impression(raw: str) -> int:
    match = re.search(r"\{.*\}", str(raw or ""), flags=re.DOTALL)
    if not match:
        return 0
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return 0
    if not isinstance(data, dict):
        return 0
    return play.clamp_talk_affinity_delta(data.get("delta"))


@aux_text_generation
async def judge_player_impression(
    state: dict[str, Any],
    resident: dict[str, Any],
    history: list[dict[str, Any]],
    message: str,
    language: str,
    *,
    novelai_model: str | None,
) -> int:
    """プレイヤーの発言で動く、住民のプレイヤーへの好感度(±3)。失敗したら 0。"""
    system_prompt, user_prompt = player_impression_prompts(
        state, resident, history, message, language
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=200
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa player impression failed: %s: %s", type(error).__name__, error
        )
        return 0
    return _parse_impression(raw)


@aux_text_generation
async def judge_transform_impression(
    state: dict[str, Any],
    resident: dict[str, Any],
    history: list[dict[str, Any]],
    instruction: str,
    language: str,
    *,
    novelai_model: str | None,
) -> int:
    """会話の中での変身で動く、住民のプレイヤーへの好感度(±3)。失敗したら 0。"""
    system_prompt, user_prompt = transform_impression_prompts(
        state, resident, history, instruction, language
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=200
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa transform impression failed: %s: %s", type(error).__name__, error
        )
        return 0
    return _parse_impression(raw)


def _parse_alteration(raw: str, message: str) -> dict[str, str] | None:
    match = re.search(r"\{.*\}", str(raw or ""), flags=re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return _alteration_from(data, message)


def _alteration_from(data: Any, message: str) -> dict[str, str] | None:
    """分類の JSON を {action, instruction} にする。形が違えば None。"""
    if not isinstance(data, dict) or data.get("action") not in (
        "transform",
        "clear",
        "none",
    ):
        return None
    instruction = str(data.get("instruction") or "").strip() or message
    if data["action"] == "none":
        return {"action": "none", "instruction": ""}
    return {
        "action": str(data["action"]),
        "instruction": instruction[:HAKONIWA_CHAT_MESSAGE_MAX],
    }


@aux_text_generation
async def classify_chat_alteration(
    state: dict[str, Any],
    resident: dict[str, Any],
    message: str,
    language: str,
    *,
    novelai_model: str | None,
) -> dict[str, str]:
    """会話文が変身・元に戻す指示かを判定する。

    はっきりした言い回しは規則で決め、姿や服に触れているのに決まらない文だけを、
    同じプロバイダで分類させる。分類できなければ通常の会話として扱う(誤って画像を
    生成しないため)。
    """
    detected = play.detect_chat_alteration(message)
    if detected["action"] != "none" or not play.alteration_candidate(message):
        return detected
    look = current_appearance_summary(state, resident) or "the usual look"
    system_prompt, user_prompt = alteration_prompts(
        message, resident_name(resident, language), look
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=200
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa alteration classification failed: %s: %s",
            type(error).__name__,
            error,
        )
        return {"action": "none", "instruction": ""}
    return _parse_alteration(raw, message) or {"action": "none", "instruction": ""}


# --- おまかせの住民(ランダムな住民構成) ---


class _RandomResident(BaseModel):
    name: str = Field(min_length=1)
    gender: str
    age: str = ""
    job: str = ""
    personality: str = Field(min_length=1)
    pronoun: str = ""
    address_style: str = ""
    appearance: str = Field(min_length=1)
    appearance_tags: str = ""

    @field_validator("gender")
    @classmethod
    def _gender(cls, gender: str) -> str:
        if gender not in ("female", "male"):
            raise ValueError("gender must be 'female' or 'male'")
        return gender


class RandomResidentsOutput(BaseModel):
    """生成された住民の構成。人数は context の count、名前は重複と exclude_names を禁じる。"""

    residents: list[_RandomResident] = Field(min_length=1)

    @field_validator("residents")
    @classmethod
    def _count_and_names(
        cls, residents: list[_RandomResident], info: ValidationInfo
    ) -> list[_RandomResident]:
        context = info.context or {}
        count = context.get("count")
        if count and len(residents) != count:
            raise ValueError(f"exactly {count} residents are required")
        used = {name_key(name) for name in context.get("exclude_names") or []}
        for resident in residents:
            key = name_key(resident.name)
            if key in used:
                raise ValueError(f"the name '{resident.name}' is already used")
            used.add(key)
            if context.get("language") == "ja":
                fields = (
                    resident.name,
                    resident.age,
                    resident.job,
                    resident.personality,
                    resident.appearance,
                )
                found = sorted(
                    {char for text in fields for char in text} & SIMPLIFIED_ONLY_CHARS
                )
                if found:
                    raise ValueError(
                        "write natural Japanese, not simplified Chinese "
                        f"(found {''.join(found)} in {resident.name})"
                    )
        return residents


def clean_profile(raw: dict[str, Any], language: str) -> dict[str, str]:
    """住民の定義を整える(長さ・日本語の字形・タグ)。タグが使えなければ空にする。"""
    gender = "male" if raw.get("gender") == "male" else "female"

    def text(key: str, limit: int) -> str:
        value = " ".join(str(raw.get(key) or "").split())
        return normalize_output(value, language)[:limit]

    tags = clean_tags(str(raw.get("base_tags") or raw.get("appearance_tags") or ""))
    return {
        "name": text("name", HAKONIWA_RESIDENT_NAME_MAX),
        "gender": gender,
        "age": text("age", HAKONIWA_RANDOM_AGE_MAX),
        "job": text("job", HAKONIWA_RANDOM_JOB_MAX),
        "personality": text("personality", HAKONIWA_PERSONALITY_MAX),
        "pronoun": text("pronoun", HAKONIWA_RANDOM_PRONOUN_MAX)
        or ("私" if language == "ja" else "I"),
        # 知らない値は既定のくせにする(生成のやり直しはしない)
        "address_style": clean_address_style(raw.get("address_style"))
        or HAKONIWA_ADDRESS_STYLE_DEFAULT,
        "appearance_text": text(
            "appearance_text" if raw.get("appearance_text") else "appearance",
            HAKONIWA_APPEARANCE_TEXT_MAX,
        ),
        "base_tags": ensure_gender_token(tags, gender) if tags else "",
    }


async def generate_random_resident_profiles(
    count: int,
    language: str,
    *,
    exclude_names: list[str],
    novelai_model: str | None,
) -> list[dict[str, str]] | None:
    """住民の構成をテキストモデルで作る。作れなかったら None(定型の組み立てに切り替える)。"""
    system_prompt, user_prompt = random_residents_prompts(
        count, language, exclude_names
    )

    async def generate(system: str, user: str) -> str:
        return await _generate_text(
            system, user, novelai_model=novelai_model, max_tokens=1800
        )

    try:
        output = await generate_validated(
            RandomResidentsOutput,
            generate=generate,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            context={
                "count": count,
                "exclude_names": exclude_names,
                "language": language,
            },
        )
    except Exception as error:
        logger.warning(
            "Hakoniwa random residents failed: %s: %s", type(error).__name__, error
        )
        return None
    return [clean_profile(item.model_dump(), language) for item in output.residents]


# --- 住民からの誘い ---


@aux_text_generation
async def plan_player_invite(
    state: dict[str, Any],
    resident: dict[str, Any],
    history: list[dict[str, Any]],
    message: str,
    language: str,
    kinds: list[str],
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, Any] | None:
    """好感度が高い住民が、会話の返事に添えてプレイヤーを誘うか。

    誘うなら {kind, line, location}。誘わない・失敗したら None(会話は止めない)。
    kinds は出してよい誘いの種類(hakoniwa_invite.invite_options)。
    """
    system_prompt, user_prompt = invite_plan_prompts(
        state, resident, history, message, language, kinds, nsfw=nsfw
    )
    try:
        raw = await _generate_text(
            system_prompt, user_prompt, novelai_model=novelai_model, max_tokens=300
        )
        data = json.loads(extract_json_object(raw))
    except Exception as error:
        logger.warning(
            "Hakoniwa invite planning failed: %s: %s", type(error).__name__, error
        )
        return None
    return clean_invite(data, kinds, language)


def clean_invite(data: Any, kinds: list[str], language: str) -> dict[str, Any] | None:
    """LLM の誘いを整える。種類が出せないもの・台詞が空なら None。"""
    invite = data.get("invite") if isinstance(data, dict) else None
    if not isinstance(invite, dict) or invite.get("kind") not in kinds:
        return None
    line = normalize_output(
        str(invite.get("line") or "").strip().strip("「」\"'“”"), language
    )
    line = " ".join(line.split())[:HAKONIWA_INVITE_LINE_MAX]
    if not line:
        return None
    location = invite.get("location")
    return {
        "kind": str(invite["kind"]),
        "line": line,
        "location": location if location in HAKONIWA_LOCATION_MAP else None,
    }


async def generate_invite_event(
    state: dict[str, Any],
    resident: dict[str, Any],
    invite: dict[str, Any],
    player_gender: str,
    language: str,
    *,
    novelai_model: str | None,
    nsfw: bool,
) -> dict[str, Any]:
    """住民の誘いを受けて、住民とプレイヤーが一緒に過ごす出来事を1件作る。

    定型には落とさない。検証に落ちたらもう一度だけ生成し、それも落ちたら
    event_generation_failed を投げる(本文の生成が制限つきで NovelAI へ向かう構成では、
    やり直さずに 1 回で投げる)。
    """
    name = resident_name(resident, language)
    player = play.player_name(state) or ("あなた" if language == "ja" else "You")
    system_prompt, user_prompt = invite_event_prompts(
        state, resident, invite, player_gender, language, nsfw=nsfw
    )

    async def generate(system: str, user: str) -> str:
        return await _generate_text(system, user, novelai_model=novelai_model)

    area_id = resident.get("current_area")
    for attempt in range(text_attempts(2)):
        prompt = (
            user_prompt if attempt == 0 else user_prompt + DIRECTED_EVENT_RETRY_NOTE
        )
        try:
            output = await generate_validated(
                EventOutput,
                generate=generate,
                system_prompt=system_prompt,
                user_prompt=prompt,
                context=_cast_context(state, language, [name], speakers=[name, player]),
            )
        except Exception as error:
            logger.warning(
                "Hakoniwa invite event generation failed: %s: %s",
                type(error).__name__,
                error,
            )
            continue
        event = _event_from_output(output, (resident,), language, player_name=player)
        # 誘いの出来事の性的な行為はプレイヤーとの間のこと(住民どうしの組は無い)
        event.pop("intimate_pairs", None)
        return settle_event_location(
            event, area_id, invite.get("location") or output.location
        )
    raise HakoniwaError(
        "event_generation_failed",
        "出来事を生成できませんでした。もう一度お試しください",
    )
