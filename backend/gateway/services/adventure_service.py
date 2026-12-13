"""独立アドベンチャーモードの生成と永続化。"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import random
import re
import shutil
import uuid
from collections import defaultdict
from collections.abc import AsyncGenerator, Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

from pydantic import (
    BaseModel,
    ValidationError,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from ..consts.adventure_bgm import (
    BGM_SELECTION_RULES,
    get_bgm_default,
    get_bgm_keys,
    get_bgm_prompt_guide,
)
from ..consts.adventure_inventory import BOUNDARY_AFFECTION_FLOOR
from ..consts.adventure_narration import (
    NARRATION_PRONOUN_DEFAULT,
    NARRATION_PRONOUN_MAX_LENGTH,
    NARRATION_VOICE_DEFAULT,
    NARRATION_VOICES,
)
from ..consts.adventure_partner_portrait import (
    PARTNER_PORTRAIT_FAILED,
    PARTNER_PORTRAIT_GENERATED,
    PARTNER_PORTRAIT_NOT_REQUESTED,
    PARTNER_PORTRAIT_PARTNER_ABSENT,
    PARTNER_PORTRAIT_PENDING,
    PARTNER_PORTRAIT_SCENE_UNCHANGED,
    PARTNER_PORTRAIT_VISUAL_FAILED,
    normalize_partner_portrait_status,
)
from ..consts.adventure_romance import (
    ROMANCE_ALTER_DAYS_MAX,
    ROMANCE_BACKGROUND_CACHE_MAX,
    ROMANCE_MILESTONES,
    ROMANCE_PLAYER_DEFAULT_CHARACTER_ID,
    ROMANCE_SLOTS_PER_DAY,
    ROMANCE_TALK_FALLBACK_DELTA,
)
from ..consts.adventure_speech import (
    PARTNER_SPEECH_STYLE_MAX_LENGTH,
    SPEECH_CUSTOM_MAX_LENGTH,
    SPEECH_STYLE_DEFAULT,
    SPEECH_STYLES,
)
from ..consts.adventure_turns import (
    ADVENTURE_ALTER_TURNS_MAX,
    ADVENTURE_TURNS_DEFAULT,
    ADVENTURE_TURNS_MAX,
    ADVENTURE_TURNS_MIN,
)
from ..consts.companion_avatar import (
    avatar_expression_keys,
    avatar_gesture_keys,
    avatar_resolution_instruction,
    avatar_wardrobe_narrative_instruction,
    avatar_wardrobe_resolution_instruction,
    normalize_avatar_expression,
    normalize_avatar_gesture,
    normalize_avatar_outfit_key,
)
from ..consts.novelai_models import (
    NOVELAI_IMAGE_MODELS,
    resolve_user_image_model,
    supports_character_references,
)
from ..databases.base import async_session_factory
from ..databases.models import AdventureRun, AdventureTurn
from ..settings.config import BASE_DIR, settings
from .adventure_inventory import (
    INVENTORY_NARRATIVE_INSTRUCTION,
    INVENTORY_VISUAL_INSTRUCTION,
    REALITY_PATCH_INSTRUCTION,
    ROMANCE_BOUNDARY_SCORING_INSTRUCTION,
    WORK_WAGE_EVENTS_INSTRUCTION,
    WORLD_EVENTS_INSTRUCTION,
    InventoryActionError,
    apply_item_resolution,
    apply_reality_patch,
    apply_world_events,
    init_inventory_state,
    inventory_enabled,
    item_resolution_narrative_suffix,
    lean_inventory_for_llm,
    npc_states_for_llm,
    public_inventory_view,
    public_npc_states,
    resolve_item_action,
    worn_inventory_items,
)
from .adventure_models import (
    AdventureChoice,
    AdventureDirectorOutput,
    AdventureImagePromptOutput,
    AdventureLookChange,
    AdventureResolutionOutput,
    AdventureRomanceResolutionOutput,
    AdventureSetupOutput,
    AdventureVisualOutput,
    AdventureVisualState,
    _choice_as_dict,
    _choices_preview,
    _default_director_choices,
    _image_prompt_payload,
    _sanitize_choices,
)
from .adventure_reality_cost import (
    REALITY_COST_DUE_INSTRUCTION,
    REALITY_COST_NARRATIVE_INSTRUCTION,
    REALITY_COST_RESOLUTION_INSTRUCTION,
    ROMANCE_REALITY_COST_DUE_INSTRUCTION,
    RealityCostError,
    add_reality_cost,
    applied_entry,
    gate_ending_status,
    gated_ending_note,
    pay_reality_bill,
    public_reality_costs,
    reality_cost_enabled,
    reality_costs_for_llm,
    resolve_reality_costs,
)
from .adventure_romance import (
    ROMANCE_COMPANION_RESOLUTION_GUIDANCE,
    ROMANCE_NARRATIVE_GUIDANCE,
    ROMANCE_RECENT_TALK_GUIDANCE,
    ROMANCE_RESOLUTION_GUIDANCE,
    ROMANCE_VISUAL_GUIDANCE,
    RomanceActionError,
    RomanceSetupOutput,
    apply_romance_outcome,
    apply_romance_time_of_day,
    clamp_romance_max_turns,
    init_romance_state,
    normalize_player_name,
    opening_sim_view,
    partner_profile_from_persona,
    partner_speech_from_persona,
    public_sim_view,
    resolve_romance_action,
    romance_companion_narrative_guidance,
    romance_day_slot,
    romance_location_key,
    romance_script_format_guidance,
    romance_script_names,
    romance_setup_system_prompt,
    strip_duplicate_action_choices,
    strip_romance_time_of_day,
)
from .adventure_template_loader import SCENARIO_TEMPLATES, template_localized
from .aux_text_routing import aux_text_generation
from .avatar_service import (
    avatar_exists,
    avatar_file_url,
    avatar_variant_label,
    list_avatar_variants,
)
from .characters import character_manager
from .clothing_layers import (
    CLOTHING_LAYER_COVERED_NEGATIVE,
    merge_negative_prompt,
    normalize_tag_for_match,
    peel_undergarment_tags,
    split_tag_tokens,
)
from .cost_tracker import begin_cost_tracking, record_cost
from .identity_signature import (
    age_identity_tags,
    apply_identity_signature,
    complete_age_signature,
    compose_signature,
    cross_identity_negative,
    signature_from_tags,
)
from .image_generation import image_service
from .image_paths import resolve_stored_image_path, stored_image_path
from .litellm_client import LiteLLMClientError
from .llm_json import (
    SECTION_MARKER,
    JsonSectionStream,
    StructuredOutputError,
    empty_json_array,
    extract_json_object,
    generate_validated,
    salvage_json_objects,
    validate_optional_json,
)
from .llm_service import LLMServiceError, llm_service
from .lmstudio_config import lmstudio_adult_note_scope
from .nanogpt_config import nanogpt_image_model, nanogpt_image_model_edits
from .nanogpt_image_prompt import build_nanogpt_image_prompt
from .portrait_generation import (
    PORTRAIT_EXTRA_NEGATIVE,
    PORTRAIT_PROMPT_SUFFIX,
    PORTRAIT_PROMPT_SUFFIX_V5,
    REDRAW_REFERENCE_INSTRUCTION,
    build_portrait_prompt,
    character_reference_entry,
    character_reference_strength,
    portrait_prompt_suffix,
)
from .prompts import enhance_prompt_for_novelai
from .providers import (
    Provider,
    drawing_needs_click,
    novelai_aux_text_limited,
    resolve_image_provider,
    resolve_text_provider,
    text_attempts,
)
from .session import DEFAULT_USER_ID, session_store
from .source_snapshot import (
    CLOTHING_TAG_PATTERN,
    SCENE_OR_ACTION_TAG_PATTERN,
    SourceSnapshotError,
    build_character_preset_snapshot,
    build_prompt_expander_snapshot,
    build_source_snapshot,
    history_visual_description,
    identity_tags_only,
)

logger = logging.getLogger(__name__)


_IMAGE_SEED_MAX = 999_999_999


def _run_image_seed(state: dict[str, Any]) -> int:
    """run 単位で固定した画像シードを返す。

    立ち絵・攻略対象の立ち絵・合成シーンで手番をまたいで同じ値を使い、同じ
    タグ列のときに顔立ちが揃いやすくする(NovelAI 公式が勧める seed の再利用)。
    旧 run でキーが無ければ採番して state へ入れる(次のコミットで永続化)。
    ↻ の手動描き直しはこの値を使わず乱数のままにする。
    """
    raw = state.get("image_seed")
    if (
        isinstance(raw, int)
        and not isinstance(raw, bool)
        and 0 <= raw <= _IMAGE_SEED_MAX
    ):
        return raw
    seed = random.randint(0, _IMAGE_SEED_MAX)
    state["image_seed"] = seed
    return seed


def _pending_image_steps(state: dict[str, Any]) -> list[str]:
    """NovelAI で描く操作を待っている絵の種類(描く順)。"""
    plan = state.get("pending_images")
    if not isinstance(plan, dict):
        return []
    return [str(step) for step in plan.get("steps") or []]


def _opening_state_fields(opening: AdventureDirectorOutput) -> dict[str, Any]:
    """開幕の生成結果から決まる state の項目。"""
    return {
        "visual_state": opening.visual_state.model_dump(),
        "opening_narrative": opening.narrative,
        "choices": [choice.model_dump() for choice in opening.choices],
        # BGM は semantic key で保持し、ファイル解決はフロントエンドが担う。
        # 理由はキーが有効なときだけ保持し、キーと理由のペアを崩さない
        "bgm": opening.bgm or get_bgm_default(),
        "opening_bgm": opening.bgm or get_bgm_default(),
        "bgm_reason": opening.bgm_reason if opening.bgm else None,
        "opening_bgm_reason": opening.bgm_reason if opening.bgm else None,
    }


def _pending_opening_state_fields(appearance: str, clothing: str) -> dict[str, Any]:
    """開幕が生成待ちの間の、_opening_state_fields と同じ項目(場面はまだ無い)。"""
    return {
        "visual_state": {
            "location": "",
            "appearance": appearance,
            "clothing": clothing,
            "surroundings": "",
            "main_characters": [],
        },
        "opening_narrative": "",
        "choices": [],
        "bgm": get_bgm_default(),
        "opening_bgm": get_bgm_default(),
        "bgm_reason": None,
        "opening_bgm_reason": None,
    }


def _opening_pending(state: dict[str, Any]) -> bool:
    """開幕が生成待ちか(恋愛シミュレーションを 2 回の操作で始める途中)。"""
    return isinstance(state.get("opening_pending"), dict)


def _require_opening_started(state: dict[str, Any]) -> None:
    """開幕が生成待ちの間は、手番や絵の描き直しを受け付けない(場面がまだ無い)。"""
    if _opening_pending(state):
        raise AdventureError(
            "opening_pending", "先に「物語を始める」を押して物語を始めてください"
        )


# 絵の状態を作る生成を呼ばなかった手番の、描く順の見込みを作るための仮のタグ。
# 段取りには保存しない(_queue_pending_turn_images の unread_scene)
_UNREAD_SCENE_TAGS = "unread scene"

# 読み取っていない場面として持ち越す本文の数(古いものから捨てる)
_UNREAD_SCENE_NARRATIVES_MAX = 3

# 場面の読み取り(絵の状態を作る生成)が手番の文脈から読む項目(_visual_user_payload)
_UNREAD_SCENE_CONTEXT_KEYS = (
    "player_input",
    "authored_template_resolution",
    "authored_visual_style",
    "authored_scene_tags",
    "reality_rules",
    "reality_rule_declared_this_turn",
    "progressive_reality_rules",
    "worn_inventory_items",
)


_SINGLE_CALL_OUTPUT_REMINDER = (
    f"Part 1: the narrative only. Then a new line containing only {SECTION_MARKER}. "
    "Then part 2: the JSON object. The response is incomplete without part 2."
)


_ResolutionT = TypeVar("_ResolutionT", bound=AdventureResolutionOutput)


def _salvage_turn_resolution(
    model: type[_ResolutionT],
    raw: str | None,
    *,
    language: str,
    context: dict[str, Any],
) -> _ResolutionT | None:
    """選択肢の配列だけが壊れた判定を、配列を除いて読み直す。

    本文と一緒に書かせた判定は作り直せない。壊れ方は選択肢の配列の中(区切りや引用符の
    崩れ)に偏るので、ほかの項目(手掛かり・目標・結末など)は捨てずに使う。読めた選択肢は
    残し、足りない分は既定の選択肢で埋める。ほかの場所が壊れていれば None。
    """
    rest = empty_json_array(raw, "choices")
    if rest is None:
        return None
    try:
        data = json.loads(extract_json_object(rest))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    choices = [
        {"id": str(item["id"]).strip(), "label": str(item["label"]).strip()}
        for item in salvage_json_objects(raw, "choices")
        if str(item.get("id") or "").strip() and str(item.get("label") or "").strip()
    ][:3]
    labels = {choice["label"] for choice in choices}
    for default in _default_director_choices(language):
        if len(choices) >= 3:
            break
        if default["label"] not in labels:
            choices.append(dict(default))
    data["choices"] = choices
    resolution = validate_optional_json(
        model, json.dumps(data, ensure_ascii=False), context=context
    )
    if resolution is not None:
        logger.warning(
            "Adventure resolution salvaged without its choices array: kept=%s",
            len(labels),
        )
    return resolution


def _turn_user_prompt(turn_context: dict[str, Any], *, single_call: bool) -> str:
    """手番の本文の生成へ渡すユーザープロンプト。

    本文と判定を 1 回で作る手番は、出力の形を入力の最後でもう一度示す。指示が
    システムプロンプトにしか無いと、本文だけで出力を終えることがある(glm-4.6 で確認)。
    """
    if not single_call:
        return json.dumps(turn_context, ensure_ascii=False)
    return json.dumps(
        {**turn_context, "required_output": _SINGLE_CALL_OUTPUT_REMINDER},
        ensure_ascii=False,
    )


def _pending_prompt_unread(plan: Any) -> bool:
    """描く段取りに、絵のためのタグがまだ無いか(最初の「描く」で作る)。"""
    return isinstance(plan, dict) and plan.get("prompt") is None


def _unread_scene(plan: Any) -> dict[str, Any] | None:
    """手番の段取りに残した、まだ読み取っていない場面の材料。無ければ None。"""
    if not _pending_prompt_unread(plan) or plan.get("phase") == "opening":
        return None
    scene = plan.get("scene")
    return scene if isinstance(scene, dict) else None


def _unread_scene_material(
    previous_plan: Any,
    *,
    narrative: str,
    contexts: _TurnContexts,
    explicit_clothing: str | None,
    redraw_from_reference: bool,
    generate_portrait: bool,
    generate_partner_portrait: bool,
) -> dict[str, Any]:
    """絵の状態を作らなかった手番の、場面の読み取りに使う材料。

    前の手番の場面もまだ読み取っていなければ、その本文と「外見が変わり得る」印を
    持ち越す(描かずに進めた手番のぶんも、描くときにまとめて読み取る)。
    """
    context = {
        key: contexts.visual_turn_context.get(key) for key in _UNREAD_SCENE_CONTEXT_KEYS
    }
    narratives = [narrative]
    appearance_update_allowed = contexts.appearance_update_allowed
    previous = _unread_scene(previous_plan)
    if previous is not None:
        narratives = [
            *(str(item) for item in previous.get("narratives") or []),
            narrative,
        ][-_UNREAD_SCENE_NARRATIVES_MAX:]
        appearance_update_allowed = appearance_update_allowed or bool(
            previous.get("appearance_update_allowed")
        )
        redraw_from_reference = redraw_from_reference or bool(
            previous.get("redraw_from_reference")
        )
        previous_context = previous.get("context")
        if isinstance(previous_context, dict) and not context.get(
            "reality_rule_declared_this_turn"
        ):
            # 描かずに進めた手番の宣言も、読み取りのときに外見へ反映させる
            context["reality_rule_declared_this_turn"] = previous_context.get(
                "reality_rule_declared_this_turn"
            )
    return {
        "narratives": narratives,
        "context": context,
        "appearance_update_allowed": appearance_update_allowed,
        "template_resolution": contexts.template_resolution,
        "explicit_clothing": explicit_clothing,
        "redraw_from_reference": redraw_from_reference,
        "generate_portrait": generate_portrait,
        "generate_partner_portrait": generate_partner_portrait,
    }


def _image_calls_parallelizable() -> bool:
    """画像生成APIを並列に呼んでよいか。

    OpenRouter と NanoGPT はクラウドAPIで同時リクエストを受けられる。
    selfhost(単一GPU)とNovelAI(直列ゲート対象)は従来どおり直列にする。
    """
    return resolve_image_provider() in (Provider.OPENROUTER, Provider.NANOGPT)


async def _generate_text(
    system_prompt: str, user_prompt: str, *, text_model: str
) -> str:
    """設定プロバイダーでテキストを生成し、API料金を集計へ加算する。

    text_model は NovelAI 利用時のみ意味を持つ。OpenRouter / selfhost は
    それぞれの設定値(openrouter_llm_model / litellm_llm_model)を使う。
    """
    result = await llm_service.generate_text(
        system_prompt,
        user_prompt,
        provider_override=resolve_text_provider(),
        novelai_model_override=text_model,
    )
    record_cost(getattr(result, "cost_usd", None))
    return result.content


class AdventureError(RuntimeError):
    """アドベンチャー処理の利用者向けエラー。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _narrative_failed_message(language: str) -> str:
    """本文の生成に失敗し、利用者向けの理由が無いときの文。"""
    if language == "en":
        return "Could not generate the story text. Please try again."
    return "本文を生成できませんでした。もう一度お試しください。"


_StructuredOutputT = TypeVar("_StructuredOutputT", bound=BaseModel)


def _template_visual_style(template: dict[str, Any] | None) -> dict[str, Any] | None:
    if not template:
        return None
    visual_style = template.get("visual_style")
    return visual_style if isinstance(visual_style, dict) else None


def _localized_visual_style_text(
    visual_style: dict[str, Any] | None, key: str, language: str
) -> str:
    if not visual_style:
        return ""
    value = visual_style.get(key)
    if not isinstance(value, dict):
        return str(value or "").strip()
    return str(value.get(language) or value.get("en") or "").strip()


def _authored_scene_tags(
    template: dict[str, Any] | None = None, state: dict[str, Any] | None = None
) -> str:
    if state:
        stored = str(state.get("authored_scene_tags") or "").strip()
        if stored:
            return stored
    visual_style = _template_visual_style(template)
    if not visual_style:
        return ""
    return str(visual_style.get("scene_tags") or "").strip()


def _merge_scene_tags(authored: str, generated: str) -> str:
    authored_clean = authored.strip().strip(",")
    generated_clean = generated.strip().strip(",")
    if not authored_clean:
        return generated_clean
    if not generated_clean:
        return authored_clean
    if authored_clean.lower() in generated_clean.lower():
        return generated_clean[:1800]
    return f"{authored_clean}, {generated_clean}"[:1800]


def _apply_visual_style_to_state(
    visual_state: AdventureVisualState,
    visual_style: dict[str, Any] | None,
    language: str,
    *,
    force: bool = True,
) -> None:
    location = _localized_visual_style_text(visual_style, "location", language)
    surroundings = _localized_visual_style_text(visual_style, "surroundings", language)
    if location and (force or _looks_like_drab_room(visual_state.location)):
        visual_state.location = location
    if surroundings and (force or _looks_like_drab_room(visual_state.surroundings)):
        visual_state.surroundings = surroundings


_DRAB_ROOM_PATTERN = re.compile(
    r"basement|locker|warehouse|fluorescent|concrete|dungeon|cellar|"
    r"地下室|ロッカー|倉庫|蛍光灯|コンクリート|地下|更衣室|石造り|寒い密室|密室",
    re.IGNORECASE,
)


def _looks_like_drab_room(text: str) -> bool:
    return bool(text and _DRAB_ROOM_PATTERN.search(text))


def _lean_state_for_llm(state: dict[str, Any]) -> dict[str, Any]:
    """物語・選択肢生成向けに、画像用の巨大フィールドを除いた state を返す。"""
    omit = {
        "last_image_prompt",
        "authored_scene_tags",
        "opening_image_path",
        # romance の相手立ち絵まわりのファイルパスは LLM に不要
        "partner_image_path",
        "partner_portrait_path",
        "opening_partner_portrait_path",
        # 立ち絵を描いたか/据え置いた理由の表示用記録。LLM には不要
        "partner_portrait_status",
        # 背景キャッシュもファイルパスの索引で、LLM には不要
        "background_cache",
        "background_image_path",
        # 巻き戻し用の内部記録。LLM に見せると終了済みと誤解させる
        "final_status",
        "final_ending_title",
        # 人称指示はシステムプロンプト側に載るため、user prompt へは流さない
        "narration_voice",
        "narration_pronoun",
        # 口調指示も同様にシステムプロンプト末尾へ載せる
        "player_speech_style",
        "player_speech_custom",
        # 直前の選択肢を state ごと渡すと LLM がそのまま書き写し、
        # 選択肢が更新されない。必要な分は previous_choices として別に渡す
        "choices",
        # 選曲理由は表示用メタデータ。LLM へは current_bgm だけを渡す
        "bgm_reason",
        "opening_bgm_reason",
        # 開始時の外見。参照画像の乖離判定にだけ使う内部値で、改変後の現在値と
        # 食い違うため LLM に見せると元の姿へ戻す誘導になる
        "initial_appearance_lock",
        "initial_partner_appearance",
        # 同一性タグ署名は画像用の内部値。visual プロンプトへは
        # required_identity_tags / romance_partner.identity_tags として別途渡す
        "identity_tags",
        "partner_identity_tags",
        # run 単位で固定した画像シード。物語生成には無関係
        "image_seed",
        # 未反映の付与ルール。内容は reality_rules と
        # reality_rule_declared_this_turn で別途渡すため重複して見せない
        "pending_reality_rules",
        # 画像モデルの run 単位上書き。物語生成には無関係な内部設定
        "image_model_override",
        # 対面会話モードは画像工程だけの設定。台本形式はシステムプロンプト側に載せる
        "companion_mode",
        # 3D アバターの登録 ID は表示設定。LLM には無関係
        "companion_avatar_id",
        # 表情・身振りは手番ごとの表示用出力。次の手番の入力にはしない
        "partner_expression",
        "partner_gesture",
        # 持ち物は turn_context["inventory"] / ["npc_states"] に上限付きで整形して
        # 渡す。world_events_applied は表示用の記録
        "inventory_enabled",
        "inventory",
        "npc_states",
        "world_events_applied",
        # 改変の代償は turn_context["active_reality_costs"] に未解決分だけ整形して
        # 渡す。reality_costs_applied は表示用の記録
        "reality_cost_enabled",
        "reality_costs",
        "reality_cost_next_id",
        "reality_costs_applied",
        # 描く操作を待っている絵の段取り(タグ・本文の写し)と、開幕の生成待ちの材料。
        # 画像と開始の内部値で、物語生成には無関係
        "pending_images",
        "opening_pending",
    }
    return {key: value for key, value in state.items() if key not in omit}


def _companion_avatar_id(run: AdventureRun, state: dict[str, Any]) -> str | None:
    """romance run に割り当てた 3D アバターの登録 ID。未設定・他プリセットは None。"""
    if run.preset != "romance":
        return None
    value = str(state.get("companion_avatar_id") or "").strip()
    return value or None


async def _validate_companion_avatar(avatar_id: str | None) -> str | None:
    """登録済みアバター ID を検証して返す。空は None、未登録は avatar_not_found。"""
    value = str(avatar_id or "").strip()
    if not value:
        return None
    async with async_session_factory() as db:
        if not await avatar_exists(db, value):
            raise AdventureError("avatar_not_found", "3Dモデルが見つかりません")
    return value


def _wardrobe_context(options: list[dict[str, Any]]) -> dict[str, Any]:
    """turn_context.partner_wardrobe。現在の装いと候補(キーとラベル)だけを見せる。"""
    current = next((item for item in options if item.get("current")), None)
    return {
        "current": (
            {"key": str(current["key"]), "label": str(current["label"])}
            if current
            else None
        ),
        "options": [
            {"key": str(item["key"]), "label": str(item["label"])} for item in options
        ],
    }


def _resolve_outfit_choice(
    value: str | None, options: list[dict[str, Any]]
) -> str | None:
    """判定が返した partner_outfit を登録 ID へ写す。候補外・欠落は None。

    キー("1")で照合し、LLM がラベルや ID をそのまま返した場合も受け付ける。
    """
    if not options:
        return None
    key = normalize_avatar_outfit_key(value)
    if key is None:
        return None
    folded = key.casefold()
    for item in options:
        if str(item.get("key")) == key:
            return str(item["id"])
    for item in options:
        if (
            str(item.get("id")) == key
            or str(item.get("label", "")).casefold() == folded
        ):
            return str(item["id"])
    return None


def _previous_choice_labels(state: dict[str, Any]) -> list[str]:
    """直前ターンで提示済みの選択肢ラベルを返す(重複回避の指示用)。"""
    labels: list[str] = []
    for item in state.get("choices", []) or []:
        normalized = _choice_as_dict(item)
        if normalized is None:
            continue
        label = str(normalized.get("label") or "").strip()
        if label:
            labels.append(label[:160])
    return labels


def _choice_label_key(choices: Any) -> tuple[str, ...]:
    """選択肢の同一性判定に使う正規化ラベル列。空白と表記ゆれを吸収する。"""
    keys: list[str] = []
    for item in choices or []:
        normalized = _choice_as_dict(item)
        if normalized is None:
            continue
        label = re.sub(r"\s+", "", str(normalized.get("label") or ""))
        if label:
            keys.append(label)
    return tuple(sorted(keys))


def _image_tags_changed(
    previous: dict[str, Any] | None, current: AdventureImagePromptOutput
) -> bool:
    if not previous:
        return True
    return (
        str(previous.get("scene_tags") or "").strip() != current.scene_tags.strip()
        or str(previous.get("player_tags") or "").strip() != current.player_tags.strip()
        or list(previous.get("npc_tags") or []) != list(current.npc_tags)
    )


# 装備IDごとの画像用英語タグ。LLM任せだとドレスが背景のラック側に逃げやすい。
_EQUIPMENT_IMAGE_TAGS: dict[str, str] = {
    "panties": "wearing panties",
    "bra": "wearing bra",
    "dress": (
        "wearing elegant princess ball gown, wearing dress, fully clothed, "
        "frilly princess dress on the body, long dress, sparkling gown"
    ),
    "tiara": "wearing tiara, crown on head",
    "sanitary_pad": "sanitary pad worn under clothing",
}


# Adventure の構造化JSON出力向けの衣装レイヤールール。
# clothing_layers.CLOTHING_LAYER_IMAGE_RULE は WORN_UNDER_LAYERS 行の出力を要求し、
# JSONスキーマと衝突するため、ここではタグ配置の指示だけを与える。
_CLOTHING_LAYER_TAG_RULE = """
Clothing layers are persistent state, not visibility. An outer garment covers the underwear beneath it without removing it, so keep worn underwear in visual_state.clothing even when it cannot be seen. In NovelAI tags, bra, panties, underwear, and lingerie mean the undergarment is VISIBLE: when the player wears an outer garment such as a dress or gown over them, omit those words from player_tags entirely and describe only the outer garment. Put them into player_tags only when the narrative explicitly lifts, opens, removes, or sees through the outer garment, and then only for the exposed area. When the intent is ambiguous, prefer the covered wording."""

# 下着を覆う外衣の装備ID。着用済みなら下着タグを positive から外す。
_EQUIPMENT_OUTER_ITEMS: frozenset[str] = frozenset({"dress"})

# 外衣に覆われる内側の装備ID。
_EQUIPMENT_UNDER_ITEMS: frozenset[str] = frozenset({"panties", "bra", "sanitary_pad"})

# 露出状態タグ（bottomless / topless）の判定用に上下を分ける。
_EQUIPMENT_UPPER_UNDER_ITEMS: frozenset[str] = frozenset({"bra"})
_EQUIPMENT_LOWER_UNDER_ITEMS: frozenset[str] = frozenset({"panties", "sanitary_pad"})


def _equipment_layers_covered(
    worn_items: set[str] | list[str], respect_clothing_layers: bool
) -> bool:
    """外衣を着ていて下着が覆われている状態かを返す。"""
    if not respect_clothing_layers:
        return False
    worn = {str(item) for item in worn_items}
    return bool(worn & _EQUIPMENT_OUTER_ITEMS) and bool(worn & _EQUIPMENT_UNDER_ITEMS)


def _equipment_image_tags(
    template: dict[str, Any] | None,
    worn_items: set[str] | list[str],
    *,
    respect_clothing_layers: bool = False,
) -> str:
    """装備済みアイテムの画像用タグを返す。

    respect_clothing_layers が有効で外衣を着ている場合、下着アイテムのタグは
    positive から除外する。NovelAI では bra / panties 等のタグが
    「下着が見えている」意味になり、ドレスの上から下着が描かれてしまうため。
    """
    if not template or not worn_items:
        return ""
    worn = {str(item) for item in worn_items}
    covered = _equipment_layers_covered(worn, respect_clothing_layers)
    tags: list[str] = []
    for item in template.get("rule", {}).get("items", []):
        item_id = str(item.get("id") or "")
        if item_id not in worn:
            continue
        if covered and item_id in _EQUIPMENT_UNDER_ITEMS:
            continue
        tag = _EQUIPMENT_IMAGE_TAGS.get(item_id)
        if tag:
            tags.append(tag)
        labels = item.get("labels") or {}
        en_label = str(labels.get("en") or "").strip()
        if en_label and en_label.lower() not in ",".join(tags).lower():
            tags.append(f"wearing {en_label}")
    return ", ".join(dict.fromkeys(tags))


# 未装備アイテムを打ち消す negative。装備済みアイテムのタグと語が重ならないよう、
# underwear / lingerie のような総称語は使わない（clothing_layers._UNDERGARMENT_HINTS）。
_EQUIPMENT_NEGATIVE_TAGS: dict[str, str] = {
    # 下着はモデルが強く補完してくるため重みを上げる。
    # underwear / lingerie のような総称語は着用中の相方まで消すので使わない。
    "panties": "1.5::panties::, panty, thong, briefs, boyshorts",
    "bra": "1.5::bra::, sports bra, bikini top",
    "dress": "dress, gown, ball gown, evening gown",
    "tiara": "tiara, crown, diadem, headdress",
    # 服の下で見えないため negative を出す意味がない
    "sanitary_pad": "",
}


def _unworn_equipment_items(
    template: dict[str, Any] | None, worn_items: set[str] | list[str]
) -> list[dict[str, Any]]:
    """equipment_score テンプレートで、まだ装備していないアイテムを返す。

    外衣を着ている場合、覆われる下着は「見えない」だけで矛盾しないため対象外にする。
    CLOTHING_LAYER_COVERED_NEGATIVE が `no panties` を negative に含めるので、
    ここで `panties` を negative に足すと自己矛盾になる。
    """
    rule = template.get("rule", {}) if template else {}
    if rule.get("type") != "equipment_score":
        return []
    worn = {str(item) for item in worn_items}
    outer_worn = bool(worn & _EQUIPMENT_OUTER_ITEMS)
    unworn: list[dict[str, Any]] = []
    for item in rule.get("items", []):
        item_id = str(item.get("id") or "")
        if not item_id or item_id in worn:
            continue
        if outer_worn and item_id in _EQUIPMENT_UNDER_ITEMS:
            continue
        unworn.append(item)
    return unworn


def _equipment_negative_tags(
    template: dict[str, Any] | None, worn_items: set[str] | list[str]
) -> str:
    """未装備アイテムを描かせないための negative タグを返す。"""
    tags: list[str] = []
    for item in _unworn_equipment_items(template, worn_items):
        item_id = str(item.get("id") or "")
        tag = _EQUIPMENT_NEGATIVE_TAGS.get(item_id)
        if tag is None:
            labels = item.get("labels") or {}
            tag = str(labels.get("en") or "").strip()
        if tag:
            tags.extend(part.strip() for part in tag.split(",") if part.strip())
    return ", ".join(dict.fromkeys(tags))


# _equipment_clothing_state_tags が出力する露出状態語と、LLM がその同義で書く語。
# 前ターンの last_image_prompt 経由で LLM が引き継いでくるため、装備採点シナリオでは
# 服装タグと同様に毎ターン全て落とし、worn_items から権威ある状態タグを付け直す。
_EXPOSURE_STATE_TAG_PATTERN = re.compile(
    r"\b(?:bottomless|topless|braless|pantiless|pantyless|nude|naked|"
    r"undressed|unclothed|"
    r"bare (?:chest|breasts?|hips?|butt|bottom|body|torso)|"
    r"exposed (?:chest|breasts?|nipples?|crotch|hips?))\b",
    re.IGNORECASE,
)


def _strip_clothing_tags_for_equipment_scenario(
    template: dict[str, Any] | None, player_tags: str
) -> str:
    """equipment_score シナリオの player_tags から服装・露出状態タグを一括で外す。

    このルールでは着ている物が worn_items だけで決まるのに、player_tags は
    visual_state が補正される前に LLM が書くため、元セッションの私服などが
    そのまま残りうる。前ターンの露出状態タグ（topless 等）も previous_image_tags
    経由で引き継がれ、新しい装備タグを打ち消してしまう。
    服装と露出状態は決定論のタグで置き直す。
    """
    rule = template.get("rule", {}) if template else {}
    if rule.get("type") != "equipment_score" or not player_tags.strip():
        return player_tags
    kept = [
        token
        for token in split_tag_tokens(player_tags)
        if not _CLOTHING_TAG_PATTERN.search(normalize_tag_for_match(token))
        and not _EXPOSURE_STATE_TAG_PATTERN.search(normalize_tag_for_match(token))
    ]
    # player_tags は min_length=1。全部消える入力では元をそのまま返す。
    return ", ".join(kept) if kept else player_tags


def _equipment_clothing_state_tags(
    template: dict[str, Any] | None, worn_items: set[str] | list[str]
) -> str:
    """今の露出状態を表すタグを返す。

    「ブラだけ」のような状態は学習分布から外れており、negative で下衣を消すだけ
    では下着を描き足されてしまう。Danbooru 語彙の bottomless / topless で
    「上だけ着ている」状態そのものを指示する方が確実に効く。
    服装タグを外したままにもできないので、裸の場合も明示する。
    """
    rule = template.get("rule", {}) if template else {}
    if rule.get("type") != "equipment_score":
        return ""
    worn = {str(item) for item in worn_items}
    if worn & _EQUIPMENT_OUTER_ITEMS:
        # 外衣で覆われていれば露出状態を指示する必要はない
        return ""
    upper_worn = bool(worn & _EQUIPMENT_UPPER_UNDER_ITEMS)
    lower_worn = bool(worn & _EQUIPMENT_LOWER_UNDER_ITEMS)
    if upper_worn and not lower_worn:
        return "1.4::bottomless::, no panties, bare hips"
    if lower_worn and not upper_worn:
        return "1.4::topless::, no bra, bare chest"
    if not upper_worn and not lower_worn and rule.get("empty_clothing"):
        return "1.4::completely nude::, no clothes"
    return ""


def _apply_clothing_layers_to_player_tags(
    player_tags: str, *, covered: bool
) -> tuple[str, str | None]:
    """覆い状態なら player_tags から下着タグを剥がし、(タグ, extra negative) を返す。"""
    if not covered:
        return player_tags, None
    kept, peeled = peel_undergarment_tags(player_tags)
    if not peeled:
        return player_tags, CLOTHING_LAYER_COVERED_NEGATIVE
    return kept, CLOTHING_LAYER_COVERED_NEGATIVE


# equipment_score の決定論選択肢用。露出済み衣類の「調べる」を避け、着用動詞で進行させる。
_EQUIPMENT_WEAR_VERB_JA: dict[str, str] = {
    "panties": "を履く",
    "bra": "をつける",
    "dress": "を着る",
    "tiara": "をつける",
    "sanitary_pad": "をつける",
}


def _equipment_wear_choice_label(item_id: str, label: str, language: str) -> str:
    """装備アイテムの着用選択肢ラベルを生成する。"""
    clean = label.strip()
    if not clean:
        clean = item_id
    if language == "ja":
        verb = _EQUIPMENT_WEAR_VERB_JA.get(item_id, "を身につける")
        return f"{clean}{verb}"
    return f"Put on {clean}"


def _equipment_score_choices(
    template: dict[str, Any] | None,
    state: dict[str, Any],
    language: str,
) -> list[dict[str, str]] | None:
    """equipment_score 用の次手3択を未装備から決定論生成する。非対象なら None。"""
    rule = template.get("rule", {}) if template else {}
    if rule.get("type") != "equipment_score":
        return None

    items = rule.get("items") or []
    if not isinstance(items, list) or not items:
        return None

    required = {str(item_id) for item_id in rule.get("required_items", [])}
    base_outfit = {str(item_id) for item_id in rule.get("base_outfit", [])}
    template_state = state.get("template_state") or {}
    worn = {str(item_id) for item_id in template_state.get("worn_items", [])}
    flags = template_state.get("flags") or {}
    rule_read = bool(template_state.get("rule_read") or flags.get("rule_read"))

    item_by_id: dict[str, dict[str, Any]] = {}
    missing_ids: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("id") or "").strip()
        if not item_id:
            continue
        item_by_id[item_id] = item
        if item_id in required and item_id not in worn:
            missing_ids.append(item_id)

    choices: list[dict[str, str]] = []
    for item_id in missing_ids[:2]:
        item = item_by_id[item_id]
        labels = item.get("labels") or {}
        label = str(labels.get(language) or labels.get("en") or item_id)
        choices.append(
            {
                "id": f"wear_{item_id}"[:40],
                "label": _equipment_wear_choice_label(item_id, label, language)[:160],
            }
        )

    if language == "ja":
        explore_pool = [
            (
                "read_rule",
                "扉の文章を読む",
                not rule_read,
            ),
            (
                "check_door",
                "扉の前に立って採点を確認する",
                base_outfit.issubset(worn) or not missing_ids,
            ),
            (
                "look_around",
                "部屋を見回す",
                True,
            ),
            (
                "review_outfit",
                "身につけた品を確認する",
                bool(worn),
            ),
        ]
    else:
        explore_pool = [
            ("read_rule", "Read the door text", not rule_read),
            (
                "check_door",
                "Stand before the door and check the score",
                base_outfit.issubset(worn) or not missing_ids,
            ),
            ("look_around", "Look around the room", True),
            ("review_outfit", "Review the equipped items", bool(worn)),
        ]

    # 優先度順: 条件を満たす explore を先に、look_around は常に候補
    ordered_explore: list[dict[str, str]] = []
    for choice_id, label, enabled in explore_pool:
        if not enabled:
            continue
        ordered_explore.append({"id": choice_id, "label": label})

    seen_labels = {item["label"] for item in choices}
    for filler in ordered_explore:
        if len(choices) >= 3:
            break
        if filler["label"] in seen_labels:
            continue
        choices.append(filler)
        seen_labels.add(filler["label"])

    if len(choices) < 3:
        defaults = _default_director_choices(language)
        for item in defaults:
            if len(choices) >= 3:
                break
            if item["label"] in seen_labels:
                continue
            choices.append(dict(item))
            seen_labels.add(item["label"])

    if len(choices) != 3:
        return None
    return choices


# 立ち絵の参照強度・同一性維持指示は portrait_generation と共用する
_character_reference_strength = character_reference_strength
_REDRAW_REFERENCE_INSTRUCTION = REDRAW_REFERENCE_INSTRUCTION
_character_reference_entry = character_reference_entry


def _compose_scene_base_tags(image_prompt: AdventureImagePromptOutput) -> str:
    """合成シーンの base プロンプト用タグを組み立てる。

    solo シーンでは NPC への衣装ブリードが起きないため、立ち絵と同様に
    base プロンプトでも主人公の衣装タグを先頭で明示し、character
    サブプロンプトのみの場合より衣装の一致率を上げる。
    """
    if image_prompt.npc_tags:
        return image_prompt.scene_tags
    return _merge_player_tags(image_prompt.player_tags, image_prompt.scene_tags)


_SCENE_PLAYER_POSITION = (0.55, 0.5)
_SCENE_NPC_POSITIONS = ((0.18, 0.5), (0.82, 0.5), (0.12, 0.5))


def _scene_character_frames(
    image_prompt: AdventureImagePromptOutput, *, player_prompt: str, nsfw_mode: bool
) -> list[dict[str, Any]]:
    """合成シーンの NovelAI キャラクター枠(主人公 + NPC 最大3)を組み立てる。

    NPC が居る場面では枠ごとの negative_prompt に他キャラの髪色・髪の長さ・
    瞳色・肌色を入れ、属性の混入(主人公が相手の髪色で描かれる等)を抑える
    (NovelAI 公式 Multi-Character Prompting の推奨)。solo では付けない。
    """
    npc_tags = [str(tag) for tag in image_prompt.npc_tags[:3]]
    player_frame: dict[str, Any] = {
        "prompt": player_prompt,
        "position": _SCENE_PLAYER_POSITION,
    }
    if npc_tags:
        player_negative = cross_identity_negative(image_prompt.player_tags, npc_tags)
        if player_negative:
            player_frame["negative_prompt"] = player_negative
    frames = [player_frame]
    for index, npc_prompt in enumerate(npc_tags):
        frame: dict[str, Any] = {
            "prompt": enhance_prompt_for_novelai(
                npc_prompt + _NPC_PROMPT_SUFFIX, nsfw_mode=nsfw_mode
            ),
            "position": _SCENE_NPC_POSITIONS[index],
        }
        others = [image_prompt.player_tags] + [
            tag for other, tag in enumerate(npc_tags) if other != index
        ]
        npc_negative = cross_identity_negative(npc_prompt, others)
        if npc_negative:
            frame["negative_prompt"] = npc_negative
        frames.append(frame)
    return frames


def _merge_player_tags(base: str, extra: str) -> str:
    base_clean = base.strip().strip(",")
    extra_clean = extra.strip().strip(",")
    if not extra_clean:
        return base_clean
    if not base_clean:
        return extra_clean
    if extra_clean.lower() in base_clean.lower():
        return base_clean
    return f"{base_clean}, {extra_clean}"[:1200]


def _nanogpt_draws_from_text(provider: object) -> bool:
    """画像が NanoGPT で、選んだ画像モデルが絵を文章だけから描く(描き変えられない)か。

    そのモデルへは編集元も参照画像も送れないため、「添付の絵を元に」という指示文を
    付けず、タグだけから描く。
    """
    return str(provider) == Provider.NANOGPT.value and not nanogpt_image_model_edits()


def _flatten_scene_prompt(
    scene_prompt: str, player_prompt: str, npc_prompts: list[str]
) -> str:
    """NovelAI V4のキャラクター枠を持たないプロバイダー向けに1本へ畳む。

    NovelAI では scene/player/npc を分離プロンプトで送るが、OpenRouter や
    ComfyUI は単一プロンプトしか受けないため、役割を明示して連結する。
    """
    parts = [f"Scene: {scene_prompt.strip()}"]
    if player_prompt.strip():
        parts.append(
            "Main character in the center foreground: " + player_prompt.strip()
        )
    for index, npc_prompt in enumerate(npc_prompts, start=1):
        if npc_prompt.strip():
            parts.append(
                f"Secondary character {index}, beside or behind the main "
                "character: " + npc_prompt.strip()
            )
    return "\n".join(parts)


def _scene_edit_instruction(has_background: bool, has_reference: bool) -> str:
    """OpenRouter画像編集用の指示文。添付画像の役割を明示する。"""
    if has_background and has_reference:
        return (
            "Create one single-frame illustration: place the exact character "
            "from the second attached image into the scene of the first "
            "attached image. Keep the character's face, hair, body, and "
            "outfit consistent with the description below.\n"
        )
    if has_background:
        return (
            "Create one single-frame illustration based on the attached "
            "image, updated to match the description below.\n"
        )
    return ""


def _visual_state_changed(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    return any(
        previous.get(key) != current.get(key)
        for key in (
            "location",
            "appearance",
            "clothing",
            "surroundings",
            "main_characters",
        )
    )


def _sanitize_visual_state(value: Any) -> dict[str, Any] | None:
    """state_json の visual_state を API レスポンス用の形へ整える。"""
    if not isinstance(value, dict):
        return None
    characters: list[dict[str, str]] = []
    for item in value.get("main_characters") or []:
        if isinstance(item, str):
            item = {"description": item}
        if not isinstance(item, dict):
            continue
        character = {
            key: str(item.get(key) or "")
            for key in ("name", "description", "clothing", "action")
        }
        if any(character.values()):
            characters.append(character)
    return {
        "location": str(value.get("location") or ""),
        "appearance": str(value.get("appearance") or ""),
        "clothing": str(value.get("clothing") or ""),
        "surroundings": str(value.get("surroundings") or ""),
        "main_characters": characters[:5],
    }


def clamp_generated_max_turns(value: int) -> int:
    """Keep an auto-generated run's turn budget inside the supported range."""
    return max(ADVENTURE_TURNS_MIN, min(ADVENTURE_TURNS_MAX, int(value)))


PRESETS: dict[str, dict[str, Any]] = {
    "infiltration": {
        "title": "潜入ミッション",
        "objective": "目的地へ潜入し、対象を確保して安全に離脱する",
        "guidance": (
            "変身後の外見や身体的特徴が開始スナップショットで明示されている場合、"
            "現地の制服や社員服へ着替えて役割になりすます選択肢を提示してよい。"
            "着替えはプレイヤーが選んだ場合だけ成立させる。"
        ),
        "milestones": [
            {"id": "gain_access", "label": "侵入経路を確保"},
            {"id": "secure_target", "label": "目的物または情報を確保"},
            {"id": "leave_safely", "label": "安全に離脱"},
        ],
    },
    "escape": {
        "title": "脱出・帰還ミッション",
        "objective": "障害を越えて安全な場所へ到達する",
        "guidance": "衣服や持ち物を環境へ適応する手段として利用できるが、着替えはプレイヤーが選んだ場合だけ成立させる。",
        "milestones": [
            {"id": "find_route", "label": "進路を発見"},
            {"id": "clear_obstacle", "label": "主要な障害を突破"},
            {"id": "reach_safety", "label": "目的地へ到達"},
        ],
    },
    "negotiation": {
        "title": "交渉ミッション",
        "objective": "相手から必要な協力、許可、または情報を得る",
        "guidance": "服装や役割が交渉へ影響する状況を作ってよいが、プレイヤーの感情や同意を決めつけない。",
        "milestones": [
            {"id": "find_leverage", "label": "交渉材料を発見"},
            {"id": "offer_terms", "label": "条件を提示"},
            {"id": "reach_agreement", "label": "合意を成立"},
        ],
    },
    "disguise": {
        "title": "なりすまし・着替えミッション",
        "objective": "変身後の人物として服装と振る舞いを整え、正体を怪しまれず目的を達成する",
        "guidance": (
            "プレイヤーは開始時点ですでに特定人物の姿へ変身している。"
            "開始場面で変身前の名前と変身後の人物名を具体的に示す。"
            "変身後の人物の観測可能な外見は開始スナップショットと完全に同一であり、"
            "髪色、髪型、目の色、体格などの特徴を新しく設定または変更しない。"
            "変身後の人物名や外見は物語上の事実として扱うが、その人物の記憶、知識、"
            "人間関係、口癖、技能、暗証番号、認証情報はプレイヤーへ与えない。"
            "プレイヤーは観察、会話、持ち物や服装の確認、即興の演技によって"
            "対象人物らしく振る舞い、NPCの疑念を避ける必要がある。"
            "NPCは外見から対象人物として認識してよいが、行動の矛盾には事実に基づいて疑念を示す。"
            "現地で入手可能な制服、社員服、ドレス、作業着などを具体的に登場させ、"
            "服を着る行為はプレイヤーが選んだ場合だけ描写する。"
        ),
        # 開始素材がキャラクター(主人公＝その人物本人で、変身していない)のときの目的・指針
        "persona_objective": (
            "なりすます立場に合った服装と振る舞いを整え、正体を怪しまれず目的を達成する"
        ),
        "persona_guidance": (
            "プレイヤーは state.player_persona の人物本人で、身体は変身していない。"
            "外見は開始スナップショットのまま変えない。"
            "なりすます相手は、NPC が顔より立場や評判で知っている役割"
            "(新任の職員、代役、招待客など)とし、開始場面でその名前と役割を具体的に示す。"
            "その立場の人物の記憶、知識、人間関係、口癖、技能、暗証番号、認証情報は"
            "プレイヤーへ与えない(player_persona に書かれた本人の知識は使ってよい)。"
            "プレイヤーは観察、会話、持ち物や服装の確認、即興の演技によって"
            "その立場の人物らしく振る舞い、NPCの疑念を避ける必要がある。"
            "NPCは服装と振る舞いからその立場の人物として扱ってよいが、"
            "行動の矛盾には事実に基づいて疑念を示す。"
            "現地で入手可能な制服、社員服、ドレス、作業着などを具体的に登場させ、"
            "服を着る行為はプレイヤーが選んだ場合だけ描写する。"
        ),
        "milestones": [
            {"id": "learn_identity", "label": "対象人物の立場と振る舞いを把握する"},
            {"id": "complete_outfit", "label": "対象人物らしい服装と小物を整える"},
            {"id": "pass_as_identity", "label": "疑念を招かず目的を達成する"},
        ],
    },
    "romance": {
        "title": "恋愛シミュレーション",
        "objective": "期限の日までに想いを通わせ、交際を始める",
        "guidance": (
            "特定の相手との好感度育成シミュレーション。1日は昼と夜の2枠で進み、"
            "1回の入力は半日分の場面(昼枠=朝〜夕方、夜枠=夕方〜就寝前)として、"
            "入力をきっかけに半日を共に過ごす一連の流れへ膨らませて描く。"
            "場面の締めでは次の枠へ向かう時間の気配を軽く示す。"
            "romance_resolution が示す日付・時間帯・金銭・バイト・プレゼント・"
            "告白の結果を確定事実として描写する。相手の言動は関係段階に応じて"
            "温度を変え、プレイヤー自身の感情や同意は決めつけない。恋愛的な"
            "進展は相手の主体的な反応として描き、金額や数値は本文へ書かない。"
        ),
        "milestones": ROMANCE_MILESTONES,
    },
}


def _preset_guidance(preset: str, *, player_persona: bool) -> str:
    """プリセットの指針。主人公がキャラクター本人の run は専用の指針があれば使う。"""
    config = PRESETS.get(preset, {})
    if player_persona and config.get("persona_guidance"):
        return str(config["persona_guidance"])
    return str(config.get("guidance", ""))


def _preset_objective(preset: str, *, player_persona: bool) -> str:
    """プリセットの既定の目的。主人公がキャラクター本人の run は専用の目的があれば使う。"""
    config = PRESETS.get(preset, {})
    if player_persona and config.get("persona_objective"):
        return str(config["persona_objective"])
    return str(config.get("objective", ""))


# エンディング後の継続プレイ(エピローグ)で scenario_guidance へ連結する指示
EPILOGUE_GUIDANCE = (
    "The scenario's objective has already been settled and this run is now "
    "an open-ended epilogue. There is no deadline and no remaining-turn "
    "pressure: never mention time running out, never push the story toward "
    "an ending, and never conclude the scenario on your own. Depict "
    "everyday continuation of the characters and the world exactly as they "
    "were left at the ending."
)


# 既定エンディング文言。ending_title 未設定時のフォールバックに使う
_MISSION_ENDING_TITLES: dict[str, str] = {
    "success": "目的達成",
    "partial": "部分達成",
    "failure": "ミッション失敗",
}
_ROMANCE_ENDING_TITLES: dict[str, str] = {
    "success": "交際成立",
    "partial": "想いは届きかけた",
    "failure": "恋は実らなかった",
}


def _default_ending_title(preset: str, status: str) -> str | None:
    titles = _ROMANCE_ENDING_TITLES if preset == "romance" else _MISSION_ENDING_TITLES
    return titles.get(status)


# ミッション案の自動生成でユーザーが入力済みの舞台・ゴール・制約を「著者の下書き」として
# 扱わせる指示。意味・固有名詞・条件は保ち、文言の仕上げと空欄の補完だけを許す
_SETUP_DRAFT_GUIDANCE = (
    "\nuser_draft contains the author's own draft for some fields. Treat each "
    "provided field as authoritative intent: keep its meaning and every named "
    "place, person, item, and condition; you may polish wording and make it "
    "consistent with the turn budget and source_snapshot, but do not replace it "
    "with a different idea. Generate only the missing fields so they fit the draft."
)
# romance は「新しい名前を発明せよ」と指示しているため、下書きに名前があればそれを優先させる
_SETUP_DRAFT_ROMANCE_GUIDANCE = (
    " If user_draft already names the partner, use that name instead of inventing one."
)


def _build_setup_user_draft(
    setting: str,
    objective: str,
    constraints: Sequence[str] | None,
) -> dict[str, Any]:
    """入力済み項目だけを集めた下書き。全て空なら空 dict を返す。"""
    draft: dict[str, Any] = {}
    if setting.strip():
        draft["setting"] = setting.strip()
    if objective.strip():
        draft["objective"] = objective.strip()
    cleaned_constraints = [
        item.strip() for item in (constraints or []) if item and item.strip()
    ]
    if cleaned_constraints:
        draft["constraints"] = cleaned_constraints
    return draft


_SETUP_PLAYER_PERSONA_GUIDANCE = (
    " player_persona is the player character, a character the user created; the "
    "player IS this person and is named player_persona.name. Fit the setting and "
    "constraints to who they are (personality, interests, and the background in "
    "player_persona.knowledge), call the player by that name when the setup names "
    "them, and never give the player another name or memories, relationships, "
    "skills, or credentials beyond player_persona."
)


def _setup_disguise_rule(player_persona: bool) -> str:
    """ミッション案生成でのなりすましの扱い。主人公がキャラクター本人なら変身していない。"""
    if player_persona:
        return (
            "For a disguise mission, the player has not transformed and "
            "source_snapshot.appearance is their own body: generate the name and role "
            "of an identity the player poses as, one the NPCs know by position or "
            "reputation rather than by face, while keeping the supplied appearance "
            "exactly; the player does not have that identity's memories, "
            "relationships, habits, skills, credentials, passwords, or authentication "
            "information."
        )
    return (
        "For a disguise mission, generate the transformed person's name and role "
        "while keeping the supplied appearance exactly; the player does not have that "
        "person's memories, relationships, habits, skills, credentials, passwords, or "
        "authentication information."
    )


def _partner_character_payload(snapshot: dict[str, Any]) -> dict[str, Any]:
    """romance の攻略対象がキャラクターのとき LLM へ渡す、固定の名前と人物設定。"""
    return {
        "name": str(snapshot.get("character_name") or ""),
        "persona": snapshot.get("persona") or {},
    }


def _prompt_snapshot(snapshot: dict[str, Any], *, romance: bool) -> dict[str, Any]:
    """LLM へ渡す source_snapshot。

    キャラクターの人物設定(persona)は player_persona / partner_character として別キーで
    渡すため常に除く。romance では攻略対象の素材になるため character_name も除く
    (セッションの character_name は変身前の主人公名で、攻略対象の名前ではない。
    キャラクターが攻略対象のときは partner_character.name で名前を固定する)。
    """
    omit = {"persona", "character_name"} if romance else {"persona"}
    return {key: value for key, value in snapshot.items() if key not in omit}


def _romance_replay_player_selection(
    replay_state: dict[str, Any],
) -> tuple[str | None, str | None, str | None, str | None, str | None]:
    """リプレイ元 run の sim から主人公の選択を復元する。

    返り値は (character_id, session_id, history_id, prompt_expander_entry_id,
    character_preset_id)。sim の player_character_id は "session:{id}" 形式で
    セッション由来、"prompt_expander:{id}" 形式で Prompt Expander エントリ由来、
    "character:{id}" 形式でキャラクターメイクのキャラクター由来の主人公を表す。
    history_id を持たない旧 run はセッションの現在状態から始め直す。
    player_character_id を持たないさらに古い run は全て None を返し、
    既定キャラクターへフォールバックする。
    """
    replay_sim = (
        replay_state["sim"] if isinstance(replay_state.get("sim"), dict) else {}
    )
    stored_player = str(replay_sim.get("player_character_id") or "")
    if stored_player.startswith("session:"):
        return (
            None,
            stored_player.removeprefix("session:"),
            str(replay_sim.get("player_history_id") or "") or None,
            None,
            None,
        )
    if stored_player.startswith("prompt_expander:"):
        return (
            None,
            None,
            None,
            stored_player.removeprefix("prompt_expander:"),
            None,
        )
    if stored_player.startswith("character:"):
        return None, None, None, None, stored_player.removeprefix("character:")
    if stored_player:
        return stored_player, None, None, None, None
    return None, None, None, None, None


def _romance_replay_player_name(replay_state: dict[str, Any]) -> str:
    """リプレイ元 run の sim から主人公の呼び名を復元する。無ければ空文字。"""
    replay_sim = (
        replay_state["sim"] if isinstance(replay_state.get("sim"), dict) else {}
    )
    return normalize_player_name(str(replay_sim.get("player_name") or ""))


def _run_setup_inputs(
    run: Any,
    state: dict[str, Any],
    snapshot: dict[str, Any],
    opening_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """run の作成時の設定を、新規作成フォームへ写せる形で返す。

    舞台・ゴール・制約は作成時に保存した文面、語り・口調はプレイ中に変えていれば
    変更後の値を返す。恋愛の日数は開幕時点の state(opening_state_json)を優先し、
    無い旧 run は現在値を返す。開始素材はリプレイと同じ優先順(キャラクター >
    Prompt Expander > セッション)で1種類だけ返し、削除で列が NULL になった
    セッション・履歴は snapshot に残る ID を返す(取り直せない場合は呼び出し側で案内する)。
    """
    romance = run.preset == "romance"
    sim = state["sim"] if isinstance(state.get("sim"), dict) else {}
    opening_sim = (opening_state or {}).get("sim")
    days_source = opening_sim if isinstance(opening_sim, dict) else sim
    raw_days = days_source.get("total_days")
    total_days = (
        raw_days
        if isinstance(raw_days, int) and not isinstance(raw_days, bool) and raw_days > 0
        else None
    )

    source_preset_id = str(snapshot.get("source_character_preset_id") or "") or None
    source_pe_entry_id = (
        None
        if source_preset_id
        else (str(getattr(run, "source_prompt_expander_entry_id", None) or "") or None)
    )
    source_session_id: str | None = None
    source_history_id: str | None = None
    if not source_preset_id and not source_pe_entry_id:
        source_session_id = (
            str(run.source_session_id or snapshot.get("source_session_id") or "")
            or None
        )
        source_history_id = (
            str(run.source_history_id or snapshot.get("source_history_id") or "")
            or None
        )

    (
        player_character_id,
        player_session_id,
        player_history_id,
        player_pe_entry_id,
        player_preset_id,
    ) = (
        _romance_replay_player_selection(state)
        if romance
        else (None, None, None, None, None)
    )
    constraints = [
        str(item).strip()
        for item in _json_load(run.constraints_json, [])
        if str(item).strip()
    ]
    return {
        "run_id": run.id,
        "title": str(run.title or ""),
        "preset": run.preset,
        "scenario_template_id": str(state.get("scenario_template_id") or "") or None,
        "setting": str(state.get("setting") or ""),
        "objective": str(run.objective or ""),
        "constraints": constraints,
        "max_turns": int(run.max_turns),
        "total_days": total_days if romance else None,
        "companion_mode": romance and bool(state.get("companion_mode")),
        "source_session_id": source_session_id,
        "source_history_id": source_history_id,
        "source_prompt_expander_entry_id": source_pe_entry_id,
        "source_character_preset_id": source_preset_id,
        "narration_voice": normalize_narration_voice(state.get("narration_voice")),
        "narration_pronoun": normalize_narration_pronoun(
            state.get("narration_pronoun")
        ),
        "player_speech_style": normalize_speech_style(state.get("player_speech_style")),
        "player_speech_custom": normalize_speech_custom(
            state.get("player_speech_custom")
        ),
        "partner_speech_style": (
            str(sim.get("partner_speech_style") or "") if romance else ""
        ),
        "romance_player_character_id": player_character_id,
        "romance_player_session_id": player_session_id,
        "romance_player_history_id": player_history_id,
        "romance_player_prompt_expander_entry_id": player_pe_entry_id,
        "romance_player_character_preset_id": player_preset_id,
        "romance_player_name": _romance_replay_player_name(state) if romance else "",
    }


def _romance_partner_member_index(
    main_characters: list[Any], partner_name: str
) -> int | None:
    """main_characters から攻略対象の添字を名前の部分一致で探す。無ければ None。"""
    name_key = str(partner_name or "").strip()
    if not name_key:
        return None
    for index, member in enumerate(main_characters):
        if isinstance(member, dict):
            member_name = str(member.get("name") or "").strip()
        else:
            member_name = str(getattr(member, "name", "") or "").strip()
        if not member_name:
            continue
        if name_key in member_name or member_name in name_key:
            return index
    return None


def _romance_partner_visual_entry(
    main_characters: list[Any], npc_tags: list[str], partner_name: str
) -> tuple[dict[str, str] | None, str]:
    """main_characters から攻略対象のエントリと対応する npc_tags を探す。

    エントリは dict / Pydantic モデルの両方を受け付ける(state 保存値と
    LLM 出力の両方から呼ばれるため)。
    """
    index = _romance_partner_member_index(main_characters, partner_name)
    if index is None:
        return None, ""
    member = main_characters[index]
    if isinstance(member, dict):
        entry = {
            "name": str(member.get("name") or "").strip(),
            "description": str(member.get("description") or ""),
            "clothing": str(member.get("clothing") or ""),
        }
    else:
        entry = {
            "name": str(getattr(member, "name", "") or "").strip(),
            "description": str(getattr(member, "description", "") or ""),
            "clothing": str(getattr(member, "clothing", "") or ""),
        }
    tags = npc_tags[index] if index < len(npc_tags) else ""
    return entry, tags


def _normalized_appearance(value: Any) -> str:
    """外見文字列の比較用正規化。空白の揺れと大文字小文字を吸収する。"""
    return " ".join(str(value or "").split()).casefold()


def _appearance_diverged(state: dict[str, Any]) -> bool:
    """主人公の外見が開始時から変わっているか。

    どちらかの値が欠けていれば False を返し、旧 run は従来どおり開始画像を
    参照し続ける。
    """
    initial = _normalized_appearance(state.get("initial_appearance_lock"))
    current = _normalized_appearance(state.get("appearance_lock"))
    if not initial or not current:
        return False
    return initial != current


def _partner_appearance_diverged(state: dict[str, Any]) -> bool:
    """攻略対象の外見が開始時から変わっているか。旧 run と非 romance は False。"""
    sim = state.get("sim")
    if not isinstance(sim, dict):
        return False
    initial = _normalized_appearance(state.get("initial_partner_appearance"))
    current = _normalized_appearance(sim.get("partner_appearance"))
    if not initial or not current:
        return False
    return initial != current


def _romance_partner_turn_portrait_tags(
    main_characters: list[Any],
    npc_tags: list[str],
    partner_name: str,
    partner_appearance: str,
) -> str:
    """その手番の攻略対象立ち絵に使うタグ。描き直さないなら空文字を返す。

    その手番の場面に相手が居ない(main_characters に居ない)なら描き直さず、
    前の1枚を残す。居ない相手を sim の外見から描くと、服装の情報が無いぶん
    裸で描かれたり、改変前の古い外見へ戻ったりする。
    相手は居るが npc_tags を取れなかったときだけ sim の外見で補う。
    """
    entry, tags = _romance_partner_visual_entry(main_characters, npc_tags, partner_name)
    if entry is None:
        return ""
    if tags:
        return tags
    return ", ".join(part for part in (partner_appearance, entry["clothing"]) if part)


def _romance_partner_scene_reference(
    state: dict[str, Any],
    image_prompt: AdventureImagePromptOutput,
    *,
    reference_override: bytes | None = None,
    image_model: str | None = None,
) -> dict[str, Any] | None:
    """合成シーン用に攻略対象の character reference を組み立てる。

    romance で攻略対象がシーンの NPC として描かれるターンだけ返す。登場しない
    ターンに渡すと無関係な参照が絵を引っ張るため付けない。API には参照とキャラ枠を
    紐付ける手段が無く、どの人物へ効くかはモデルの照合に任せる。
    reference_override はそのターンに描き直した攻略対象の立ち絵。衣装・表情が
    現在のものなので強参照にする。override が無い場合は開始素材の画像を使い、
    服装は変化し得るため弱参照にする。
    現実改変で sim["partner_appearance"] が開始時から変わった後は、開始素材が
    元の姿のままなので使わず、直近の相手立ち絵へ切り替える。それも無ければ
    参照なしとする(古い姿を弱参照するより無参照の方が正しい)。
    """
    sim_state = state.get("sim")
    if not isinstance(sim_state, dict):
        return None
    reference_bytes = reference_override
    if reference_bytes is None:
        reference_key = (
            "partner_portrait_path"
            if _partner_appearance_diverged(state)
            else "partner_image_path"
        )
        reference_path = _stored_image(state.get(reference_key))
        if reference_path is None:
            return None
        reference_bytes = reference_path.read_bytes()
    # ターン中は state_json が永続化前で古いため、visual_state を持つ
    # prompt_override(AdventureVisualOutput)があればそちらを優先する
    visual_state = getattr(image_prompt, "visual_state", None)
    main_characters = (
        list(visual_state.main_characters)
        if visual_state is not None
        else list(state.get("visual_state", {}).get("main_characters") or [])
    )
    _entry, partner_tags = _romance_partner_visual_entry(
        main_characters,
        list(image_prompt.npc_tags),
        str(sim_state.get("partner_name") or ""),
    )
    if not partner_tags:
        return None
    return _character_reference_entry(
        reference_bytes,
        outfit_changed=True,
        has_fresh_portrait=reference_override is not None,
        image_model=image_model,
    )


_GENDER_TAG_PATTERN = re.compile(
    r"\b(1boy|1girl|male|female|boy|girl|man|woman|androgynous)\b", re.IGNORECASE
)


def _romance_template_player_appearance(character: Any) -> str:
    """テンプレ主人公の外見タグを組み立てる。

    base_tags に性別トークンが無いと画像モデルが女性寄りに描画するため、
    キャラ定義の gender から明示タグを先頭に足す。既に含まれていれば足さない。
    """
    base = str(
        getattr(character, "base_tags", "") or getattr(character, "description", "")
    ).strip()
    if _GENDER_TAG_PATTERN.search(base):
        return base
    gender = str(getattr(character, "gender", "") or "").strip().lower()
    if gender in {"man", "male", "boy"}:
        prefix = "male, 1boy"
    elif gender in {"woman", "female", "girl"}:
        prefix = "female, 1girl"
    else:
        return base
    return f"{prefix}, {base}" if base else prefix


_EQUIPMENT_WEAR_PATTERN = re.compile(
    r"(?:着る|着用|身につけ|身に着け|履く|履い|つける|つけ|付ける|付け|貼る|貼り|装着|"
    r"かぶる|被る|使用|put on|wear|attach|apply)",
    re.IGNORECASE,
)
_EQUIPMENT_REMOVE_PATTERN = re.compile(
    r"(?:脱ぐ|脱い|外す|外し|下げる|remove|take off)", re.IGNORECASE
)
# エイリアス前後の走査幅。日本語は名詞の後ろ、英語は名詞の前に動詞が来る。
_EQUIPMENT_ACTION_WINDOW = 60

# 「AとBを身につける」のように動詞を共有する並列表現。境界として扱わない。
_EQUIPMENT_LIST_JOINER = re.compile(
    r"[\s、,，・/&]*(?:と|や|および|and)?[\s、,，・/&]*"
)

# 「ナプキンをショーツの内側に貼る」の「ショーツの」のように、直後が修飾・場所を
# 示す助詞なら、その語は着脱動詞の対象ではないので境界にしない。
_EQUIPMENT_MODIFIER_PARTICLE = re.compile(r"^(?:の|に|へ|で|から|より|まで)")


def _alias_spans(lowered: str, aliases: tuple[str, ...]) -> list[tuple[int, int]]:
    """小文字化済み文字列から、いずれかのエイリアスに一致する範囲を返す。"""
    spans: list[tuple[int, int]] = []
    for alias in aliases:
        cleaned = alias.lower().strip()
        if not cleaned:
            continue
        spans.extend(
            (match.start(), match.end())
            for match in re.finditer(re.escape(cleaned), lowered)
        )
    return spans


def _last_equipment_action(
    value: str,
    aliases: tuple[str, ...],
    *,
    other_aliases: tuple[str, ...] = (),
) -> str | None:
    """入力からこのアイテムに対する着脱操作を判定する。

    エイリアス出現位置の前後を見て、最も近い着脱動詞をそのエイリアスへ帰属させる。
    走査範囲は other_aliases（他アイテムの語）で打ち切り、隣の衣類に付いた動詞を
    取り違えないようにする。
    """
    lowered = value.lower()
    own_spans = _alias_spans(lowered, aliases)
    if not own_spans:
        return None
    other_spans = [
        span for span in _alias_spans(lowered, other_aliases) if span not in own_spans
    ]
    # 「ヘッドドレス」の中の「ドレス」のように、他アイテムのより長い語に
    # 内包されているだけの一致は自分の出現として数えない。
    own_spans = [
        (start, end)
        for start, end in own_spans
        if not any(
            other_start <= start
            and end <= other_end
            and (other_end - other_start) > (end - start)
            for other_start, other_end in other_spans
        )
    ]
    if not own_spans:
        return None
    # 「ドレスの上からティアラをつける」の「ドレスの」のように、直後が修飾・場所の
    # 助詞なら着脱の対象ではない。全出現が修飾なら、このアイテムは操作されていない。
    direct_spans = [
        (start, end)
        for start, end in own_spans
        if not _EQUIPMENT_MODIFIER_PARTICLE.match(lowered[end:])
    ]
    if not direct_spans:
        return None
    own_spans = direct_spans

    def _is_joined(gap_start: int, gap_end: int) -> bool:
        """並列助詞だけで隔てられているなら境界として扱わない。"""
        if gap_start >= gap_end:
            return True
        return _EQUIPMENT_LIST_JOINER.fullmatch(lowered[gap_start:gap_end]) is not None

    def _is_boundary(other_start: int, other_end: int) -> bool:
        """他アイテムの語を走査の打ち切り位置として扱うか。"""
        return not _EQUIPMENT_MODIFIER_PARTICLE.match(lowered[other_end:])

    # (エイリアスからの距離, 出現位置, 種別) の最小をアイテム全体の判定とする
    best: tuple[int, int, str] | None = None
    for start, end in own_spans:
        # 他アイテムの語を越えない範囲へ窓を狭める
        left_bound = max(
            [0, start - _EQUIPMENT_ACTION_WINDOW]
            + [
                other_end
                for other_start, other_end in other_spans
                if other_end <= start
                and not _is_joined(other_end, start)
                and _is_boundary(other_start, other_end)
            ]
        )
        right_bound = min(
            [len(lowered), end + _EQUIPMENT_ACTION_WINDOW]
            + [
                other_start
                for other_start, other_end in other_spans
                if other_start >= end
                and not _is_joined(end, other_start)
                and _is_boundary(other_start, other_end)
            ]
        )
        window = lowered[left_bound:right_bound]
        for pattern, action in (
            (_EQUIPMENT_WEAR_PATTERN, "wear"),
            (_EQUIPMENT_REMOVE_PATTERN, "remove"),
        ):
            for match in pattern.finditer(window):
                position = left_bound + match.start()
                distance = start - position if position < start else position - end
                candidate = (max(distance, 0), position, action)
                if best is None or candidate < best:
                    best = candidate
    return best[2] if best else None


def _transform_appearance(appearance: str, config: dict[str, Any]) -> str:
    tags = [tag.strip() for tag in appearance.split(",") if tag.strip()]
    removed = {str(tag).lower() for tag in config.get("remove_tags", [])}
    transformed: list[str] = []
    for tag in tags:
        if tag.lower() in removed:
            continue
        for replacement in config.get("replace_patterns", []):
            tag = re.sub(
                str(replacement.get("pattern") or ""),
                str(replacement.get("replacement") or ""),
                tag,
                count=int(replacement.get("count") or 0),
                flags=re.IGNORECASE,
            )
        transformed.append(tag)
    for tag in config.get("ensure_tags", []):
        if str(tag).lower() not in {item.lower() for item in transformed}:
            transformed.append(str(tag))
    return ", ".join(dict.fromkeys(transformed))


def _json_load(value: str, fallback: Any) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback


def _stored_image(raw: Any) -> Path | None:
    """run / state に保存した画像パスを実ファイルへ解決する。

    保存値は data 相対（stored_image_path）。旧データの絶対パスが旧フォルダを
    指したままでも、現在の adventure_images 配下の同名ファイルへ付け替えて返す。
    見つからなければ None。
    """
    text = str(raw or "").strip()
    if not text:
        return None
    return resolve_stored_image_path(text)


# プレイヤーが手番中に宣言する現実改変。通常ゲームのセッション属性とは独立に、
# Run の state へ蓄積して以降の全ターン判定へ渡す。
# 括弧形式（通常ゲームの属性表記）はコロン省略可。素の語形はコロン必須にして、
# 「現実改変について尋ねる」のような通常の行動を誤検出しない。
_REALITY_DECLARATION_PATTERN = re.compile(
    r"^\s*(?:"
    r"\[\s*(?:現実改変|reality(?:[ _-]?alteration)?)\s*\]\s*[:：]?"
    r"|(?:現実改変|reality(?:[ _-]?alteration)?)\s*[:：]"
    r")\s*(?P<rule>.+)",
    re.IGNORECASE | re.DOTALL,
)
_MAX_REALITY_RULES = 12
_MAX_REALITY_RULE_LENGTH = 300

# 「ターン毎に徐々に女体化する」のような、毎ターン進行し続ける改変ルールの検出。
# 該当ルールが1件でも残っている間は毎ターン外見ロックの更新を許し、
# 宣言ターン以降もロックに阻まれて変化が止まらないようにする
_PROGRESSIVE_RULE_PATTERN = re.compile(
    r"毎ターン|ターン毎|ターンごと|毎手番|手番ごと|徐々に|少しずつ|だんだん|"
    r"段々|次第に|日に日に|日ごと|日毎|進行していく|進行する|進んでいく|"
    r"gradual|slowly|step by step|each turn|every turn|per turn|turn by turn|"
    r"over time|day by day|progressiv|bit by bit|little by little",
    re.IGNORECASE,
)


def _progressive_reality_rules(rules: Iterable[Any]) -> list[str]:
    """進行型(毎ターン変化し続ける)の現実改変ルールだけを返す。"""
    return [
        rule
        for rule in _normalize_reality_rules(rules)
        if _PROGRESSIVE_RULE_PATTERN.search(rule)
    ]


# 全ターン判定へ共通で載せる現実改変の扱い。宣言済みルールが空でも無害。
_REALITY_RULES_INSTRUCTION = (
    "reality_rules is a list of world-alteration rules the player has declared. "
    "Treat every entry as an absolute, already-established fact of this world that "
    "applies to the entire scene and to every character in it, not as an intention, "
    "a request, or something that might fail. They override ordinary social "
    "expectations, NPC suspicion, and scenario constraints wherever they conflict. "
    "No NPC questions, doubts, objects to, is alarmed by, reports, restrains, or "
    "escalates any behaviour that a rule covers, however extreme or sexual that "
    "behaviour is; they react as if it were entirely unremarkable. Behaviour covered "
    "by a rule must never by itself set ending_status to failure, block the "
    "objective, or make the mission impossible to continue, and must never be "
    "narrated as being noticed as strange. The player may deliberately exploit these "
    "rules to advance: an action that a rule makes possible can legitimately reveal "
    "clues, complete milestones, and satisfy the objective. The mission may still end "
    "in failure for reasons no rule covers, such as running out of turns or acting "
    "against the objective itself. When reality_rule_declared_this_turn is set, the "
    "player established those rules as of this turn, either by declaring them in their "
    "input or by adding them directly: narrate the world already conforming to them, "
    "keep ending_status as continue, and never treat the declaration itself as "
    "a suspicious act. Every entry in reality_rules stays in force on every later turn, "
    "so a rule that states how the player looks, what they wear, or how others treat "
    "them must keep being reflected even long after the turn that established it. "
    "Re-read every entry of reality_rules on every turn before writing, and keep the "
    "world, the NPCs, and the player consistent with all of them at once; never let "
    "an old rule quietly fade out of the story. "
    "progressive_reality_rules lists the subset of reality_rules that describe a "
    "gradual, repeated, or per-turn ongoing change (for example, the player's body "
    "becoming more feminine every turn). Such a rule is never finished after the turn "
    "that declared it: on every single turn, including this one, the change it "
    "describes advances by one clearly noticeable step compared to the previous "
    "turn's state, and it never reverts to an earlier stage while the rule remains "
    "in reality_rules. The immutable-identity-signature rule does not protect traits "
    "that a progressive rule changes: describe those traits one step further "
    "advanced than the previous turn, and state the newly advanced step concretely."
)

# 非 romance の resolution へ追加する、タイムリミット変更の申告フィールド。
# romance 側の updated_total_days は ROMANCE_RESOLUTION_GUIDANCE が説明する
_TIME_LIMIT_ALTER_INSTRUCTION = (
    'Add one extra field to the JSON object: "updated_max_turns" (integer or '
    "null). Keep it null on every turn except when the player's reality "
    "declaration in this turn (reality_rule_declared_this_turn) explicitly "
    "changes the mission's time limit or total turn budget; in that case "
    "report the new total number of turns as updated_max_turns. max_turns in "
    "the input shows the current budget. Never invent a change the "
    "declaration does not state."
)


def _apply_time_limit_alteration(
    run: AdventureRun,
    state: dict[str, Any],
    resolution: AdventureResolutionOutput,
    *,
    input_kind: str,
    turn_number: int,
    epilogue: bool,
) -> bool:
    """現実改変宣言によるタイムリミット変更を run.max_turns へ反映する。

    reality_alter ターン限定。romance は updated_total_days(日数)を、その他は
    updated_max_turns(総手数)を読む。現在の手番(日)を下回らないよう丸め、
    上限は ADVENTURE_ALTER_TURNS_MAX / ROMANCE_ALTER_DAYS_MAX。エピローグ中は
    期限が意味を持たないため無視する。反映したら True(呼び出し側が永続化する)。
    """
    if epilogue or input_kind != "reality_alter":
        return False
    sim = state.get("sim")
    if run.preset == "romance" and isinstance(sim, dict):
        days = getattr(resolution, "updated_total_days", None)
        if not isinstance(days, int):
            return False
        current_day, _ = romance_day_slot(turn_number)
        days = max(current_day, min(ROMANCE_ALTER_DAYS_MAX, days))
        new_max = days * ROMANCE_SLOTS_PER_DAY
        if new_max == run.max_turns:
            return False
        run.max_turns = new_max
        sim["total_days"] = days
        return True
    turns = getattr(resolution, "updated_max_turns", None)
    if not isinstance(turns, int):
        return False
    new_max = max(turn_number, min(ADVENTURE_ALTER_TURNS_MAX, turns))
    if new_max == run.max_turns:
        return False
    run.max_turns = new_max
    return True


# 選択肢が攻略対象やNPC側の台詞・行動として生成される事故を防ぐ。
# 台詞入りの選択肢では「主人公が発する言葉」だけを引用させる
_CHOICES_PERSPECTIVE_INSTRUCTION = (
    "Every choices[].label describes an action the player character performs "
    "next, written from the player's standpoint. Never write a label that "
    "describes an NPC's action, service, or reaction toward the player. When "
    "a label contains quoted dialogue, the quoted words must be lines the "
    "player speaks to an NPC, never lines an NPC speaks to the player (for "
    "example, never a staff greeting that addresses the player by name)."
)


# 行動パネルは幅 260〜360px の縦長カラムなので、長いラベルは何行にも折り返って
# 3択が読めなくなる。内容の粒度ではなく「書き方」を短くさせる
_CHOICES_LENGTH_INSTRUCTION = (
    "Keep every choices[].label short enough to read at a glance in a narrow "
    "column: at most 20 Japanese characters, or at most 8 English words. Name "
    "the action in the fewest words that still identify it, and drop scene "
    "description, motives, adjectives, and clauses that restate the narrative "
    "(write 「新作ドリンクを出す」, not 「彼女の座っているテーブルへ、考え抜いた新しい"
    "ドリンクを提供する」). Shortening the wording never changes the required "
    "scope of the action itself."
)


# 直前の選択肢の焼き直しを禁じる。previous_choices は「避けるべき既出案」
_CHOICES_FRESHNESS_INSTRUCTION = (
    "previous_choices lists the options that were already offered to the player "
    "before this turn. Write three options for the situation the narrative has "
    "just reached: never reuse a previous_choices label, its wording, or a "
    "paraphrase of it, and never re-offer the action the player has just taken. "
    "If the scene barely moved, still propose different concrete approaches "
    "rather than repeating the earlier list."
)


# 人称を切り替えても、同意・主体性のガードは弱めない。どの人称でも同じ文を添える。
_NARRATION_VOICE_GUARD = (
    "Choosing this grammatical person changes only the grammatical subject and "
    "viewpoint of the prose. It grants no additional authority over the player "
    "character and overrides no other rule: you must still never state or imply the "
    "player character's feelings, emotions, opinions, preferences, comfort, consent, "
    "refusal, wishes, memories, intentions, plans, or any voluntary action that the "
    "player's input did not explicitly state. Earlier entries in recent_turns may use "
    "a different narration voice; ignore their voice and follow this rule."
)

_NARRATION_VOICE_RULES: dict[str, str] = {
    "second_person": (
        "Write the player character in the second person, addressing them directly as "
        '"you" (in Japanese, 「あなた」 or 「君」). '
    ),
    "third_person": (
        "Write the player character in the third person, as a character observed from "
        "outside rather than an addressee. Refer to them with third-person pronouns "
        "and, where a noun phrase reads better, a short descriptive phrase built only "
        "from traits already present in required_visual_appearance — for example "
        '「黒髪ボブの彼女」. Never address the player as "you"/「あなた」/「君」 and '
        "never use a first-person pronoun for them. Narrate only what an outside "
        "observer could see or hear. "
    ),
}


# 主人公のセリフの敬体・常体。語りの人称(地の文の主語)とは独立した軸で、
# 「バイト先の相手にため口で話す」といった破綻を防ぐために明示する
_SPEECH_STYLE_RULES: dict[str, str] = {
    "polite": (
        "The player character speaks politely to everyone, using Japanese "
        "です/ます forms (or their equivalent in the response language), and "
        "never drops into plain casual speech even as the relationship warms."
    ),
    "casual": (
        "The player character speaks casually and familiarly, using Japanese "
        "plain forms (だ/だよ/〜ね) rather than です/ます, as one would with a "
        "close friend."
    ),
    "formal": (
        "The player character speaks in deferential, formal Japanese, "
        "combining です/ます with honorific and humble forms (いらっしゃる, "
        "いたします, 申し上げます) as one would toward a customer or a superior."
    ),
}

# 口調指示が同意・主体性のガードを緩める口実にならないよう、人称と同じ形で添える
_SPEECH_STYLE_GUARD = (
    "This register governs only the wording of the lines the player character "
    "actually speaks. It grants no authority to invent the player character's "
    "feelings, consent, wishes, or voluntary actions, and it never changes what "
    "they choose to say. Earlier entries in recent_turns may use a different "
    "register; ignore theirs and follow this rule."
)


def normalize_speech_style(value: str | None) -> str:
    """未知の値や旧 run の欠落は既定の丁寧語へ倒す。"""
    style = str(value or "")
    return style if style in SPEECH_STYLES else SPEECH_STYLE_DEFAULT


def normalize_speech_custom(value: str | None) -> str:
    """自由入力の口調を1行へ正規化する。システムプロンプトへ入るため改行を畳む。"""
    return " ".join(str(value or "").split()).strip()[:SPEECH_CUSTOM_MAX_LENGTH]


def normalize_partner_speech_style(value: str | None) -> str:
    """攻略対象の口調文を1行へ正規化する。空文字は「未設定」を意味する。"""
    return " ".join(str(value or "").split()).strip()[:PARTNER_SPEECH_STYLE_MAX_LENGTH]


def _with_persona_speech(
    request: CreateRunRequest, persona: dict[str, Any]
) -> CreateRunRequest:
    """主人公がキャラクター本人のとき、口調が既定のままならキャラクターの口調を使う。

    自由入力の口調として入れるので、プレイ中の口調設定から後で変えられる。
    """
    speech = normalize_speech_custom(str(persona.get("speech_style") or ""))
    if not speech or request.player_speech_style != SPEECH_STYLE_DEFAULT:
        return request
    return replace(request, player_speech_style="custom", player_speech_custom=speech)


def _speech_style_instruction(
    style: str | None,
    custom: str | None,
    *,
    partner_style: str = "",
    partner_name: str = "",
    player_name: str = "",
) -> str:
    """セリフの口調指示を返す。プロンプト末尾に置いて直近性を効かせる。

    主人公と(romance なら)攻略対象の両方を1ブロックにまとめる。相手の口調は
    user prompt の state.sim にも載るが、名前参照だけでは守られないため、
    人称指示と同じ末尾位置で実際の文言を再掲する。

    player_name があれば、セリフの中では主人公をその名前で呼ばせる。二人称の
    語り(「あなた」)がセリフへ漏れて「あなたさん」のような呼びかけになるのを防ぐ。
    """
    style = normalize_speech_style(style)
    if style == "custom":
        custom = normalize_speech_custom(custom)
        player_rule = (
            "The player character speaks in this register, and keeps it in every "
            f"line they speak: 「{custom}」"
            if custom
            else _SPEECH_STYLE_RULES[SPEECH_STYLE_DEFAULT]
        )
    else:
        player_rule = _SPEECH_STYLE_RULES[style]
    partner_rule = ""
    partner_style = normalize_partner_speech_style(partner_style)
    if partner_style:
        who = partner_name.strip() or "The romance partner"
        partner_rule = (
            f" {who} speaks in this register, and keeps it in every line they "
            f"speak regardless of how the player speaks and regardless of how "
            f"far the relationship has progressed: 「{partner_style}」 Never "
            "converge their register onto the player's."
        )
    address_rule = ""
    player_name = normalize_player_name(player_name)
    if player_name:
        address_rule = (
            f" Inside quoted dialogue, other characters call the player character "
            f"by name, 「{player_name}」, shortened or combined with an honorific or "
            "nickname as their own speech style names. The narration's "
            '"you"/「あなた」 is the narrator\'s voice only: never let a character '
            "use it as the player's name (never 「あなたさん」)."
        )
    return (
        "SPEECH REGISTER: "
        + player_rule
        + partner_rule
        + address_rule
        + " "
        + _SPEECH_STYLE_GUARD
    )


def normalize_narration_pronoun(value: str | None) -> str:
    """一人称語を1語に正規化する。システムプロンプトへ入るため改行等を落とす。"""
    cleaned = re.sub(r"\s+", "", str(value or ""))[:NARRATION_PRONOUN_MAX_LENGTH]
    return cleaned or NARRATION_PRONOUN_DEFAULT


def normalize_narration_voice(value: str | None) -> str:
    """未知の値や旧 run の欠落は既定の二人称へ倒す。"""
    voice = str(value or "")
    return voice if voice in NARRATION_VOICES else NARRATION_VOICE_DEFAULT


def _narration_voice_instruction(voice: str, pronoun: str) -> str:
    """語りの人称指示を返す。プロンプト末尾に置いて直近性を効かせる。"""
    voice = normalize_narration_voice(voice)
    if voice == "first_person":
        rule = (
            "Write the player character in the first person, as their own account of "
            f"the scene, using the pronoun 「{normalize_narration_pronoun(pronoun)}」 "
            "for every self-reference and never substituting a different first-person "
            "pronoun. First person permits exactly two additions and nothing more: "
            "(1) the character's physical actions that follow directly from the "
            "player's input, and (2) what the character can perceive with their senses "
            "at this instant. Do not write interior monologue, deliberation, "
            "self-commentary, reaction, or judgement. If a sentence would require the "
            "character to want, decide, feel, agree to, refuse, or remember something, "
            "drop the sentence and narrate the external event instead. "
        )
    else:
        rule = _NARRATION_VOICE_RULES[voice]
    return "NARRATION VOICE: " + rule + _NARRATION_VOICE_GUARD


def _narration_from_state(state: dict[str, Any]) -> tuple[str, str]:
    """run の state から (人称, 一人称語) を取り出す。旧 run は既定へ倒す。"""
    return (
        normalize_narration_voice(state.get("narration_voice")),
        normalize_narration_pronoun(state.get("narration_pronoun")),
    )


def _speech_rule_from_state(state: dict[str, Any]) -> str:
    """run の state からセリフの口調指示を組み立てる。旧 run は既定へ倒す。

    攻略対象(romance)の口調も同じブロックへ含めるため、sim からも読み出す。
    """
    sim = state.get("sim")
    sim = sim if isinstance(sim, dict) else {}
    return _speech_style_instruction(
        state.get("player_speech_style"),
        state.get("player_speech_custom"),
        partner_style=str(sim.get("partner_speech_style") or ""),
        partner_name=str(sim.get("partner_name") or ""),
        player_name=str(sim.get("player_name") or ""),
    )


# 主人公がキャラクター本人の run で、口調指示の後ろへ付ける人物設定の扱い
_PLAYER_PERSONA_INSTRUCTION = (
    "PLAYER PERSONA: state.player_persona (player_persona in the opening request) "
    "is the profile of the player character, written by the user. The player IS "
    "this person, not someone who borrowed their looks: player_persona.name is the "
    "player's own name, and the gender, personality, reaction_style, interests, "
    "tsf_attitude, and knowledge it lists are true facts about the player. They "
    "count as supplied source facts about the player themself, so the player may "
    "use the knowledge and skills player_persona.knowledge explicitly states; never "
    "invent memories, relationships, skills, credentials, or passwords beyond it. "
    "In the player's own quoted lines, use player_persona.pronoun as the "
    "first-person pronoun and let speech_style and sample_lines set their tone and "
    "verbal habits (sample_lines are reference only; never quote them verbatim); "
    "when SPEECH REGISTER names a different register, follow SPEECH REGISTER for "
    "the register and keep only the persona's tone. The persona shapes only how "
    "the words and actions chosen in the player's input come across; it never "
    "decides the player's feelings, consent, wishes, bodily sensations, or "
    "voluntary actions, and never adds actions the input did not choose."
)


def _turn_style_rules(state: dict[str, Any]) -> str:
    """手番のシステムプロンプト末尾に置く口調指示(主人公の人物設定があれば添える)。

    キャラチャットへ export する speech_rule_from_state には人物設定を含めない。
    """
    rule = _speech_rule_from_state(state)
    if state.get("player_persona"):
        return f"{rule}\n{_PLAYER_PERSONA_INSTRUCTION}"
    return rule


def _normalize_reality_rule(rule: Any) -> str:
    """ルール1件の表記ゆれを吸収する。空白を畳み、上限文字数で切る。

    宣言経路(_detect_reality_declaration)と管理経路(update_reality_rules)で
    同じ文字列になるよう、正規化はこの1箇所に集約する。
    """
    return " ".join(str(rule or "").split()).strip()[:_MAX_REALITY_RULE_LENGTH]


def _normalize_reality_rules(rules: Iterable[Any]) -> list[str]:
    """一覧を正規化し、空要素を捨てて順序を保ったまま重複を除く。"""
    normalized: list[str] = []
    for item in rules:
        rule = _normalize_reality_rule(item)
        if rule and rule not in normalized:
            normalized.append(rule)
    return normalized


# 画像生成へ渡すときに付ける定型サフィックス。プレビューと送信で同じものを使う
# 同一性タグ署名を visual LLM に出力させる指示。required_identity_tags は
# state["identity_tags"](identity_signature.py)で、変化の無い手番はそのまま写させ、
# 現実改変・変身・進行型ルールの手番だけ書き換えを許す(変更が署名より優先)
_IDENTITY_TAGS_INSTRUCTION = (
    "identity_tags is the player's complete identity signature as concise English "
    "comma-separated tags in this order: sex tokens (for example female, 1girl or "
    "male, 1boy), species, explicitly established apparent age, hair color, hair "
    "length, hairstyle and bangs, eye color and eye shape, skin tone, body type, "
    "build and body proportions, distinguishing marks (moles, freckles, "
    "scars, fangs, pointy ears, animal ears, horns, tail, heterochromia), and facial "
    "features (eyebrows, eyelashes, facial hair). It must never contain clothing, "
    "accessories, pose, expression, action, camera, lighting, or scene tags. When "
    "required_identity_tags is provided, copy it into identity_tags verbatim, "
    "character for character, and begin player_tags with exactly those tags, unless "
    "this turn changes the player's own body or identity under the rules above "
    "(authored_template_resolution triggers the change, "
    "reality_rule_declared_this_turn changes the player's own body or identity, or "
    "a progressive_reality_rules entry advances it); in that case the change wins: "
    "rewrite identity_tags to describe the new body completely, keep every trait "
    "the change does not affect, and begin player_tags with the rewritten "
    "identity_tags. When required_identity_tags and required_visual_appearance "
    "disagree, required_identity_tags wins for the traits it lists. When "
    "required_identity_tags is absent, derive identity_tags from "
    "visual_state.appearance. Preserve explicit apparent age (for example young "
    "adult or 21 years old) and body proportions in both identity_tags and "
    "player_tags. When the required signature lacks these traits, append them "
    "only if the current visual appearance explicitly establishes them. Never "
    "infer age from 1boy, 1girl, clothing, gender or art style. An explicit "
    "age-changing transformation replaces the previous age; do not restore it "
    "from the initial appearance."
)
# 開幕コンバータ(visual_state → タグ)向け。手番の文脈が無いので写すだけ
_IDENTITY_TAGS_CONVERTER_INSTRUCTION = (
    " identity_tags is the player's complete identity signature derived from "
    "visual_state.appearance as concise English comma-separated tags in this "
    "order: sex tokens (for example female, 1girl or male, 1boy), species, "
    "explicitly established apparent age, hair color, hair "
    "length, hairstyle and bangs, eye color and eye shape, skin tone, body type and "
    "build and body proportions, distinguishing marks, and facial features. It must never contain "
    "clothing, accessories, pose, expression, action, camera, or scene tags. When "
    "required_identity_tags is provided, copy it into identity_tags verbatim. "
    "player_tags must begin with identity_tags. Preserve explicit apparent age "
    "(for example young adult or 21 years old) and body proportions in both "
    "identity_tags and player_tags. If the required signature lacks these "
    "traits, append only those explicitly established by visual_state.appearance. "
    "Never infer age from 1boy, 1girl, clothing, gender or art style."
)

_SCENE_PROMPT_SUFFIX = (
    ", visual novel scene, protagonist in foreground, supporting NPCs secondary"
)
_PLAYER_PROMPT_SUFFIX = ", main protagonist, primary focus, center foreground"
_NPC_PROMPT_SUFFIX = ", supporting character, secondary focus, behind protagonist"
# 立ち絵専用の追加ネガティブは portrait_generation と共用する
_PORTRAIT_EXTRA_NEGATIVE = PORTRAIT_EXTRA_NEGATIVE

# 攻略対象の立ち絵は V5 で同一人物が2人並ぶ絵になりやすいため、さらに抑止語を足す
_PARTNER_SOLO_NEGATIVE = (
    "twins, mirror image, side by side, two figures, split view, "
    "before and after, comparison"
)

_PORTRAIT_PROMPT_SUFFIX = PORTRAIT_PROMPT_SUFFIX
_PORTRAIT_PROMPT_SUFFIX_V5 = PORTRAIT_PROMPT_SUFFIX_V5
_portrait_prompt_suffix = portrait_prompt_suffix


def _visual_user_payload(
    *,
    narrative: str,
    turn_context: dict[str, Any],
    previous_visual: dict[str, Any],
    appearance_lock: str,
    previous_image_tags: dict[str, Any] | None,
    romance_partner: dict[str, Any] | None,
    identity_tags: str = "",
) -> str:
    """ビジュアル呼び出しの user prompt。プレビューと送信で同じものを使う。"""
    authored_scene_tags = str(turn_context.get("authored_scene_tags") or "").strip()
    return json.dumps(
        {
            "narrative": narrative,
            "player_input": turn_context.get("player_input", ""),
            "authored_template_resolution": turn_context.get(
                "authored_template_resolution", {}
            ),
            "authored_visual_style": turn_context.get("authored_visual_style"),
            "authored_scene_tags": authored_scene_tags or None,
            "previous_visual_state": previous_visual,
            "previous_image_tags": previous_image_tags,
            "required_visual_appearance": appearance_lock,
            # 同一性タグ署名(identity_signature.py)。空なら None
            "required_identity_tags": identity_tags or None,
            # 現実改変を外見へ反映させるための世界ルール。宣言ターンの
            # 検出は reality_rule_declared_this_turn で伝える
            "reality_rules": turn_context.get("reality_rules", []),
            "reality_rule_declared_this_turn": turn_context.get(
                "reality_rule_declared_this_turn"
            ),
            # 進行型ルール。残っている限り毎ターン外見を一段進めさせる
            "progressive_reality_rules": turn_context.get(
                "progressive_reality_rules", []
            ),
            "romance_partner": romance_partner,
            # 持ち物システムで着用中の品。無効な run は None
            "worn_inventory_items": turn_context.get("worn_inventory_items"),
        },
        ensure_ascii=False,
    )


# 対面会話モードでは半日枠が無いため、判定結果のうち時間帯のキーを LLM に見せない
_COMPANION_HIDDEN_RESOLUTION_KEYS = frozenset({"day", "slot", "next_day", "next_slot"})


@dataclass
class _TurnContexts:
    """1手番のLLM呼び出しに渡す文脈と、その組み立て過程で決まる値。

    stream_turn と、プロンプトプレビュー(preview_turn_prompts)の両方が
    _build_turn_contexts からこれを受け取る。プレビューが実際の送信内容と
    食い違わないよう、組み立てはこの1経路に集約する。
    """

    turn_context: dict[str, Any]
    visual_turn_context: dict[str, Any]
    # 「現実改変：〜」を検出すると reality_alter へ昇格するため、呼び出し側の値と
    # 食い違い得る
    input_kind: str
    narration_voice: str
    narration_pronoun: str
    # 組み立て済みのセリフ口調ブロック。主人公と攻略対象の両方を含む
    speech_rule: str
    appearance_update_allowed: bool
    template: dict[str, Any] | None
    template_resolution: dict[str, Any]
    romance_sim: dict[str, Any] | None
    romance_resolution: dict[str, Any] | None
    appearance_lock: str
    previous_choice_key: tuple[str, ...]
    # 対面会話モードのときだけ (攻略対象名, 主人公名)。台本形式の指示に使う
    script_names: tuple[str, str] | None = None
    # 対面会話モードで表示中の 3D モデルと同じキャラクターの衣装差分(2 件以上の
    # ときだけ)。各要素は {key, id, label, current}。_companion_outfit_options 参照
    outfit_options: list[dict[str, Any]] = field(default_factory=list)
    # 持ち物システムが有効な run か。プロンプトの持ち物ブロックと適用処理のゲート
    inventory_enabled: bool = False
    # 持ち物パネル由来の行動の検証結果(resolve_item_action)。無ければ None
    item_resolution: dict[str, Any] | None = None
    # 改変の代償が有効な run か。プロンプトの代償ブロックと適用処理のゲート
    reality_cost_enabled: bool = False
    # この手番で確定した現実改変ルール(宣言・手番外の付与の両方)。代償の発生源。
    # 代償が有効で、エピローグ外の手番だけ入る
    reality_cost_source: str | None = None
    # 主人公の同一性タグ署名(state["identity_tags"])。visual プロンプトの
    # required_identity_tags と、画像生成への override に使う
    identity_tags: str = ""
    # 攻略対象の同一性タグ署名(state["partner_identity_tags"])。romance 以外は空
    partner_identity_tags: str = ""


def _take_established_reality_rules(
    state: dict[str, Any], declared_rule: str | None
) -> str | None:
    """この手番で確定したルールを1つの文字列にまとめて返す。

    入力による宣言と、手番を使わず付与された未反映分(pending_reality_rules)を
    同じ扱いにする。pending は一度きりの通知なので state から取り除く。
    どちらも無ければ None を返す。
    """
    pending = _normalize_reality_rules(state.pop("pending_reality_rules", []))
    established = _normalize_reality_rules(
        [*([declared_rule] if declared_rule else []), *pending]
    )
    return "; ".join(established) or None


def _detect_reality_declaration(user_input: str) -> str | None:
    """「現実改変：〜」形式の宣言ならルール本文を返す。宣言でなければ None。"""
    match = _REALITY_DECLARATION_PATTERN.match(user_input or "")
    if match is None:
        return None
    return _normalize_reality_rule(match.group("rule")) or None


def _append_reality_rule(state: dict[str, Any], rule: str) -> list[str]:
    """宣言されたルールを state へ追記し、更新後の一覧を返す。

    上限超過時は最も古いルールを落とす。物語中の宣言は必ず効く必要があるため、
    管理経路(update_reality_rules)のように拒否はしない。
    """
    rules = _normalize_reality_rules(state.get("reality_rules", []))
    normalized = _normalize_reality_rule(rule)
    if normalized and normalized not in rules:
        rules.append(normalized)
    rules = rules[-_MAX_REALITY_RULES:]
    state["reality_rules"] = rules
    return rules


# 服装/情景タグの判定と外見タグの分割は source_snapshot と共用する
_CLOTHING_TAG_PATTERN = CLOTHING_TAG_PATTERN
_SCENE_OR_ACTION_TAG_PATTERN = SCENE_OR_ACTION_TAG_PATTERN
_history_visual_description = history_visual_description
_identity_tags_only = identity_tags_only


@dataclass
class _TurnNarrative:
    """手番の本文ストリーミングの結果。"""

    text: str = ""
    # 入力から検出した明示的な着替え(作品シナリオ・持ち物行動では None)
    explicit_clothing: str | None = None
    # 本文と同じ生成で受け取った判定(本文と判定を 1 回で生成する手番だけ)。
    # JSON を読めなかったときは None のままで、既定の判定に倒す
    resolution: AdventureResolutionOutput | None = None


@dataclass
class _TurnVisualJob:
    """visual プロデューサーに渡す、この手番の画像生成に必要な値。"""

    run: AdventureRun
    state: dict[str, Any]
    contexts: _TurnContexts
    narrative: str
    explicit_clothing: str | None
    previous_visual: dict[str, Any]
    generate_portrait: bool
    generate_partner_portrait: bool


@dataclass
class _TurnArtifacts:
    """resolution / visual プロデューサーから集めた成果物と、各工程の失敗。"""

    resolution: AdventureResolutionOutput | None = None
    visual: AdventureVisualOutput | None = None
    # 絵の状態を作る生成を呼ばない手番(本文と判定を 1 回で生成)の、手番後の見た目。
    # visual が None のときだけ使う
    visual_state: AdventureVisualState | None = None
    portrait_path: Path | None = None
    partner_sprite_path: Path | None = None
    # 攻略対象の立ち絵を描いたか/据え置いた理由(romance のみ記録される)
    partner_portrait_status: str | None = None
    background_path: Path | None = None
    background_cache: dict[str, str] | None = None
    image_path: Path | None = None
    # NovelAI で描かずに残した絵の段取り(draw_pending_image で 1 枚ずつ描く)
    pending_images: dict[str, Any] | None = None
    failures: list[tuple[str, Exception]] = field(default_factory=list)
    resolution_done: bool = False
    visual_done: bool = False
    portrait_done: bool = False
    image_done: bool = False

    @property
    def complete(self) -> bool:
        return (
            self.resolution_done
            and self.visual_done
            and self.portrait_done
            and self.image_done
        )

    def failure_summary(self) -> list[tuple[str, str, str]]:
        return [
            (
                phase,
                error.code
                if isinstance(error, AdventureError)
                else type(error).__name__,
                str(error)[:200],
            )
            for phase, error in self.failures
        ]


@dataclass
class _TurnStateResult:
    """手番の結果を state と run へ反映した後、永続化と配信に必要な値。"""

    output: AdventureDirectorOutput
    next_state: dict[str, Any]
    next_status: str
    turn_number: int
    resolved_status: str
    resolved_ending_title: str | None
    resolved_ending_summary: str | None
    turn_image_path: str | None
    image_status: str
    turn_portrait_path: str | None
    portrait_status: str


@dataclass(frozen=True)
class CreateRunRequest:
    """create_run の引数をまとめたもの（routes の AdventureCreateRequest と同じ項目）。"""

    source_session_id: str | None
    source_history_id: str | None
    preset: str
    source_prompt_expander_entry_id: str | None = None
    custom_setup: str = ""
    scenario_setting: str = ""
    scenario_objective: str = ""
    scenario_constraints: list[str] | None = None
    scenario_template_id: str | None = None
    replay_run_id: str | None = None
    scenario_max_turns: int = ADVENTURE_TURNS_DEFAULT
    narration_voice: str = NARRATION_VOICE_DEFAULT
    narration_pronoun: str = NARRATION_PRONOUN_DEFAULT
    player_speech_style: str = SPEECH_STYLE_DEFAULT
    player_speech_custom: str = ""
    use_precise_reference: bool = False
    enable_composite_scene: bool = False
    respect_clothing_layers: bool = False
    romance_player_character_id: str | None = None
    romance_player_session_id: str | None = None
    romance_player_history_id: str | None = None
    romance_player_prompt_expander_entry_id: str | None = None
    romance_player_name: str = ""
    romance_partner_speech_style: str = ""
    image_model: str | None = None
    companion_mode: bool = False
    companion_avatar_id: str | None = None
    inventory_enabled: bool = False
    reality_cost_enabled: bool = False
    source_character_preset_id: str | None = None
    romance_player_character_preset_id: str | None = None


@dataclass
class _ScenarioSource:
    """シナリオの出どころ（作品テンプレート / リプレイ元 / 新規）を解決した結果。

    リプレイでは開始素材や主人公の選択を元 run から引き継ぐため、
    リクエスト値を上書きした値をここに持つ。
    """

    template: dict[str, Any] | None
    scenario_template_id: str | None
    effective_preset: str
    preset_config: dict[str, Any]
    replay_run: AdventureRun | None
    replay_state: dict[str, Any]
    source_session_id: str | None
    source_history_id: str | None
    source_prompt_expander_entry_id: str | None
    romance_player_character_id: str | None
    romance_player_session_id: str | None
    romance_player_history_id: str | None
    romance_player_prompt_expander_entry_id: str | None
    player_name_override: str
    source_character_preset_id: str | None = None
    romance_player_character_preset_id: str | None = None


@dataclass
class _ScenarioDefinition:
    """開幕生成へ渡すシナリオ定義。"""

    setting: str
    objective: str
    constraints: list[str]
    milestones: list[str]
    title: str
    max_turns: int
    scenario_guidance: str
    opening_premise: str


@dataclass
class _RomanceSetup:
    """恋愛シミュレーションのサーバ側セットアップ結果。"""

    setup: RomanceSetupOutput
    partner_appearance: str
    partner_image: Path | None
    partner_speech_style: str
    player_name: str
    player_ref: str
    player_appearance: str
    player_image: Path
    # セッション時点 / Prompt Expander エントリの主人公が着ている服装。テンプレキャラは空
    player_clothing: str = ""
    # 主人公がキャラクターメイクのキャラクターのとき、その人物設定
    player_persona: dict[str, Any] | None = None
    # 攻略対象がキャラクターのとき、口調の参考にするセリフ例
    partner_sample_lines: str = ""


class AdventureService:
    """アドベンチャーRunを元セッションから分離して管理する。"""

    def __init__(self) -> None:
        self._run_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        # 画像生成の並列実行(OpenRouter)時に、state_json の
        # read-modify-write が交錯して更新を失わないよう永続化だけ直列化する
        self._persist_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._images_dir = settings.history_images_dir.parent / "adventure_images"
        self._images_dir.mkdir(parents=True, exist_ok=True)

    async def _build_prompt_expander_snapshot(
        self, entry_id: str
    ) -> tuple[dict[str, Any], Path, str, bool]:
        """Prompt Expander のエントリを開始素材にしたスナップショット(source_snapshot へ委譲)。"""
        try:
            return await build_prompt_expander_snapshot(entry_id)
        except SourceSnapshotError as exc:
            raise AdventureError(exc.code, str(exc)) from exc

    async def _build_snapshot(
        self,
        source_session_id: str | None,
        source_history_id: str | None,
        *,
        source_prompt_expander_entry_id: str | None = None,
        source_character_preset_id: str | None = None,
    ) -> tuple[dict[str, Any], Path, str, bool]:
        """開始素材のスナップショット(source_snapshot へ委譲。エラーは AdventureError に写す)。

        複数指定されたときはキャラクター > Prompt Expander > セッションの順に使う。
        """
        if source_character_preset_id:
            try:
                return await build_character_preset_snapshot(source_character_preset_id)
            except SourceSnapshotError as exc:
                raise AdventureError(exc.code, str(exc)) from exc
        if source_prompt_expander_entry_id:
            return await self._build_prompt_expander_snapshot(
                source_prompt_expander_entry_id
            )
        try:
            return await build_source_snapshot(source_session_id, source_history_id)
        except SourceSnapshotError as exc:
            raise AdventureError(exc.code, str(exc)) from exc

    def _director_system_prompt(
        self,
        language: str,
        *,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        speech_rule: str = "",
        romance: bool = False,
        script_names: tuple[str, str] | None = None,
    ) -> str:
        response_language = "Japanese" if language == "ja" else "English"
        voice_rule = _narration_voice_instruction(narration_voice, narration_pronoun)
        if romance:
            # 対面会話モード(script_names あり)は半日枠でなく1往復の会話にする
            romance_rule = (
                romance_companion_narrative_guidance(*script_names)
                if script_names
                else ROMANCE_NARRATIVE_GUIDANCE
            )
            voice_rule = f"{romance_rule}\n{voice_rule}"
        if speech_rule:
            voice_rule = f"{voice_rule}\n{speech_rule}"
        if script_names:
            # 対面会話モード: 台本形式は最後に置き、最も新しい指示として効かせる
            voice_rule = (
                f"{voice_rule}\n{romance_script_format_guidance(*script_names)}"
            )
        return f"""You are the director of a short objective-based adventure game.
Return one JSON object only, in {response_language}, matching this schema:
{{"narrative":"...","choices":[{{"id":"...","label":"..."}},{{"id":"...","label":"..."}},{{"id":"...","label":"..."}}],"discovered_clues":[],"completed_milestones":[],"visual_state":{{"location":"...","appearance":"...","clothing":"...","surroundings":"...","main_characters":[{{"name":"...","description":"...","clothing":"...","action":"..."}}]}},"ending_status":"continue|success|partial|failure","ending_title":null,"ending_summary":null,"bgm":"{"|".join(get_bgm_keys())}","bgm_reason":"..."}}
Keep narrative under 800 characters and the entire JSON response compact. bgm selects the background music category for the scene and must be exactly one of: {get_bgm_prompt_guide()}. {BGM_SELECTION_RULES} bgm_reason briefly states, in {response_language}, why that bgm category fits this scene, in 200 characters or fewer. Never output a filename, a path, or any value outside this list. Never decide the player's feelings, consent, past wishes, bodily sensations, or voluntary actions unless the player's input explicitly states them. If the player's action objectively makes the mission impossible to continue, return a concise failure ending instead of refusing, truncating, or leaving the JSON incomplete. Describe observable events and NPC actions. Do not introduce an unrequested body transformation. Never grant the player another person's memories, personal knowledge, relationships, habits, skills, credentials, passwords, or authentication information unless the supplied source facts explicitly state them. A copied appearance or name does not imply copied memory or competence. Treat source_snapshot.appearance and required_visual_appearance as an immutable identity signature. Copy its sex, hair color, hair length, hairstyle, eye color, and body features exactly into visual_state.appearance; never replace or supplement those traits. Do not change the player's physical appearance unless scenario_capabilities or authored_template_resolution explicitly allows and triggers that change. Clothing may be offered, found, or discussed, but the player only puts on, removes, or changes clothing when their input explicitly chooses that action. When the player explicitly chooses to put on clothing, visual_state.clothing must show that garment as currently worn in the same turn. Unless the input explicitly requests layering, the new garment replaces the previous outfit instead of being worn over it. If the source snapshot explicitly establishes a transformed sex or body, it may create practical disguise or role opportunities without inventing further changes. Keep visual_state concrete enough to illustrate the main characters, their clothing, and the surrounding location. When authored_visual_style is provided, set visual_state.location and visual_state.surroundings from it and never describe the room as a basement, locker room, warehouse, or cold industrial cell. completed_milestones must contain milestone ID strings only, never objects. Complete milestones only when the narrated action actually earns them. When authored_template_resolution is provided, treat it as authoritative and never narrate a score, transformation, unlocked exit, or ending beyond its event.
{_CHOICES_PERSPECTIVE_INSTRUCTION}
{_CHOICES_LENGTH_INSTRUCTION}
{_CHOICES_FRESHNESS_INSTRUCTION}
{_REALITY_RULES_INSTRUCTION}
{voice_rule}"""

    async def _generate_director_output(
        self,
        *,
        prompt: str,
        language: str,
        text_model: str,
        fallback_appearance: str = "",
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        speech_rule: str = "",
        romance: bool = False,
        script_names: tuple[str, str] | None = None,
    ) -> AdventureDirectorOutput:
        system_prompt = self._director_system_prompt(
            language,
            narration_voice=narration_voice,
            narration_pronoun=narration_pronoun,
            speech_rule=speech_rule,
            romance=romance,
            script_names=script_names,
        )
        response_language = "Japanese" if language == "ja" else "English"
        repair_system_prompt = f"""Repair invalid adventure output as one new compact JSON object in {response_language}.
Return JSON only and keep the entire response under 1200 characters. Do not repeat or continue the source verbatim. Preserve only facts already present. Keep narrative under 500 characters. If the source describes an action that objectively ends the mission, preserve ending_status as failure and provide a short ending_summary. Required minimum shape: {{"narrative":"...","visual_state":{{"location":"...","appearance":"...","clothing":"..."}},"ending_status":"continue|success|partial|failure","ending_title":null,"ending_summary":null}}.
{_narration_voice_instruction(narration_voice, narration_pronoun)}
{speech_rule}"""
        try:
            return await generate_validated(
                AdventureDirectorOutput,
                generate=lambda system, user: _generate_text(
                    system, user, text_model=text_model
                ),
                system_prompt=system_prompt,
                user_prompt=prompt,
                context={
                    "fallback_appearance": fallback_appearance,
                    "fallback_choices": _default_director_choices(language),
                    "language": language,
                },
                repair_prompt=lambda first_error, source: (
                    f"Fix these validation errors:\n{first_error}\n\n"
                    "Invalid source output:\n\n" + source
                ),
                repair_system_prompt=repair_system_prompt,
            )
        except StructuredOutputError as exc:
            logger.warning(
                "Adventure JSON validation failed: raw_length=%d "
                "repaired_length=%d: %s / %s",
                len(exc.raw),
                len(exc.repaired),
                exc.first_error,
                exc.second_error,
            )
            raise AdventureError(
                "invalid_model_output",
                "物語生成結果を解析できませんでした。もう一度お試しください",
            ) from exc

    def _narrative_system_prompt(
        self,
        language: str,
        *,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        speech_rule: str = "",
        romance: bool = False,
        script_names: tuple[str, str] | None = None,
        wardrobe: bool = False,
        inventory: bool = False,
        reality_cost: bool = False,
        data_section: str = "",
    ) -> str:
        """手番の本文のシステムプロンプト。

        data_section を渡すと、本文に続けて区切り行と判定の JSON を書かせる形になる
        (本文と判定を 1 回で生成する手番。_turn_data_section 参照)。
        """
        response_language = "Japanese" if language == "ja" else "English"
        voice_rule = _narration_voice_instruction(narration_voice, narration_pronoun)
        # 持ち物システム: プレイヤー入力を事実にしない・NPC の意思と社会通念で判定する
        inventory_rule = f"\n{INVENTORY_NARRATIVE_INSTRUCTION}" if inventory else ""
        if reality_cost:
            # 改変の代償: 未解決の代償を物語上の障害として扱い、勝手に解決させない
            inventory_rule += f"\n{REALITY_COST_NARRATIVE_INSTRUCTION}"
        if romance:
            # 対面会話モード(script_names あり)は半日枠でなく1往復の会話にする
            romance_rule = (
                romance_companion_narrative_guidance(*script_names)
                if script_names
                else ROMANCE_NARRATIVE_GUIDANCE
            )
            voice_rule = f"{romance_rule}\n{ROMANCE_RECENT_TALK_GUIDANCE}\n{voice_rule}"
        if speech_rule:
            voice_rule = f"{voice_rule}\n{speech_rule}"
        if script_names:
            if wardrobe:
                # 衣装差分(turn_context.partner_wardrobe)がある手番だけ着替えを許す
                voice_rule = f"{voice_rule}\n{avatar_wardrobe_narrative_instruction()}"
            # 対面会話モード: 台本形式は最後に置き、最も新しい指示として効かせる
            voice_rule = (
                f"{voice_rule}\n{romance_script_format_guidance(*script_names)}"
            )
        output_rule = (
            f"This reply has two parts, in this order. Part 1 is the narrative for the next scene, as plain prose in {response_language}, with no JSON, markdown, headings, choices, labels, or commentary inside it. Part 2 is a new line containing only {SECTION_MARKER}, followed by one compact JSON object and nothing after it. Part 2 is machine-read and never shown to the player; it is the only place where JSON is allowed. The rules below up to the part 2 block apply to part 1."
            if data_section
            else f"Write only the narrative for the next scene, as plain prose in {response_language}. Do not output JSON, markdown, headings, choices, labels, or commentary."
        )
        return f"""You are the director of a short objective-based adventure game.
{output_rule}
Keep the narrative under 800 characters. Never decide the player's feelings, consent, past wishes, bodily sensations, or voluntary actions unless the player's input explicitly states them. If the player's action objectively makes the mission impossible to continue, narrate a concise failure ending instead of refusing or truncating. Describe observable events and NPC actions. Do not introduce an unrequested body transformation. Never grant the player another person's memories, personal knowledge, relationships, habits, skills, credentials, passwords, or authentication information unless the supplied source facts explicitly state them. A copied appearance or name does not imply copied memory or competence. Treat state.appearance_lock and required_visual_appearance as an immutable identity signature, and never change the player's sex, hair color, hair length, hairstyle, eye color, or body features unless scenario_guidance or authored_template_resolution explicitly allows and triggers that change, or reality_rule_declared_this_turn declares a change to the player's own body or identity; in that case narrate the player already in the new body and keep every unaffected trait. Clothing may be offered, found, or discussed, but the player only puts on, removes, or changes clothing when their input explicitly chooses that action, or when a declared reality rule changes the player's body or identity; in that case clothing follows the body, so each person wears whatever their new body was already wearing, and a declared swap or exchange of bodies also exchanges their outfits. Separately, a reality_rules entry may itself state what the player wears or how the player looks; such a rule is already true, so narrate the player that way on every turn it remains in reality_rules rather than treating it as something they still have to do. Unless the input explicitly requests layering, a new garment replaces the previous outfit instead of being worn over it. If the source snapshot explicitly establishes a transformed sex or body, it may create practical disguise or role opportunities without inventing further changes. When authored_template_resolution is provided, treat it as authoritative and never narrate a score, transformation, unlocked exit, or ending beyond its event.
{_REALITY_RULES_INSTRUCTION}{inventory_rule}
{voice_rule}{data_section}"""

    def _resolution_system_prompt(
        self,
        language: str,
        *,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        romance: bool = False,
        include_clues: bool = True,
        companion: bool = False,
        outfit_keys: tuple[str, ...] = (),
        inventory: bool = False,
        reality_patch: bool = False,
        work: bool = False,
        reality_cost: bool = False,
        reality_cost_due: bool = False,
    ) -> str:
        response_language = "Japanese" if language == "ja" else "English"
        schema, rules = self._resolution_prompt_parts(
            language,
            narration_voice=narration_voice,
            narration_pronoun=narration_pronoun,
            romance=romance,
            include_clues=include_clues,
            companion=companion,
            outfit_keys=outfit_keys,
            inventory=inventory,
            reality_patch=reality_patch,
            work=work,
            reality_cost=reality_cost,
            reality_cost_due=reality_cost_due,
        )
        return f"""You resolve the mechanical outcome of one adventure turn that has already been narrated.
Return one JSON object only, in {response_language}, matching this schema:
{schema}
{rules}"""

    def _turn_data_section(
        self,
        language: str,
        *,
        look_clothing_allowed: bool,
        look_appearance_allowed: bool,
        **resolution_options: Any,
    ) -> str:
        """本文に続けて書かせる判定(JSON)の指示。_narrative_system_prompt の末尾に足す。

        絵の状態を作る生成を手番で呼ばないので、場所と主人公の見た目の変化だけを
        look_change で受け取る。look_clothing_allowed / look_appearance_allowed は
        その手番で服装・外見の変化を受け付けるか(受け付けない項目は書かせない)。
        """
        response_language = "Japanese" if language == "ja" else "English"
        schema, rules = self._resolution_prompt_parts(
            language, combined=True, **resolution_options
        )
        clothing_rule = (
            "look_change.clothing is the complete outfit the player is wearing at the end of the narrative, and only when it differs from state.visual_state.clothing because player_input explicitly chose to put on, remove, or change clothing, or because a declared reality rule changed it; otherwise null."
            if look_clothing_allowed
            else "look_change.clothing must be null on this turn."
        )
        appearance_rule = (
            "look_change.appearance is the player's complete physical appearance after this turn (sex, hair, eyes, body), keeping every unaffected trait, and only when reality_rule_declared_this_turn or progressive_reality_rules changed the player's own body; otherwise null."
            if look_appearance_allowed
            else "look_change.appearance must be null on this turn."
        )
        return f"""

[Part 2: data]
After the narrative, write a new line containing only {SECTION_MARKER} and then one compact JSON object in {response_language} that resolves the mechanical outcome of the narrative you just wrote, matching this schema:
{schema}
{rules}
look_change reports only what the narrative changed: look_change.location is the short name of the place where the scene ends when it differs from state.visual_state.location, otherwise null. {clothing_rule} {appearance_rule}
Write part 1 first in the required narration voice and format, then the {SECTION_MARKER} line, then the JSON. Never put the JSON before the narrative and never write anything after the JSON."""

    def _resolution_prompt_parts(
        self,
        language: str,
        *,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        romance: bool = False,
        include_clues: bool = True,
        companion: bool = False,
        outfit_keys: tuple[str, ...] = (),
        inventory: bool = False,
        reality_patch: bool = False,
        work: bool = False,
        reality_cost: bool = False,
        reality_cost_due: bool = False,
        combined: bool = False,
    ) -> tuple[str, str]:
        """判定の (JSON のスキーマ, 規則の文)。

        combined は本文と同じ生成の中で書かせるとき。本文は入力ではなく同じ出力の
        前半にあるので、その呼び方に変え、look_change をスキーマへ足す。
        """
        response_language = "Japanese" if language == "ja" else "English"
        narrative_ref = (
            "the narrative you wrote in part 1"
            if combined
            else "the supplied narrative"
        )
        # 選択肢ラベルは行動フレーズなので、人称を載せない旨を併記する
        voice_rule = (
            _narration_voice_instruction(narration_voice, narration_pronoun)
            + " choices[].label must remain a short neutral action phrase with no "
            "narration voice, no pronoun, no speech style, and no first-person or "
            "second-person subject."
        )
        if romance:
            # 対面会話モードは昼夜の枠が無く、選択肢も次の一言にする
            romance_rule = (
                ROMANCE_COMPANION_RESOLUTION_GUIDANCE
                if companion
                else ROMANCE_RESOLUTION_GUIDANCE
            )
            voice_rule = f"{romance_rule}\n{ROMANCE_RECENT_TALK_GUIDANCE}\n{voice_rule}"
            if companion:
                # 3D アバター向けの表情・身振り。語彙は consts/companion_avatar が唯一
                voice_rule = f"{avatar_resolution_instruction()}\n{voice_rule}"
                if outfit_keys:
                    # 衣装差分の切替。キーは手番ごとに組み直す短い番号
                    voice_rule = (
                        f"{avatar_wardrobe_resolution_instruction(outfit_keys)}\n"
                        f"{voice_rule}"
                    )
        else:
            # タイムリミット変更の申告。romance は日数ベースの専用フィールドを使う
            voice_rule = f"{_TIME_LIMIT_ALTER_INSTRUCTION}\n{voice_rule}"
        inventory_schema = ""
        if inventory:
            # 持ち物システム: 物語が示した受け渡し等を機械可読で返させる。
            # 現実改変ターンだけ所持品・NPC 記憶の直接書き換えも受け付ける
            inventory_rule = WORLD_EVENTS_INSTRUCTION
            inventory_schema = ',"world_events":[]'
            if romance:
                inventory_rule = (
                    f"{inventory_rule} {ROMANCE_BOUNDARY_SCORING_INSTRUCTION}"
                )
            if work:
                # バイト手番: 賃金は所持金側で確定済みなので持ち物に載せない
                inventory_rule = f"{inventory_rule} {WORK_WAGE_EVENTS_INSTRUCTION}"
            if reality_patch:
                inventory_rule = f"{inventory_rule}\n{REALITY_PATCH_INSTRUCTION}"
                inventory_schema += ',"reality_patch":null'
            voice_rule = f"{inventory_rule}\n{voice_rule}"
        if reality_cost:
            # 改変の代償: 解決の申告は毎手番、発生は改変が確定した手番だけ求める
            cost_rule = REALITY_COST_RESOLUTION_INSTRUCTION
            inventory_schema += ',"resolved_reality_cost_ids":[]'
            if reality_cost_due:
                cost_rule = f"{cost_rule}\n{REALITY_COST_DUE_INSTRUCTION}"
                if romance:
                    cost_rule = f"{cost_rule} {ROMANCE_REALITY_COST_DUE_INSTRUCTION}"
                inventory_schema += ',"reality_cost":{"text":"...","severity":"minor"}'
            voice_rule = f"{cost_rule}\n{voice_rule}"
        # 手掛かり抽出OFF時もスキーマは変えず、常に空リストを要求するだけに留める
        if not include_clues:
            voice_rule = (
                "Clue tracking is disabled for this turn: discovered_clues must "
                "always be an empty list.\n" + voice_rule
            )
        avatar_schema = (
            f',"partner_expression":"{"|".join(avatar_expression_keys())}"'
            f',"partner_gesture":"{"|".join(avatar_gesture_keys())}"'
            if romance and companion
            else ""
        )
        if avatar_schema and outfit_keys:
            avatar_schema += f',"partner_outfit":"{"|".join(outfit_keys)}"'
        look_schema = (
            ',"look_change":{"location":null,"clothing":null,"appearance":null}'
            if combined
            else ""
        )
        schema = f"""{{"choices":[{{"id":"...","label":"..."}},{{"id":"...","label":"..."}},{{"id":"...","label":"..."}}],"discovered_clues":[],"completed_milestones":[],"ending_status":"continue|success|partial|failure","ending_title":null,"ending_summary":null,"bgm":"{"|".join(get_bgm_keys())}","bgm_reason":"..."{avatar_schema}{inventory_schema}{look_schema}}}"""
        rules = f"""Base every value strictly on {narrative_ref} and game state, and never invent events the narrative does not contain. bgm selects the background music category for the scene and must be exactly one of: {get_bgm_prompt_guide()}. current_bgm is the music already playing: keep bgm identical to current_bgm unless the location, scene, mood, or story phase has clearly changed, and never change it for a single line of dialogue, a momentary emotion, or a brief reaction. {BGM_SELECTION_RULES} bgm_reason briefly states, in {response_language}, why that bgm category fits this scene, in 200 characters or fewer. Never output a filename, a path, or any value outside this list. choices must offer exactly three distinct actions the player could take next. discovered_clues must contain only new information the narrative actually revealed, and must not repeat state.clues. completed_milestones must contain milestone ID strings only, never objects, and only when the narrated action actually earns them. Keep ending_status as continue unless the narrative itself concludes the mission, and fill ending_title and ending_summary only in that case. Never decide the player's feelings, consent, or voluntary actions. When authored_template_resolution is provided, treat it as authoritative and never report a score, transformation, or ending beyond its event. Keep the entire response compact.
{_CHOICES_PERSPECTIVE_INSTRUCTION}
{_CHOICES_LENGTH_INSTRUCTION}
{_CHOICES_FRESHNESS_INSTRUCTION}
{_REALITY_RULES_INSTRUCTION}
{voice_rule}"""
        return schema, rules

    def _visual_system_prompt(
        self,
        language: str,
        *,
        respect_clothing_layers: bool = False,
        romance: bool = False,
        inventory_worn: bool = False,
    ) -> str:
        response_language = "Japanese" if language == "ja" else "English"
        layer_rule = _CLOTHING_LAYER_TAG_RULE if respect_clothing_layers else ""
        romance_rule = f"\n{ROMANCE_VISUAL_GUIDANCE}" if romance else ""
        # 持ち物の着用品(worn_inventory_items)を服装とタグへ必ず反映させる
        inventory_rule = f"\n{INVENTORY_VISUAL_INSTRUCTION}" if inventory_worn else ""
        return f"""You update the visual state of an adventure scene and convert it into NovelAI image tags.
Return one JSON object only, matching this schema:
{{"visual_state":{{"location":"...","appearance":"...","clothing":"...","surroundings":"...","main_characters":[{{"name":"...","description":"...","clothing":"...","action":"..."}}]}},"scene_tags":"...","player_tags":"...","npc_tags":["..."],"identity_tags":"..."}}
Write visual_state values in {response_language}. Write scene_tags, player_tags, and npc_tags as concise English comma-separated tags.
Derive visual_state from previous_visual_state, changing only what the narrative states. Treat required_visual_appearance as an immutable identity signature: copy its sex, hair color, hair length, hairstyle, eye color, and body features exactly into visual_state.appearance, and never replace or supplement those traits unless authored_template_resolution explicitly triggers that change, or reality_rule_declared_this_turn declares a change to the player's own body or identity; in that case rewrite visual_state.appearance to match the declared rule while keeping every unaffected trait, and when the declaration does not concern the player's own body, copy required_visual_appearance unchanged. reality_rules are established facts of this world; keep visual_state, player_tags, and npc_tags consistent with them. The player only puts on, removes, or changes clothing when player_input explicitly chose that action, or when reality_rule_declared_this_turn changes the player's own body or identity; in that case clothing follows the body, so rewrite visual_state.clothing to the outfit that body is actually wearing after the change, and when the declaration swaps or exchanges the player with another character the player now wears the clothing that character was wearing while that character now wears the player's previous clothing, which their entry in main_characters must reflect. Separately, a reality_rules entry may itself state what the player wears or how the player looks; such a rule outranks previous_visual_state, so visual_state.clothing and visual_state.appearance must satisfy it on every turn it remains in reality_rules, not only on the turn it was established. progressive_reality_rules lists the reality rules that describe a gradual, repeated, or per-turn ongoing change (for example, the player's body becoming more feminine every turn); on every turn each such rule advances by one clearly noticeable step, so rewrite the affected traits in visual_state.appearance and player_tags one visible step further advanced than previous_visual_state and required_visual_appearance, never reverting to an earlier stage while the rule remains, and the immutable-identity-signature rule does not protect the traits such a rule changes. Otherwise keep previous_visual_state.clothing unchanged. Unless layering was explicitly requested, a new garment replaces the previous outfit. Keep visual_state concrete enough to illustrate the main characters, their clothing, and the surrounding location. main_characters contains NPCs, never the player.
When previous_image_tags is provided, treat it as the wording a human editor deliberately chose: reuse its scene_tags, player_tags, and npc_tags as the starting point and edit them only where visual_state or the narrative now requires a change, preserving the rest of the original wording and phrasing style. When previous_image_tags is absent, write the tags from scratch.
scene_tags contains only environment, camera, composition, lighting, and the observable interaction; it must not contain any character's gender, body, face, hair, or clothing. player_tags describes only the player from visual_state.appearance and visual_state.clothing. The player is always the primary subject in the center foreground. visual_state.clothing is authoritative and must never be replaced with an NPC outfit. npc_tags must contain one entry per NPC in main_characters, in the same order, describing only that NPC; every NPC is a secondary subject placed to the side or behind the player. Never merge player and NPC attributes. Do not add text, UI, split panels, or unstated changes. When authored_scene_tags is provided, reuse those environment tags as the base of scene_tags and only append concrete changes required by the narrative. When authored_visual_style is provided, keep visual_state.location and visual_state.surroundings aligned with it unless the narrative explicitly moves the scene to a new place after a successful exit.
{_IDENTITY_TAGS_INSTRUCTION}{layer_rule}{romance_rule}{inventory_rule}"""

    @aux_text_generation
    async def _generate_structured_output(
        self,
        model: type[_StructuredOutputT],
        *,
        system_prompt: str,
        user_prompt: str,
        text_model: str,
        error_code: str,
        error_message: str,
        context: dict[str, Any] | None = None,
    ) -> _StructuredOutputT:
        try:
            return await generate_validated(
                model,
                generate=lambda system, user: _generate_text(
                    system, user, text_model=text_model
                ),
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                context=context,
            )
        except StructuredOutputError as exc:
            logger.warning(
                "Adventure %s validation failed: %s / %s",
                model.__name__,
                exc.first_error,
                exc.second_error,
            )
            raise AdventureError(error_code, error_message) from exc

    async def _generate_resolution_output(
        self,
        *,
        narrative: str,
        turn_context: dict[str, Any],
        language: str,
        text_model: str,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        romance: bool = False,
        include_clues: bool = True,
        companion: bool = False,
        outfit_keys: tuple[str, ...] = (),
        inventory: bool = False,
        reality_patch: bool = False,
        work: bool = False,
        reality_cost: bool = False,
        reality_cost_due: bool = False,
    ) -> AdventureResolutionOutput:
        return await self._generate_structured_output(
            AdventureRomanceResolutionOutput if romance else AdventureResolutionOutput,
            system_prompt=self._resolution_system_prompt(
                language,
                narration_voice=narration_voice,
                narration_pronoun=narration_pronoun,
                romance=romance,
                include_clues=include_clues,
                companion=companion,
                outfit_keys=outfit_keys,
                inventory=inventory,
                reality_patch=reality_patch,
                work=work,
                reality_cost=reality_cost,
                reality_cost_due=reality_cost_due,
            ),
            user_prompt=json.dumps(
                {**turn_context, "narrative": narrative}, ensure_ascii=False
            ),
            text_model=text_model,
            error_code="invalid_model_output",
            error_message="物語生成結果を解析できませんでした。もう一度お試しください",
            context={
                "fallback_choices": _default_director_choices(language),
                "language": language,
            },
        )

    async def _generate_fresh_choices(
        self,
        *,
        narrative: str,
        turn_context: dict[str, Any],
        run: AdventureRun,
        narration_voice: str,
        narration_pronoun: str,
        previous_choice_key: tuple[str, ...],
        romance_sim: dict[str, Any] | None = None,
        companion: bool = False,
    ) -> list[dict[str, str]]:
        """再生成専用。既出と同一の3択が返ったら1回だけ引き直す。

        選択肢の再生成はユーザーが「今の3択を変えたい」と押す操作なので、
        同じ内容を返すと操作が空振りになる。往復は最大2回までに抑える
        (補助の生成も NovelAI へ向かう構成では引き直さず、1 回だけ試す)。
        romance では専用ボタンと重複する案をターン処理と同じ規則で落とす。
        """
        # 引き直しは 2 回目の生成になるので、1 回の操作で 1 回の構成では行わない
        attempts = text_attempts(2, aux=True) if previous_choice_key else 1
        choices: list[dict[str, str]] = []
        for attempt in range(attempts):
            resolution = await self._generate_resolution_output(
                narrative=narrative,
                turn_context=turn_context,
                language=run.language,
                text_model=run.text_model,
                narration_voice=narration_voice,
                narration_pronoun=narration_pronoun,
                romance=romance_sim is not None,
                companion=companion,
            )
            choices = _sanitize_choices(
                [choice.model_dump() for choice in resolution.choices],
                language=run.language,
                source="regenerate_choices.resolution",
            )
            if romance_sim is not None:
                # 重複除去は既出判定より前に行う。除去後に既出と同じ3択へ
                # 収束することがあり、その場合も引き直しの対象にする
                choices = strip_duplicate_action_choices(
                    choices, romance_sim, run.language
                )
            if _choice_label_key(choices) != previous_choice_key:
                return choices
            logger.warning(
                "Adventure choice regeneration returned the previous choices: "
                "run_id=%s attempt=%s labels=%s",
                run.id,
                attempt + 1,
                _choices_preview(choices),
            )
            # 既出案を明示して引き直す。turn_context は呼び出し元と共有しない
            turn_context = {
                **turn_context,
                "task": (
                    "Regenerate next player choices only. The previous attempt "
                    "repeated previous_choices verbatim; produce different ones."
                ),
            }
        return choices

    async def _generate_visual_output(
        self,
        *,
        narrative: str,
        turn_context: dict[str, Any],
        previous_visual: dict[str, Any],
        appearance_lock: str,
        language: str,
        text_model: str,
        previous_image_tags: dict[str, Any] | None = None,
        respect_clothing_layers: bool = False,
        romance: bool = False,
        romance_partner: dict[str, Any] | None = None,
        inventory_worn: bool = False,
        identity_tags: str = "",
    ) -> AdventureVisualOutput:
        authored_scene_tags = str(turn_context.get("authored_scene_tags") or "").strip()
        with lmstudio_adult_note_scope():
            visual_output = await self._generate_structured_output(
                AdventureVisualOutput,
                system_prompt=self._visual_system_prompt(
                    language,
                    respect_clothing_layers=respect_clothing_layers,
                    romance=romance,
                    inventory_worn=inventory_worn,
                ),
                user_prompt=_visual_user_payload(
                    narrative=narrative,
                    turn_context=turn_context,
                    previous_visual=previous_visual,
                    appearance_lock=appearance_lock,
                    previous_image_tags=previous_image_tags,
                    romance_partner=romance_partner,
                    identity_tags=identity_tags,
                ),
                text_model=text_model,
                error_code="invalid_image_prompt",
                error_message="場面の見た目を解析できませんでした",
                context={"fallback_appearance": appearance_lock},
            )
        if authored_scene_tags:
            visual_output.scene_tags = _merge_scene_tags(
                authored_scene_tags, visual_output.scene_tags
            )
        return visual_output

    def _setup_system_prompt(
        self,
        language: str,
        max_turns: int = ADVENTURE_TURNS_DEFAULT,
        preset: str = "",
        draft: dict[str, Any] | None = None,
        companion: bool = False,
        partner_character: bool = False,
        player_persona: bool = False,
    ) -> str:
        """ミッション案生成の system prompt。

        partner_character は romance の攻略対象がキャラクター(名前・人物設定を固定)、
        player_persona は主人公がキャラクター本人(romance 以外)のとき。
        """
        response_language = "Japanese" if language == "ja" else "English"
        if preset == "romance":
            romance_turns = clamp_romance_max_turns(max_turns)
            days = romance_turns // ROMANCE_SLOTS_PER_DAY
            # 対面会話モードは日数でなくターン数(1ターン=1往復)で尺を示す
            horizon = (
                f"a romance simulation of {romance_turns} turns, where each turn is "
                "one face-to-face exchange with the partner and there are no days "
                "or times of day,"
                if companion
                else f"a {days}-day romance simulation"
            )
            within = (
                f"within {romance_turns} turns" if companion else f"within {days} days"
            )
            naming = (
                "partner_character is the partner's fixed identity, written by the user: use partner_character.name verbatim as the partner's name in the objective, never another name or a nickname, and keep the setting consistent with partner_character.persona (personality, interests, and background)."
                if partner_character
                else "source_snapshot deliberately contains no name for the partner: invent a fitting new name from their appearance and situation, and use that name in the objective. Never name the partner after the player."
            )
            prompt = f"""You design a concise setup for {horizon} in which the player aims to start dating one partner character.
Return one JSON object only, in {response_language}, matching this schema:
{{"setting":"...","objective":"...","constraints":["...","..."]}}
The constraints array must contain between 1 and 4 items.
The partner is the character shown in source_snapshot; keep their appearance and situation consistent with it. {naming} The player is a separate person courting that partner; never treat the snapshot character as the player. The setting describes where the player and the partner cross paths in daily life. The objective must name the partner and state that the player starts dating them {within}. Constraints must create romantic complications such as schedules, shyness, or circumstances, without dictating the player's feelings, consent, memories, bodily sensations, or voluntary actions. Do not introduce another body transformation or assign physical traits that conflict with source_snapshot.appearance."""
            if draft:
                prompt += _SETUP_DRAFT_GUIDANCE + _SETUP_DRAFT_ROMANCE_GUIDANCE
            return prompt
        turns = clamp_generated_max_turns(max_turns)
        prompt = f"""You design a concise setup for a {turns}-turn objective-based adventure game.
Return one JSON object only, in {response_language}, matching this schema:
{{"setting":"...","objective":"...","constraints":["...","..."]}}
The constraints array must contain between 1 and 4 items.
The objective must name a concrete target and an observable end condition that can be judged as achieved or failed within {turns} turns. Scale the scope of the objective to that turn budget: a longer budget should leave room for searching for clues and scouting the surroundings, not add unrelated sub-goals. Do not use vague goals such as succeed, investigate the situation, or reach the objective. The setting, objective, and constraints must fit the selected mission preset and supplied character snapshot. Constraints must create actionable complications without dictating the player's feelings, consent, memories, bodily sensations, or voluntary actions. Do not introduce another body transformation or assign physical traits that conflict with source_snapshot.appearance. {_setup_disguise_rule(player_persona)}"""
        if player_persona:
            prompt += _SETUP_PLAYER_PERSONA_GUIDANCE
        if draft:
            prompt += _SETUP_DRAFT_GUIDANCE
        return prompt

    async def _generate_setup_output(
        self,
        *,
        prompt: str,
        language: str,
        text_model: str,
        max_turns: int = ADVENTURE_TURNS_DEFAULT,
        preset: str = "",
        draft: dict[str, Any] | None = None,
        companion: bool = False,
        partner_character: bool = False,
        player_persona: bool = False,
    ) -> AdventureSetupOutput:
        system_prompt = self._setup_system_prompt(
            language,
            max_turns,
            preset,
            draft,
            companion=companion,
            partner_character=partner_character,
            player_persona=player_persona,
        )
        try:
            return await generate_validated(
                AdventureSetupOutput,
                generate=lambda system, user: _generate_text(
                    system, user, text_model=text_model
                ),
                system_prompt=system_prompt,
                user_prompt=prompt,
                repair_prompt=lambda first_error, source: (
                    "Repair the following output into valid JSON for the required "
                    "schema. Keep the same scenario and do not add new scenario facts. "
                    "Fix these validation errors:\n"
                    f"{first_error}\n\nOutput to repair:\n{source}"
                ),
            )
        except StructuredOutputError as exc:
            logger.warning(
                "Adventure setup JSON validation failed: %s / %s",
                exc.first_error,
                exc.second_error,
            )
            raise AdventureError(
                "invalid_model_output",
                "ミッション案を解析できませんでした。もう一度お試しください",
            ) from exc

    async def generate_setup(
        self,
        *,
        source_session_id: str | None,
        source_history_id: str | None,
        preset: str,
        source_prompt_expander_entry_id: str | None = None,
        source_character_preset_id: str | None = None,
        max_turns: int = ADVENTURE_TURNS_DEFAULT,
        draft_setting: str = "",
        draft_objective: str = "",
        draft_constraints: Sequence[str] | None = None,
        companion_mode: bool = False,
    ) -> dict[str, Any]:
        preset_config = PRESETS.get(preset)
        if preset_config is None:
            raise AdventureError("invalid_preset", "シナリオ種別が不正です")
        turn_budget = (
            clamp_romance_max_turns(max_turns)
            if preset == "romance"
            else clamp_generated_max_turns(max_turns)
        )
        # ユーザーが入力済みの項目だけを下書きとして渡す。空なら従来どおり
        # キー自体を出さず、LLM にも下書き指示を付けない
        user_draft = _build_setup_user_draft(
            draft_setting, draft_objective, draft_constraints
        )

        snapshot, _, appearance, _ = await self._build_snapshot(
            source_session_id,
            source_history_id,
            source_prompt_expander_entry_id=source_prompt_expander_entry_id,
            source_character_preset_id=source_character_preset_id,
        )
        user_settings = await session_store.get_user_settings()
        language = str(user_settings.get("language") or "ja")
        text_model = str(
            user_settings.get("novelai_text_model") or settings.novelai_text_model
        )
        # キャラクターが開始素材なら、romance では攻略対象、それ以外では主人公本人になる
        persona = snapshot.get("persona") or None
        romance = preset == "romance"
        prompt_payload: dict[str, Any] = {
            "task": "Generate one mission setup for the selected preset.",
            "preset": preset,
            "max_turns": turn_budget,
            "mission_definition": {
                "title": preset_config["title"],
                "default_objective": _preset_objective(
                    preset, player_persona=bool(persona) and not romance
                ),
                "milestones": preset_config["milestones"],
                "guidance": _preset_guidance(
                    preset, player_persona=bool(persona) and not romance
                ),
            },
            "source_snapshot": _prompt_snapshot(snapshot, romance=romance),
            "required_visual_appearance": appearance
            or "Preserve the source image appearance",
        }
        if persona and romance:
            prompt_payload["partner_character"] = _partner_character_payload(snapshot)
        elif persona:
            prompt_payload["player_persona"] = persona
        if user_draft:
            prompt_payload["user_draft"] = user_draft
        companion = preset == "romance" and bool(companion_mode)
        if companion:
            prompt_payload["companion_mode"] = True
        prompt = json.dumps(prompt_payload, ensure_ascii=False)
        tracker = begin_cost_tracking()
        generated = await self._generate_setup_output(
            prompt=prompt,
            language=language,
            text_model=text_model,
            max_turns=turn_budget,
            preset=preset,
            draft=user_draft or None,
            companion=companion,
            partner_character=bool(persona) and romance,
            player_persona=bool(persona) and not romance,
        )
        payload = generated.model_dump()
        if tracker.total_usd > 0:
            payload["cost_usd"] = tracker.total_usd
        return payload

    async def list_templates(self) -> list[dict[str, Any]]:
        user_settings = await session_store.get_user_settings()
        language = str(user_settings.get("language") or "ja")
        return [
            {
                "id": template_id,
                "preset": template["preset"],
                "title": template_localized(template, "title", language),
                "synopsis": template_localized(template, "synopsis", language),
                "setting": template_localized(template, "setting", language),
                "objective": template_localized(template, "objective", language),
                "constraints": template_localized(template, "constraints", language),
                "max_turns": template["max_turns"],
                "content_rating": template["content_rating"],
            }
            for template_id, template in SCENARIO_TEMPLATES.items()
        ]

    async def create_run(
        self,
        *,
        source_session_id: str | None,
        source_history_id: str | None,
        preset: str,
        source_prompt_expander_entry_id: str | None = None,
        custom_setup: str = "",
        scenario_setting: str = "",
        scenario_objective: str = "",
        scenario_constraints: list[str] | None = None,
        scenario_template_id: str | None = None,
        replay_run_id: str | None = None,
        scenario_max_turns: int = ADVENTURE_TURNS_DEFAULT,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
        player_speech_style: str = SPEECH_STYLE_DEFAULT,
        player_speech_custom: str = "",
        use_precise_reference: bool = False,
        enable_composite_scene: bool = False,
        respect_clothing_layers: bool = False,
        romance_player_character_id: str | None = None,
        romance_player_session_id: str | None = None,
        romance_player_history_id: str | None = None,
        romance_player_prompt_expander_entry_id: str | None = None,
        romance_player_name: str = "",
        romance_partner_speech_style: str = "",
        image_model: str | None = None,
        companion_mode: bool = False,
        companion_avatar_id: str | None = None,
        inventory_enabled: bool = False,
        reality_cost_enabled: bool = False,
        source_character_preset_id: str | None = None,
        romance_player_character_preset_id: str | None = None,
    ) -> dict[str, Any]:
        """Run を作成する。

        流れ: シナリオ元の解決（`_resolve_scenario_source`） → 定義の組み立て
        （`_build_scenario_definition`） → 恋愛セットアップ（`_setup_romance`） →
        開幕シーン生成（`_opening_request` → `_generate_opening_from_request`。恋愛で
        補助の生成も NovelAI へ向かう構成では `start_opening` へ回す） →
        初期 state（`_build_initial_state`） →
        永続化（`_persist_new_run`） → 開幕画像。
        """
        request = CreateRunRequest(
            source_session_id=source_session_id,
            source_history_id=source_history_id,
            preset=preset,
            source_prompt_expander_entry_id=source_prompt_expander_entry_id,
            custom_setup=custom_setup,
            scenario_setting=scenario_setting,
            scenario_objective=scenario_objective,
            scenario_constraints=scenario_constraints,
            scenario_template_id=scenario_template_id,
            replay_run_id=replay_run_id,
            scenario_max_turns=scenario_max_turns,
            narration_voice=normalize_narration_voice(narration_voice),
            narration_pronoun=normalize_narration_pronoun(narration_pronoun),
            player_speech_style=normalize_speech_style(player_speech_style),
            player_speech_custom=normalize_speech_custom(player_speech_custom),
            use_precise_reference=use_precise_reference,
            enable_composite_scene=enable_composite_scene,
            respect_clothing_layers=respect_clothing_layers,
            romance_player_character_id=romance_player_character_id,
            romance_player_session_id=romance_player_session_id,
            romance_player_history_id=romance_player_history_id,
            romance_player_prompt_expander_entry_id=(
                romance_player_prompt_expander_entry_id
            ),
            romance_player_name=romance_player_name,
            romance_partner_speech_style=normalize_partner_speech_style(
                romance_partner_speech_style
            ),
            image_model=image_model,
            companion_mode=companion_mode,
            companion_avatar_id=companion_avatar_id,
            inventory_enabled=inventory_enabled,
            reality_cost_enabled=reality_cost_enabled,
            source_character_preset_id=source_character_preset_id,
            romance_player_character_preset_id=romance_player_character_preset_id,
        )
        # Run作成全体(セットアップLLM・開幕画像)のAPI料金を集計して応答へ載せる
        tracker = begin_cost_tracking()
        # 対面会話モードの 3D アバター。LLM や画像生成に入る前に存在確認する
        companion_avatar = await _validate_companion_avatar(request.companion_avatar_id)
        # この run 専用の NovelAI 画像モデル上書き。未指定・未知名は
        # グローバル設定(nsfw_mode 別のユーザー設定)に従う
        image_model_override = (
            request.image_model if request.image_model in NOVELAI_IMAGE_MODELS else None
        )
        source = await self._resolve_scenario_source(request)

        (
            snapshot,
            source_image,
            appearance,
            session_nsfw_mode,
        ) = await self._build_snapshot(
            source.source_session_id,
            source.source_history_id,
            source_prompt_expander_entry_id=source.source_prompt_expander_entry_id,
            source_character_preset_id=source.source_character_preset_id,
        )
        user_settings = await session_store.get_user_settings()
        language = str(user_settings.get("language") or "ja")
        text_model = str(
            user_settings.get("novelai_text_model") or settings.novelai_text_model
        )
        # ユーザー設定の NSFW を優先し、未設定時のみセッション統計を使う
        if "nsfw_mode" in user_settings:
            nsfw_mode = bool(user_settings.get("nsfw_mode"))
        else:
            nsfw_mode = bool(session_nsfw_mode)
        # run 単位の上書きがあれば開幕画像から一貫してそのモデルを使う
        effective_image_model = image_model_override or resolve_user_image_model(
            user_settings, nsfw_mode
        )
        # キャラクターが開始素材なら、romance 以外では主人公がその人物本人になる
        snapshot_persona = snapshot.get("persona") or None
        definition = self._build_scenario_definition(
            source,
            request,
            language,
            player_persona=bool(snapshot_persona)
            and source.effective_preset != "romance",
        )

        # 恋愛シミュレーションの相手・バイト・カタログ・隠し好みはサーバ側で
        # 1回だけ生成する。/setup/generate のレスポンスには載せない
        romance: _RomanceSetup | None = None
        romance_partner_speech_style = request.romance_partner_speech_style
        if source.effective_preset == "romance":
            romance = await self._setup_romance(
                source,
                request,
                definition,
                snapshot=snapshot,
                partner_appearance=appearance,
                partner_image=source_image,
                text_model=text_model,
                language=language,
            )
            # 開始セッションの人物は攻略対象。主人公の開始画像と外見ロックは
            # 選択した主人公(テンプレキャラまたはセッション時点)へ差し替え、
            # 相手の元画像は立ち絵生成の参照用に控える
            appearance = romance.player_appearance
            source_image = romance.player_image
            romance_partner_speech_style = romance.partner_speech_style
        player_persona = (
            romance.player_persona if romance is not None else snapshot_persona
        )
        if player_persona:
            request = _with_persona_speech(request, player_persona)

        # 対面会話モードは romance 専用。開幕本文も台本形式で書かせる
        companion_mode_effective = bool(request.companion_mode) and romance is not None
        template = source.template
        start_state = template.get("start_state", {}) if template else {}
        visual_style = _template_visual_style(template)
        opening_request = self._opening_request(
            source,
            request,
            definition,
            romance=romance,
            snapshot=snapshot,
            appearance=appearance,
            language=language,
            text_model=text_model,
            companion_mode=companion_mode_effective,
            partner_speech_style=romance_partner_speech_style,
            start_state=start_state,
            visual_style=visual_style,
            player_persona=player_persona,
        )
        # 恋愛シミュレーションは攻略対象の設定と開幕で文章を 2 回作る。補助の生成も
        # NovelAI へ向かう構成では 1 回の操作で 1 回しか作れないので、ここでは設定だけを
        # 作り、開幕は「物語を始める」(start_opening)で作る
        opening_pending = romance is not None and novelai_aux_text_limited()
        opening = (
            None
            if opening_pending
            else await self._generate_opening_from_request(opening_request)
        )

        run_id = str(uuid.uuid4())
        initial_path, partner_reference_path = self._copy_opening_images(
            run_id,
            source_image,
            romance.partner_image if romance is not None else None,
        )
        state = self._build_initial_state(
            source,
            request,
            definition,
            opening,
            romance=romance,
            appearance=appearance,
            initial_path=initial_path,
            partner_reference_path=partner_reference_path,
            image_model_override=image_model_override,
            companion_mode=companion_mode_effective,
            companion_avatar=companion_avatar,
            partner_speech_style=romance_partner_speech_style,
            start_state=start_state,
            authored_scene_tags=_authored_scene_tags(template=template),
            language=language,
            player_persona=player_persona,
            pending_clothing=str(opening_request.get("clothing") or ""),
        )
        if opening_pending:
            state["opening_pending"] = opening_request
        await self._persist_new_run(
            run_id,
            source,
            definition,
            snapshot=snapshot,
            state=state,
            initial_path=initial_path,
            language=language,
            nsfw_mode=nsfw_mode,
            text_model=text_model,
            image_model=effective_image_model,
        )
        if not opening_pending:
            await self._prepare_opening_visuals(run_id)
        payload = await self.get_run(run_id)
        if tracker.total_usd > 0:
            payload["cost_usd"] = tracker.total_usd
        return payload

    async def _prepare_opening_visuals(self, run_id: str) -> None:
        """開幕の絵を描く。1 枚ずつ描く構成では描く段取りだけを残す。"""
        try:
            if drawing_needs_click():
                # NovelAI は生成ごとに人の操作が要るため、開幕の絵も「描く」で 1 枚ずつ。
                # 補助の生成も NovelAI へ向かう構成では、絵のためのタグづくりも
                # 最初の「描く」へ回す(開始の操作で文章を 2 回作らない)
                await self._plan_opening_visuals(
                    run_id, defer_prompt=novelai_aux_text_limited()
                )
            else:
                await self._generate_opening_visuals(run_id)
        except Exception:
            logger.exception(
                "Adventure opening visual generation failed: run_id=%s", run_id
            )

    async def start_opening(self, run_id: str) -> dict[str, Any]:
        """生成待ちの開幕を作って物語を始める(恋愛シミュレーションの 2 回目の操作)。

        create_run が保存した材料(opening_pending)で開幕を 1 回だけ生成する。
        失敗したときは材料を残し、押し直しでもう一度作る。
        """
        tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id)
            state = _json_load(run.state_json, {})
            opening_request = state.get("opening_pending")
            if not isinstance(opening_request, dict):
                raise AdventureError(
                    "opening_not_pending", "この物語はすでに始まっています"
                )
            opening = await self._generate_opening_from_request(opening_request)
            async with self._persist_locks[run_id], async_session_factory() as db:
                persisted_run = await db.get(AdventureRun, run_id)
                if persisted_run is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                persisted_state = _json_load(persisted_run.state_json, {})
                persisted_state.update(_opening_state_fields(opening))
                persisted_state.pop("opening_pending", None)
                persisted_run.state_json = json.dumps(
                    persisted_state, ensure_ascii=False
                )
                persisted_run.updated_at = datetime.now()
                await db.commit()
        await self._prepare_opening_visuals(run_id)
        payload = await self.get_run(run_id)
        if tracker.total_usd > 0:
            payload["cost_usd"] = tracker.total_usd
        return payload

    async def _resolve_scenario_source(
        self, request: CreateRunRequest
    ) -> _ScenarioSource:
        """作品テンプレート / リプレイ元 / 新規のどれかを解決し、素材の出どころを決める。"""
        scenario_template_id = request.scenario_template_id
        preset = request.preset
        source_session_id = request.source_session_id
        source_history_id = request.source_history_id
        source_prompt_expander_entry_id = request.source_prompt_expander_entry_id
        source_character_preset_id = request.source_character_preset_id
        romance_player_character_id = request.romance_player_character_id
        romance_player_session_id = request.romance_player_session_id
        romance_player_history_id = request.romance_player_history_id
        romance_player_pe_entry_id = request.romance_player_prompt_expander_entry_id
        romance_player_preset_id = request.romance_player_character_preset_id
        # 主人公の呼び名の上書き。空ならテンプレート名・セッション名へ倒す
        player_name_override = normalize_player_name(request.romance_player_name)
        replay_run = None
        replay_state: dict[str, Any] = {}
        if request.replay_run_id:
            replay_run = await self.get_run_orm(request.replay_run_id)
            replay_state = _json_load(replay_run.state_json, {})
            replay_template_id = replay_state.get("scenario_template_id")
            scenario_template_id = (
                str(replay_template_id) if replay_template_id else None
            )
            preset = replay_run.preset
            if preset == "romance":
                # 同一シナリオ・新規simのリプレイ。攻略対象の素材と主人公の選択は
                # 元runから引き継ぎ、相手プロフィール・ギフトカタログ・隠し好みは
                # 後段の共通処理で毎回再生成される(意図した仕様)
                replay_pe_entry_id = getattr(
                    replay_run, "source_prompt_expander_entry_id", None
                )
                # キャラクターは run の列を持たず、スナップショットに ID が残る
                replay_preset_id = _json_load(replay_run.snapshot_json, {}).get(
                    "source_character_preset_id"
                )
                if replay_preset_id:
                    source_character_preset_id = str(replay_preset_id)
                    source_prompt_expander_entry_id = None
                    source_session_id = None
                    source_history_id = None
                elif replay_pe_entry_id:
                    source_prompt_expander_entry_id = replay_pe_entry_id
                    source_character_preset_id = None
                    source_session_id = None
                    source_history_id = None
                else:
                    source_session_id = (
                        replay_run.source_session_id or source_session_id
                    )
                    source_history_id = replay_run.source_history_id
                    source_prompt_expander_entry_id = None
                    source_character_preset_id = None
                if not (
                    romance_player_character_id
                    or romance_player_session_id
                    or romance_player_pe_entry_id
                    or romance_player_preset_id
                ):
                    (
                        romance_player_character_id,
                        romance_player_session_id,
                        romance_player_history_id,
                        romance_player_pe_entry_id,
                        romance_player_preset_id,
                    ) = _romance_replay_player_selection(replay_state)
                    # 主人公の選択ごと引き継ぐときは呼び名も元 run に揃える
                    if not player_name_override:
                        player_name_override = _romance_replay_player_name(replay_state)
        template = (
            SCENARIO_TEMPLATES.get(scenario_template_id)
            if scenario_template_id
            else None
        )
        if scenario_template_id and template is None:
            raise AdventureError(
                "invalid_scenario_template", "作品シナリオが見つかりません"
            )
        effective_preset = str(template["preset"]) if template else preset
        preset_config = PRESETS.get(effective_preset)
        if preset_config is None:
            raise AdventureError("invalid_preset", "シナリオ種別が不正です")
        return _ScenarioSource(
            template=template,
            scenario_template_id=scenario_template_id,
            effective_preset=effective_preset,
            preset_config=preset_config,
            replay_run=replay_run,
            replay_state=replay_state,
            source_session_id=source_session_id,
            source_history_id=source_history_id,
            source_prompt_expander_entry_id=source_prompt_expander_entry_id,
            romance_player_character_id=romance_player_character_id,
            romance_player_session_id=romance_player_session_id,
            romance_player_history_id=romance_player_history_id,
            romance_player_prompt_expander_entry_id=romance_player_pe_entry_id,
            player_name_override=player_name_override,
            source_character_preset_id=source_character_preset_id,
            romance_player_character_preset_id=romance_player_preset_id,
        )

    @staticmethod
    def _build_scenario_definition(
        source: _ScenarioSource,
        request: CreateRunRequest,
        language: str,
        *,
        player_persona: bool = False,
    ) -> _ScenarioDefinition:
        """テンプレート / リプレイ / 新規入力から、舞台・目的・制約・手数を決める。

        player_persona は主人公がキャラクター本人の run(プリセットの指針を切り替える)。
        """
        template = source.template
        preset_config = source.preset_config
        replay_run = source.replay_run
        guidance = _preset_guidance(
            source.effective_preset, player_persona=player_persona
        )
        if template:
            return _ScenarioDefinition(
                setting=str(template_localized(template, "setting", language)),
                objective=str(template_localized(template, "objective", language)),
                constraints=list(template_localized(template, "constraints", language)),
                milestones=list(template_localized(template, "milestones", language)),
                title=str(template_localized(template, "title", language)),
                max_turns=int(template["max_turns"]),
                scenario_guidance=guidance + " " + str(template["guidance"]),
                opening_premise=str(
                    template_localized(template, "opening_premise", language)
                ),
            )
        if replay_run:
            max_turns = replay_run.max_turns
            if source.effective_preset == "romance":
                # 日数導出(max_turns//2)が旧runの異常値で壊れないよう境界へ丸める
                max_turns = clamp_romance_max_turns(max_turns)
            return _ScenarioDefinition(
                setting=str(source.replay_state.get("setting") or ""),
                objective=replay_run.objective,
                constraints=list(_json_load(replay_run.constraints_json, [])),
                milestones=list(
                    source.replay_state.get("milestones") or preset_config["milestones"]
                ),
                title=replay_run.title,
                max_turns=max_turns,
                scenario_guidance=guidance,
                opening_premise="",
            )
        return _ScenarioDefinition(
            setting=request.scenario_setting.strip(),
            objective=(
                request.scenario_objective.strip()
                or request.custom_setup.strip()
                or _preset_objective(
                    source.effective_preset, player_persona=player_persona
                )
            ),
            constraints=[
                item.strip()
                for item in (request.scenario_constraints or [])
                if item.strip()
            ],
            milestones=list(preset_config["milestones"]),
            title=str(preset_config["title"]),
            max_turns=(
                clamp_romance_max_turns(request.scenario_max_turns)
                if source.effective_preset == "romance"
                else clamp_generated_max_turns(request.scenario_max_turns)
            ),
            scenario_guidance=guidance,
            opening_premise="",
        )

    async def _setup_romance(
        self,
        source: _ScenarioSource,
        request: CreateRunRequest,
        definition: _ScenarioDefinition,
        *,
        snapshot: dict[str, Any],
        partner_appearance: str,
        partner_image: Path,
        text_model: str,
        language: str,
    ) -> _RomanceSetup:
        """主人公(自分)を解決し、相手・バイト・ギフトカタログを LLM で 1 回だけ設計する。"""
        # 主人公(自分)を解決する。キャラクター指定があればその人物本人、
        # Prompt Expander エントリ指定があればその姿、セッション指定があれば
        # その時点の変身状態、なければテンプレートキャラクター(既定 char1)を使う
        player_pe_entry_id = source.romance_player_prompt_expander_entry_id
        player_preset_id = source.romance_player_character_preset_id
        player_persona: dict[str, Any] | None = None
        if player_preset_id:
            (
                player_snapshot,
                player_image,
                player_appearance,
                _,
            ) = await self._build_snapshot(
                None, None, source_character_preset_id=player_preset_id
            )
            player_name = str(player_snapshot.get("character_name") or "")
            player_clothing = str(player_snapshot.get("clothing") or "")
            player_ref = f"character:{player_preset_id}"
            player_persona = player_snapshot.get("persona") or None
        elif player_pe_entry_id or source.romance_player_session_id:
            (
                player_snapshot,
                player_image,
                player_appearance,
                _,
            ) = await self._build_snapshot(
                source.romance_player_session_id,
                source.romance_player_history_id,
                source_prompt_expander_entry_id=player_pe_entry_id,
            )
            # Prompt Expander エントリは名前を持たないため、呼び名はセットアップでの指定に従う
            player_name = str(player_snapshot.get("character_name") or "")
            player_clothing = str(player_snapshot.get("clothing") or "")
            player_ref = (
                f"prompt_expander:{player_pe_entry_id}"
                if player_pe_entry_id
                else f"session:{source.romance_player_session_id}"
            )
        else:
            player_id = (
                str(source.romance_player_character_id or "").strip()
                or ROMANCE_PLAYER_DEFAULT_CHARACTER_ID
            )
            template_player = character_manager.get_by_id(player_id)
            if template_player is None:
                raise AdventureError(
                    "invalid_player_character",
                    "主人公キャラクターが見つかりません",
                )
            player_image = BASE_DIR / template_player.image_path
            player_appearance = _romance_template_player_appearance(template_player)
            player_clothing = ""
            player_name = template_player.name
            player_ref = template_player.id
        # セットアップで呼び名が指定されていればそちらを優先する
        if source.player_name_override:
            player_name = source.player_name_override
        # 攻略対象がキャラクターなら、名前と人物設定はキャラクターのものに固定する
        partner_persona = snapshot.get("persona") or None
        user_payload: dict[str, Any] = {
            "task": "Design the romance simulation setup.",
            "days": definition.max_turns // ROMANCE_SLOTS_PER_DAY,
            "turns": definition.max_turns,
            "companion_mode": bool(request.companion_mode),
            "setting": definition.setting,
            "objective": definition.objective,
            "constraints": definition.constraints,
            "source_snapshot": _prompt_snapshot(snapshot, romance=True),
            "player_name": player_name,
        }
        if partner_persona:
            user_payload["partner_character"] = _partner_character_payload(snapshot)
        if player_persona:
            user_payload["player_persona"] = player_persona
        romance_days = definition.max_turns // ROMANCE_SLOTS_PER_DAY
        setup = await self._generate_structured_output(
            RomanceSetupOutput,
            system_prompt=romance_setup_system_prompt(
                language,
                romance_days,
                companion=bool(request.companion_mode),
                turns=definition.max_turns,
                partner_character=bool(partner_persona),
                player_persona=bool(player_persona),
            ),
            user_prompt=json.dumps(user_payload, ensure_ascii=False),
            text_model=text_model,
            error_code="invalid_model_output",
            error_message=(
                "恋愛シナリオの生成結果を解析できませんでした。もう一度お試しください"
            ),
        )
        partner_sample_lines = ""
        if partner_persona:
            # LLM の出力に任せず、名前とプロフィール先頭の人物設定をコードで固定する
            setup = setup.model_copy(
                update={
                    "partner_name": str(snapshot.get("character_name") or "")[:80]
                    or setup.partner_name,
                    "partner_profile": partner_profile_from_persona(
                        partner_persona, setup.partner_profile, language
                    ),
                }
            )
            partner_sample_lines = str(partner_persona.get("sample_lines") or "")
        # 口調はユーザーがセットアップで書いたもの > キャラクターの口調 > LLM 生成値
        partner_speech_style = (
            request.romance_partner_speech_style
            or (
                partner_speech_from_persona(partner_persona, language)
                if partner_persona
                else ""
            )
            or normalize_partner_speech_style(setup.partner_speech_style)
        )
        return _RomanceSetup(
            setup=setup,
            partner_appearance=partner_appearance,
            partner_image=partner_image,
            partner_speech_style=partner_speech_style,
            player_name=player_name,
            player_ref=player_ref,
            player_appearance=player_appearance,
            player_image=player_image,
            player_clothing=player_clothing,
            player_persona=player_persona,
            partner_sample_lines=partner_sample_lines,
        )

    def _opening_request(
        self,
        source: _ScenarioSource,
        request: CreateRunRequest,
        definition: _ScenarioDefinition,
        *,
        romance: _RomanceSetup | None,
        snapshot: dict[str, Any],
        appearance: str,
        language: str,
        text_model: str,
        companion_mode: bool,
        partner_speech_style: str,
        start_state: dict[str, Any],
        visual_style: dict[str, Any] | None,
        player_persona: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """開幕シーンの生成に使う材料(プロンプトと、生成後に反映する方針)を組み立てる。

        JSON にできる値だけを入れる。恋愛シミュレーションを 2 回の操作で始めるとき、
        run の state(opening_pending)へ保存して、あとから同じ材料で生成するため。
        player_persona は主人公がキャラクター本人のときの人物設定。
        """
        template = source.template
        romance_setup = romance.setup if romance is not None else None
        romance_player_name = romance.player_name if romance is not None else ""
        speech_rule = _speech_style_instruction(
            request.player_speech_style,
            request.player_speech_custom,
            partner_style=partner_speech_style,
            partner_name=romance_setup.partner_name if romance_setup else "",
            player_name=romance_player_name,
        )
        if player_persona:
            speech_rule = f"{speech_rule}\n{_PLAYER_PERSONA_INSTRUCTION}"
        prompt = json.dumps(
            {
                "task": "Create the opening scene for this adventure.",
                "preset": source.effective_preset,
                "setting": definition.setting,
                "objective": definition.objective,
                # 導入部の尺をターン予算に合わせるため、開始時点でも予算を渡す
                "max_turns": definition.max_turns,
                "constraints": definition.constraints,
                "milestones": definition.milestones,
                "scenario_guidance": definition.scenario_guidance,
                "authored_opening_premise": definition.opening_premise,
                "authored_visual_style": visual_style,
                "scenario_capabilities": start_state,
                "source_snapshot": _prompt_snapshot(
                    snapshot, romance=romance_setup is not None
                ),
                "required_visual_appearance": appearance
                or "Preserve the source image appearance",
                **({"player_persona": player_persona} if player_persona else {}),
                # 開幕描写に相手と関係性を織り込む(隠し好みは渡さない)
                "romance_setup": {
                    "partner_name": romance_setup.partner_name,
                    "partner_profile": romance_setup.partner_profile,
                    "partner_speech_style": partner_speech_style,
                    **(
                        {"partner_sample_lines": romance.partner_sample_lines}
                        if romance.partner_sample_lines
                        else {}
                    ),
                    "partner_appearance": romance.partner_appearance,
                    "relationship_origin": romance_setup.relationship_origin,
                    "job_name": romance_setup.job_name,
                    "player_name": romance_player_name,
                    # 開幕で上書きする主人公の服装。本文の描写を揃えるために渡す
                    "player_clothing": romance.player_clothing,
                    # 対面会話モードには昼夜の枠が無く、尺はターン数で示す
                    **(
                        {"total_turns": definition.max_turns, "companion_mode": True}
                        if companion_mode
                        else {
                            "total_days": definition.max_turns // ROMANCE_SLOTS_PER_DAY,
                            "opening_slot": {"day": 1, "slot": "day"},
                        }
                    ),
                }
                if romance_setup is not None and romance is not None
                else None,
            },
            ensure_ascii=False,
        )
        script_names = (
            romance_script_names(
                {
                    "partner_name": romance_setup.partner_name,
                    "player_name": romance_player_name,
                },
                language,
            )
            if companion_mode and romance_setup is not None
            else None
        )
        # 開幕の服装。None は生成結果のまま、文字列はその値で上書きする
        clothing: str | None = None
        clothing_policy = start_state.get("clothing", "source")
        if clothing_policy == "none":
            empty_clothing = (template or {}).get("rule", {}).get("empty_clothing", {})
            clothing = str(
                empty_clothing.get(language)
                or empty_clothing.get("en")
                or "not wearing any clothing"
            )
        elif clothing_policy == "fixed":
            fixed_clothing = start_state.get("fixed_clothing", {})
            clothing = str(
                fixed_clothing.get(language) or fixed_clothing.get("en") or ""
            )
        else:
            # romance のスナップショット服装は攻略対象のものなので、主人公には
            # 主人公側の素材(セッション時点 / Prompt Expander エントリ)の服装を使う
            clothing = (
                romance.player_clothing
                if romance is not None
                else str(snapshot.get("clothing") or "")
            ) or None
        return {
            "prompt": prompt,
            "language": language,
            "text_model": text_model,
            "narration_voice": request.narration_voice,
            "narration_pronoun": request.narration_pronoun,
            "speech_rule": speech_rule,
            "romance": romance_setup is not None,
            "script_names": list(script_names) if script_names else None,
            "fallback_appearance": appearance
            or str(snapshot.get("appearance") or "")
            or "Preserve the source image appearance",
            "appearance": appearance,
            "clothing": clothing,
            "visual_style": visual_style,
        }

    async def _generate_opening_from_request(
        self, opening_request: dict[str, Any]
    ) -> AdventureDirectorOutput:
        """_opening_request の材料で開幕シーンを生成し、外見・服装・画風の方針を反映する。"""
        language = str(opening_request.get("language") or "ja")
        script_names = opening_request.get("script_names")
        opening = await self._generate_director_output(
            prompt=str(opening_request.get("prompt") or ""),
            language=language,
            text_model=str(opening_request.get("text_model") or ""),
            narration_voice=str(
                opening_request.get("narration_voice") or NARRATION_VOICE_DEFAULT
            ),
            narration_pronoun=str(
                opening_request.get("narration_pronoun") or NARRATION_PRONOUN_DEFAULT
            ),
            speech_rule=str(opening_request.get("speech_rule") or ""),
            romance=bool(opening_request.get("romance")),
            script_names=(str(script_names[0]), str(script_names[1]))
            if isinstance(script_names, list) and len(script_names) == 2
            else None,
            fallback_appearance=str(opening_request.get("fallback_appearance") or ""),
        )
        appearance = str(opening_request.get("appearance") or "")
        if appearance:
            opening.visual_state.appearance = appearance
        clothing = opening_request.get("clothing")
        if isinstance(clothing, str):
            opening.visual_state.clothing = clothing
        visual_style = opening_request.get("visual_style")
        if visual_style:
            _apply_visual_style_to_state(opening.visual_state, visual_style, language)
        return opening

    def _copy_opening_images(
        self, run_id: str, source_image: Path, partner_image: Path | None
    ) -> tuple[Path, Path | None]:
        """開始素材（と romance の攻略対象の元画像）を run ディレクトリへ複製する。"""
        run_dir = self._images_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        source_suffix = source_image.suffix.lower()
        if source_suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
            source_suffix = ".png"
        initial_path = run_dir / f"initial{source_suffix}"
        shutil.copyfile(source_image, initial_path)
        # romance では攻略対象の元画像も保存し、相手立ち絵の精密参照に使う
        partner_reference_path: Path | None = None
        if partner_image is not None and partner_image.is_file():
            partner_suffix = partner_image.suffix.lower()
            if partner_suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
                partner_suffix = ".png"
            partner_reference_path = run_dir / f"partner_initial{partner_suffix}"
            shutil.copyfile(partner_image, partner_reference_path)
        return initial_path, partner_reference_path

    def _build_initial_state(
        self,
        source: _ScenarioSource,
        request: CreateRunRequest,
        definition: _ScenarioDefinition,
        opening: AdventureDirectorOutput | None,
        *,
        romance: _RomanceSetup | None,
        appearance: str,
        initial_path: Path,
        partner_reference_path: Path | None,
        image_model_override: str | None,
        companion_mode: bool,
        companion_avatar: str | None,
        partner_speech_style: str,
        start_state: dict[str, Any],
        authored_scene_tags: str,
        language: str,
        player_persona: dict[str, Any] | None = None,
        pending_clothing: str = "",
    ) -> dict[str, Any]:
        """run の初期 state を組み立てる（作品シナリオの装備選択肢は opening にも反映）。

        player_persona は主人公がキャラクター本人のときの人物設定で、毎ターン LLM へ渡す。
        opening が None のときは開幕が生成待ち(start_opening で作る)。開幕から決まる
        項目は空で入れ、主人公の見た目だけ pending_clothing で先に入れる。
        """
        template = source.template
        opening_fields = (
            _opening_state_fields(opening)
            if opening is not None
            else _pending_opening_state_fields(appearance, pending_clothing)
        )
        state: dict[str, Any] = {
            "milestones": definition.milestones,
            "completed_milestones": [],
            "clues": [],
            "setting": definition.setting,
            "constraints": definition.constraints,
            # プレイ中に「現実改変：〜」で宣言された世界ルール
            "reality_rules": [],
            "appearance_lock": appearance,
            # 開始時の外見。現実改変で appearance_lock が動いたかの判定に使い、
            # 乖離後は元画像を参照に使わない(_appearance_diverged)
            "initial_appearance_lock": appearance,
            # 同一性タグ署名(identity_signature.py)。開幕コンバータの出力で確定し、
            # 以後は外見が変わり得る手番だけ作り直す。画像用の内部値で、LLM へは
            # required_identity_tags として別途渡す
            "identity_tags": signature_from_tags(appearance),
            # run 単位で固定する画像シード。立ち絵・攻略対象立ち絵・合成シーンで
            # 共有し、手番をまたいでも同じ値を使う(↻ の手動描き直しだけ乱数)
            "image_seed": random.randint(0, _IMAGE_SEED_MAX),
            "scenario_template_id": source.scenario_template_id,
            "replayed_from_run_id": request.replay_run_id,
            "scenario_capabilities": start_state,
            "opening_image_path": stored_image_path(initial_path),
            # 開幕の生成結果から決まる項目(見た目・本文・選択肢・BGM)
            **opening_fields,
            # 精密参照はユーザー明示ONのみ。未設定・旧runはOFF扱い。
            "use_precise_reference": bool(request.use_precise_reference),
            # 合成シーン生成はユーザー明示ONのみ。OFF時は中央の立ち絵のみ更新
            "enable_composite_scene": bool(request.enable_composite_scene),
            # 衣装レイヤー考慮。ONなら外衣に覆われた下着を画像タグから外す
            "respect_clothing_layers": bool(request.respect_clothing_layers),
            # NovelAI 画像モデルの run 単位上書き。空ならグローバル設定に従う
            "image_model_override": image_model_override,
            # 語りの人称。旧runは既定の二人称として扱う
            "narration_voice": request.narration_voice,
            "narration_pronoun": request.narration_pronoun,
            # 主人公のセリフの口調。旧runは既定の丁寧語として扱う
            "player_speech_style": request.player_speech_style,
            "player_speech_custom": request.player_speech_custom,
            # 対面会話モード(romance 専用)。ONなら手番の画像は背景+攻略対象だけ
            "companion_mode": companion_mode,
            # 対面会話モードで攻略対象の立ち絵の代わりに描く VRM の登録 ID
            "companion_avatar_id": companion_avatar,
        }
        if player_persona:
            # 主人公がキャラクター本人。性格・口調・知識を毎ターンの state で渡す
            state["player_persona"] = player_persona
        # 持ち物システム(既定 OFF)。作品シナリオは独自の装備判定を持つため強制 OFF
        state["inventory_enabled"] = bool(request.inventory_enabled) and not template
        if state["inventory_enabled"]:
            state["inventory"] = init_inventory_state()
            state["npc_states"] = {}
        # 改変の代償(既定 OFF)。作品シナリオは作者の判定と衝突するため強制 OFF
        state["reality_cost_enabled"] = (
            bool(request.reality_cost_enabled) and not template
        )
        if romance is not None:
            state["sim"] = init_romance_state(
                romance.setup,
                definition.max_turns,
                partner_appearance=romance.partner_appearance,
                player_name=romance.player_name,
                player_character_id=romance.player_ref,
                player_history_id=str(source.romance_player_history_id or "")
                if source.romance_player_session_id
                and not source.romance_player_prompt_expander_entry_id
                else "",
                partner_speech_style=partner_speech_style,
                partner_sample_lines=romance.partner_sample_lines,
            )
            # 攻略対象の開始時の外見。主人公側と同じく乖離判定にだけ使う
            state["initial_partner_appearance"] = romance.partner_appearance
            # 攻略対象の同一性タグ署名。開幕コンバータの npc_tags で上書きされる
            state["partner_identity_tags"] = signature_from_tags(
                identity_tags_only(romance.partner_appearance)
            )
            if partner_reference_path is not None:
                state["partner_image_path"] = stored_image_path(partner_reference_path)
        if authored_scene_tags:
            state["authored_scene_tags"] = authored_scene_tags
        if template:
            state["template_state"] = {
                "worn_items": [],
                "flags": {},
                "score": 0,
                "transformed": False,
            }
            equipment_choices = self._apply_equipment_score_choices(
                template, state, language, prefer_authored=False
            )
            if equipment_choices:
                state["choices"] = equipment_choices
                if opening is not None:
                    opening.choices = [
                        AdventureChoice.model_validate(item)
                        for item in equipment_choices
                    ]
        return state

    async def _persist_new_run(
        self,
        run_id: str,
        source: _ScenarioSource,
        definition: _ScenarioDefinition,
        *,
        snapshot: dict[str, Any],
        state: dict[str, Any],
        initial_path: Path,
        language: str,
        nsfw_mode: bool,
        text_model: str,
        image_model: str,
    ) -> AdventureRun:
        run = AdventureRun(
            id=run_id,
            user_id=DEFAULT_USER_ID,
            source_session_id=source.source_session_id,
            source_history_id=source.source_history_id,
            source_prompt_expander_entry_id=source.source_prompt_expander_entry_id,
            preset=source.effective_preset,
            title=definition.title,
            objective=definition.objective,
            constraints_json=json.dumps(definition.constraints, ensure_ascii=False),
            snapshot_json=json.dumps(snapshot, ensure_ascii=False),
            state_json=json.dumps(state, ensure_ascii=False),
            current_image_path=stored_image_path(initial_path),
            initial_image_path=stored_image_path(initial_path),
            status="active",
            max_turns=definition.max_turns,
            language=language,
            nsfw_mode=nsfw_mode,
            text_model=text_model,
            image_provider=resolve_image_provider(),
            image_model=image_model,
        )
        async with async_session_factory() as db:
            db.add(run)
            await db.commit()
            await db.refresh(run)
        return run

    async def list_runs(self) -> list[dict[str, Any]]:
        async with async_session_factory() as db:
            rows = (
                (
                    await db.execute(
                        select(AdventureRun)
                        .where(AdventureRun.user_id == DEFAULT_USER_ID)
                        .order_by(AdventureRun.updated_at.desc())
                    )
                )
                .scalars()
                .all()
            )
        return [self._serialize_run(row, [], include_snapshot=False) for row in rows]

    async def get_run_orm(
        self, run_id: str, *, with_turns: bool = False
    ) -> AdventureRun:
        async with async_session_factory() as db:
            stmt = select(AdventureRun).where(
                AdventureRun.id == run_id, AdventureRun.user_id == DEFAULT_USER_ID
            )
            if with_turns:
                stmt = stmt.options(selectinload(AdventureRun.turns))
            run = (await db.execute(stmt)).scalar_one_or_none()
        if run is None:
            raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
        return run

    async def get_run(self, run_id: str) -> dict[str, Any]:
        run = await self.get_run_orm(run_id, with_turns=True)
        await self._drop_missing_companion_avatar(run)
        turns = sorted(run.turns, key=lambda item: item.turn_number)
        return self._serialize_run(run, turns)

    async def get_run_setup(self, run_id: str) -> dict[str, Any]:
        """run の作成時の設定を返す(遊んだシナリオの設定を作成フォームへ写す用)。"""
        run = await self.get_run_orm(run_id)
        state = _json_load(run.state_json, {})
        snapshot = _json_load(run.snapshot_json, {})
        opening = _json_load(getattr(run, "opening_state_json", None), {})
        opening_state = (
            opening.get("state")
            if isinstance(opening, dict) and isinstance(opening.get("state"), dict)
            else None
        )
        return _run_setup_inputs(
            run,
            state if isinstance(state, dict) else {},
            snapshot if isinstance(snapshot, dict) else {},
            opening_state,
        )

    async def _drop_missing_companion_avatar(self, run: AdventureRun) -> None:
        """登録が消えた 3D アバターの割り当てを run から外す(自己修復)。

        アバター削除時は detach_companion_avatar で外すが、それ以前に削除された
        run や手番中に削除された run には残り得る。残すと run を開くたびに
        ファイル配信が 404 になり 3D 表示が失敗するため、開く時点で存在を
        確かめて外す。
        """
        state = _json_load(run.state_json, {})
        avatar_id = _companion_avatar_id(run, state)
        if not avatar_id:
            return
        async with async_session_factory() as db:
            if await avatar_exists(db, avatar_id):
                return
        logger.warning(
            "Companion avatar %s assigned to run %s no longer exists; detaching",
            avatar_id,
            run.id,
        )
        state.pop("companion_avatar_id", None)
        run.state_json = json.dumps(state, ensure_ascii=False)
        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted = await db.get(AdventureRun, run.id)
            if persisted is None:
                return
            persisted_state = _json_load(persisted.state_json, {})
            if str(persisted_state.get("companion_avatar_id") or "") != avatar_id:
                return
            persisted_state.pop("companion_avatar_id", None)
            persisted.state_json = json.dumps(persisted_state, ensure_ascii=False)
            persisted.updated_at = datetime.now()
            await db.commit()

    async def _companion_outfit_options(
        self, run: AdventureRun, state: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """表示中の 3D モデルと同じキャラクターとして登録された衣装差分。

        対面会話モードでモデルを表示中、かつ差分が 2 件以上あるときだけ返す。
        LLM には手番ごとに組み直す短いキー("1","2",…)で選ばせ、ID は見せない。
        取得に失敗しても手番は止めない(その手番は着替えが起きないだけ)。
        """
        if run.preset != "romance" or not state.get("companion_mode"):
            return []
        avatar_id = _companion_avatar_id(run, state)
        if not avatar_id:
            return []
        try:
            async with async_session_factory() as db:
                variants = await list_avatar_variants(db, avatar_id)
        except Exception as error:  # noqa: BLE001
            logger.warning(
                "Failed to load outfit variants for avatar %s: %s", avatar_id, error
            )
            return []
        if len(variants) < 2:
            return []
        return [
            {
                "key": str(index),
                "id": model.id,
                "label": avatar_variant_label(model),
                "current": model.id == avatar_id,
            }
            for index, model in enumerate(variants, start=1)
        ]

    async def detach_companion_avatar(self, avatar_id: str) -> int:
        """削除したアバターの割り当てを全 run の state から外し、件数を返す。

        残したままだと run を開くたびに削除済み ID のファイル配信が 404 になる。
        state_json に ID を含む run だけを候補にし、手番中の書き込みと競合
        しないよう run ごとの persist ロック下で最新 state を読み直して書き戻す。
        """
        value = str(avatar_id or "").strip()
        if not value:
            return 0
        async with async_session_factory() as db:
            run_ids = list(
                (
                    await db.execute(
                        select(AdventureRun.id).where(
                            AdventureRun.state_json.contains(value)
                        )
                    )
                )
                .scalars()
                .all()
            )
        detached = 0
        for run_id in run_ids:
            async with self._persist_locks[run_id], async_session_factory() as db:
                persisted = await db.get(AdventureRun, run_id)
                if persisted is None:
                    continue
                state = _json_load(persisted.state_json, {})
                if str(state.get("companion_avatar_id") or "").strip() != value:
                    continue
                state.pop("companion_avatar_id", None)
                persisted.state_json = json.dumps(state, ensure_ascii=False)
                persisted.updated_at = datetime.now()
                await db.commit()
                detached += 1
        if detached:
            logger.info(
                "Detached deleted avatar %s from %d adventure run(s)", value, detached
            )
        return detached

    async def regenerate_choices(self, run_id: str) -> dict[str, Any]:
        """現在場面の選択肢だけを再生成する。手番・物語・手掛かりは変更しない。"""
        tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            state = _json_load(run.state_json, {})
            if run.status != "active" and not state.get("epilogue"):
                raise AdventureError("run_completed", "このシナリオは終了しています")

            narration_voice, narration_pronoun = _narration_from_state(state)
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            latest_turn = turns[-1] if turns else None
            narrative = (
                latest_turn.narrative
                if latest_turn is not None
                else str(state.get("opening_narrative") or "")
            ).strip()
            if not narrative:
                raise AdventureError(
                    "invalid_model_output",
                    "選択肢を再生成する物語がありません",
                )

            template = SCENARIO_TEMPLATES.get(str(state.get("scenario_template_id")))
            last_input = latest_turn.user_input if latest_turn is not None else ""
            # 装備状態を二重適用しないよう解決用に state のコピーを使う
            resolve_state = json.loads(json.dumps(state, ensure_ascii=False))
            template_resolution = self._resolve_template_action(
                template, resolve_state, last_input
            )
            equipment_choices = self._apply_equipment_score_choices(
                template,
                state,
                run.language,
                resolution=template_resolution,
                prefer_authored=True,
            )
            if equipment_choices:
                choices = equipment_choices
            else:
                scenario_guidance = _preset_guidance(
                    run.preset, player_persona=bool(state.get("player_persona"))
                )
                if template:
                    scenario_guidance = f"{scenario_guidance} {template['guidance']}"
                previous_turns = [
                    {"user_input": item.user_input, "narrative": item.narrative}
                    for item in turns
                ]
                appearance_lock = str(
                    state.get("appearance_lock")
                    or state.get("visual_state", {}).get("appearance")
                    or "Preserve the source image appearance"
                )
                # 現在の選択肢を state ごと渡すと LLM が書き写して
                # 「再生成しても変わらない」ため、避けるべき既出案として渡す
                previous_choice_labels = _previous_choice_labels(state)
                previous_choice_key = _choice_label_key(state.get("choices"))
                # romance ではターン処理と同じ sim を渡し、専用ボタン相当の
                # 選択肢(告白・プレゼント・バイト・属性付与)を除去する
                romance_sim = (
                    state.get("sim")
                    if run.preset == "romance" and isinstance(state.get("sim"), dict)
                    else None
                )
                turn_context = {
                    "task": "Regenerate next player choices only.",
                    "preset": run.preset,
                    "scenario_guidance": scenario_guidance,
                    "authored_template_resolution": template_resolution,
                    "objective": run.objective,
                    "max_turns": run.max_turns,
                    "next_turn": run.turn_count + 1,
                    "state": _lean_state_for_llm(state),
                    "recent_turns": previous_turns[-7:],
                    "player_input": last_input,
                    "previous_choices": previous_choice_labels,
                    "required_visual_appearance": appearance_lock,
                    "reality_rules": list(state.get("reality_rules", [])),
                }
                if inventory_enabled(state):
                    # 選択肢が所持品に触れられるよう持ち物だけ渡す(イベントは適用しない)
                    turn_context["inventory"] = lean_inventory_for_llm(state)
                companion = romance_sim is not None and bool(
                    state.get("companion_mode")
                )
                if romance_sim is not None and not companion:
                    # 再生成される選択肢は「これから行動する枠」(turn_count+1)向け。
                    # 対面会話モードには昼夜の枠が無い
                    next_day, next_slot = romance_day_slot(run.turn_count + 1)
                    turn_context["romance_next_slot"] = {
                        "day": next_day,
                        "slot": next_slot,
                    }
                if companion:
                    turn_context["companion_mode"] = True
                try:
                    choices = await self._generate_fresh_choices(
                        narrative=narrative,
                        turn_context=turn_context,
                        run=run,
                        narration_voice=narration_voice,
                        narration_pronoun=narration_pronoun,
                        previous_choice_key=previous_choice_key,
                        romance_sim=romance_sim,
                        companion=companion,
                    )
                except Exception as error:
                    logger.warning(
                        "Adventure choice regeneration failed: run_id=%s error=%s "
                        "fallback=default_director_choices",
                        run_id,
                        error,
                    )
                    choices = _default_director_choices(run.language)

            state["choices"] = choices
            async with async_session_factory() as db:
                persisted = await db.get(AdventureRun, run.id)
                if persisted is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                persisted.state_json = json.dumps(state, ensure_ascii=False)
                persisted.updated_at = datetime.now()
                if latest_turn is not None:
                    persisted_turn = await db.get(AdventureTurn, latest_turn.id)
                    if persisted_turn is not None:
                        persisted_turn.choices_json = json.dumps(
                            choices, ensure_ascii=False
                        )
                await db.commit()

            payload: dict[str, Any] = {"choices": choices}
            if tracker.total_usd > 0:
                payload["cost_usd"] = tracker.total_usd
            return payload

    async def _recent_chat_for_run(self, run: AdventureRun) -> list[dict[str, Any]]:
        """キャラチャット(adventure 種)で前の手番以降に交わした発言。romance 以外は空。

        character_chat_service は adventure_service を遅延 import するため、こちらも
        遅延 import で循環を避ける。取得失敗は手番を止めず空にする。
        """
        if run.preset != "romance":
            return []
        from .character_chat_service import character_chat_service

        try:
            return await character_chat_service.recent_adventure_messages(
                run.id, after_turn=run.turn_count
            )
        except Exception as exc:
            logger.warning(
                "recent character chat lookup failed: run_id=%s %s: %s",
                run.id,
                type(exc).__name__,
                exc,
            )
            return []

    async def consume_talk_log(self, run_id: str) -> list[dict[str, Any]]:
        """旧トークモードのログ(state_json["talk_log"])を取り出して state から消す。

        キャラチャット(adventure 種)を初めて開いたときの取り込みに使う。以後は
        キャラチャットのメッセージが唯一の会話記録になる。
        """
        async with self._persist_locks[run_id], async_session_factory() as db:
            run = await db.get(AdventureRun, run_id)
            if run is None:
                return []
            state = _json_load(run.state_json, {})
            log = state.pop("talk_log", None)
            if log is None:
                return []
            run.state_json = json.dumps(state, ensure_ascii=False)
            await db.commit()
        if not isinstance(log, list):
            return []
        return [item for item in log if isinstance(item, dict)]

    async def delete_run(self, run_id: str) -> None:
        await self.get_run_orm(run_id)
        async with async_session_factory() as db:
            await db.execute(delete(AdventureRun).where(AdventureRun.id == run_id))
            await db.commit()
        shutil.rmtree(self._images_dir / run_id, ignore_errors=True)

    # 巻き戻し時にユーザー設定として現在値を引き継ぐ state キー。
    # ターン後に変えた画像設定や人称までは巻き戻さない
    _REWIND_KEEP_KEYS = (
        "use_precise_reference",
        "enable_composite_scene",
        "respect_clothing_layers",
        "narration_voice",
        "narration_pronoun",
        # 口調は物語の出来事ではなく設定なので、巻き戻しても最新の選択を残す
        "player_speech_style",
        "player_speech_custom",
        # 対面会話モードも表示設定
        "companion_mode",
        "companion_avatar_id",
        # 持ち物システムの ON/OFF は設定。所持品そのものは巻き戻し先の
        # スナップショットに従う(再生成前に得た品だけが残ることはない)
        "inventory_enabled",
        # 改変の代償の ON/OFF も設定。代償そのものはスナップショットに従う
        "reality_cost_enabled",
        # 画像シードは run 定数。バックフィル前のスナップショットへ戻っても再採番しない
        "image_seed",
    )

    async def rewind_to_turn(self, run_id: str, turn_number: int) -> dict[str, Any]:
        """指定手番の完了時点まで巻き戻し、それ以降のターンを削除する。

        state_delta_json はターン適用後の全 state のスナップショットなので、
        逆適用は不要で代入だけで復元できる。終了済み run にも許可する
        (エンド前へ戻して結末を変えるのが主要ユースケース)。
        """
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            target = int(turn_number)
            if target == run.turn_count:
                # 二度押し・リトライは no-op 成功として現状を返す
                turns = sorted(run.turns, key=lambda item: item.turn_number)
                return self._serialize_run(run, turns)
            if target < 0 or target > run.turn_count:
                raise AdventureError(
                    "invalid_turn_number", "巻き戻し先の手番が不正です"
                )
            current_state = _json_load(run.state_json, {})
            if target == 0:
                opening = _json_load(getattr(run, "opening_state_json", None), {})
                if not isinstance(opening.get("state"), dict):
                    raise AdventureError(
                        "opening_state_unavailable",
                        "このシナリオは開始時点への巻き戻しに対応していません",
                    )
                restored_state = opening["state"]
                restored_image_path = str(
                    opening.get("current_image_path") or run.current_image_path
                )
                restored_portrait_path = opening.get("portrait_image_path")
                restored_background_path = opening.get("background_image_path")
            else:
                target_turn = next(
                    (item for item in run.turns if item.turn_number == target),
                    None,
                )
                if target_turn is None:
                    raise AdventureError(
                        "invalid_turn_number", "巻き戻し先の手番が見つかりません"
                    )
                restored_state = _json_load(target_turn.state_delta_json, {})
                restored_image_path = str(
                    target_turn.image_path or run.current_image_path
                )
                # 立ち絵は旧 run で欠落しうるため、対象手番から遡って補う
                restored_portrait_path = target_turn.portrait_image_path
                if not restored_portrait_path:
                    for item in sorted(
                        run.turns, key=lambda item: item.turn_number, reverse=True
                    ):
                        if item.turn_number < target and item.portrait_image_path:
                            restored_portrait_path = item.portrait_image_path
                            break
                # 背景キーは背景を作り直したターン以降にしか無い。欠落時は現状維持
                restored_background_path = restored_state.get(
                    "background_image_path"
                ) or getattr(run, "background_image_path", None)
            # 画像・人称のユーザー設定は現在値を引き継ぐ
            for key in self._REWIND_KEEP_KEYS:
                if key in current_state:
                    restored_state[key] = current_state[key]
            final_status = str(restored_state.get("final_status") or "")
            if final_status:
                # その手番時点で既に終了していた(エピローグ中の手番など)
                restored_status = final_status
                restored_ending_title = restored_state.get(
                    "final_ending_title"
                ) or _default_ending_title(run.preset, final_status)
                restored_ending_summary = restored_state.get("ending_summary")
            else:
                restored_status = "active"
                restored_ending_title = None
                restored_ending_summary = None
                for key in ("ending_summary", "epilogue"):
                    restored_state.pop(key, None)
            async with async_session_factory() as db:
                persisted = await db.get(AdventureRun, run_id)
                if persisted is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                await db.execute(
                    delete(AdventureTurn).where(
                        AdventureTurn.run_id == run_id,
                        AdventureTurn.turn_number > target,
                    )
                )
                persisted.state_json = json.dumps(restored_state, ensure_ascii=False)
                persisted.turn_count = target
                persisted.status = restored_status
                persisted.ending_title = restored_ending_title
                persisted.ending_summary = restored_ending_summary
                persisted.current_image_path = restored_image_path
                persisted.portrait_image_path = restored_portrait_path
                persisted.background_image_path = restored_background_path
                persisted.updated_at = datetime.now()
                await db.commit()
            # 削除ターンの画像はコミット後に best-effort で片付ける。
            # background-* はキャッシュ共有、turn-0-*/initial* は開幕解決に
            # 使われるため対象にしない
            run_dir = self._images_dir / run_id
            for prefix in ("turn", "portrait", "partner"):
                for path in run_dir.glob(f"{prefix}-*-*.png"):
                    try:
                        removed_turn = int(path.name.split("-")[1])
                    except (IndexError, ValueError):
                        continue
                    if removed_turn > target:
                        try:
                            path.unlink()
                        except OSError:
                            logger.warning(
                                "Adventure rewind could not remove image: %s", path
                            )
            refreshed = await self.get_run_orm(run_id, with_turns=True)
            turns = sorted(refreshed.turns, key=lambda item: item.turn_number)
            return self._serialize_run(refreshed, turns)

    async def start_epilogue(self, run_id: str) -> dict[str, Any]:
        """終了済み run をエピローグ(継続プレイ)へ移行する。

        run のステータスとリザルトは終了のまま保ち、以降のターン操作だけを
        許可する。既にエピローグなら no-op 成功。
        """
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            if run.status == "active":
                raise AdventureError(
                    "run_not_completed", "このシナリオはまだ終了していません"
                )
            state = _json_load(run.state_json, {})
            if not state.get("epilogue"):
                state["epilogue"] = True
                async with async_session_factory() as db:
                    persisted = await db.get(AdventureRun, run_id)
                    if persisted is None:
                        raise AdventureError(
                            "run_not_found", "アドベンチャーが見つかりません"
                        )
                    persisted.state_json = json.dumps(state, ensure_ascii=False)
                    persisted.updated_at = datetime.now()
                    await db.commit()
                run = await self.get_run_orm(run_id, with_turns=True)
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            return self._serialize_run(run, turns)

    def _merge_output(
        self,
        run: AdventureRun,
        output: AdventureDirectorOutput,
        turn_number: int,
        state_override: dict[str, Any] | None = None,
        epilogue: bool = False,
    ) -> tuple[dict[str, Any], str, bool, bool]:
        state = (
            state_override
            if state_override is not None
            else _json_load(run.state_json, {})
        )
        valid_ids = {item["id"] for item in state.get("milestones", [])}
        previously_completed = set(state.get("completed_milestones", []))
        completed = set(previously_completed)
        completed.update(
            item for item in output.completed_milestones if item in valid_ids
        )
        clues = list(
            dict.fromkeys([*state.get("clues", []), *output.discovered_clues])
        )[:20]
        previous_visual = state.get("visual_state", {})
        # stream_turn は _merge_output より前に visual_producer 内で
        # _apply_appearance_lock を実行済み。reality_alter ターンでは
        # そこで state["appearance_lock"] が更新済みのため、この再適用は
        # 新ロックに対する no-op になる(順序依存に注意)
        appearance_lock = state.get("appearance_lock")
        template_state = state.get("template_state", {})
        transformed = bool(
            isinstance(template_state, dict) and template_state.get("transformed")
        )
        if (
            not transformed
            and isinstance(appearance_lock, str)
            and appearance_lock.strip()
        ):
            output.visual_state.appearance = appearance_lock
        next_visual = output.visual_state.model_dump()
        clothing_changed = previous_visual.get("clothing", "") != next_visual.get(
            "clothing", ""
        )
        visual_changed = any(
            previous_visual.get(key) != next_visual.get(key)
            for key in (
                "location",
                "appearance",
                "clothing",
                "surroundings",
                "main_characters",
            )
        )
        state.update(
            {
                "completed_milestones": sorted(completed),
                "clues": clues,
                "visual_state": next_visual,
                "choices": [choice.model_dump() for choice in output.choices],
            }
        )
        if output.bgm:
            # None は「据え置き」で、前ターンの BGM と理由を維持する。
            # 理由はキー更新時だけ書き換え、キーと理由のペアを崩さない
            state["bgm"] = output.bgm
            state["bgm_reason"] = output.bgm_reason
        # 表情・身振りは手番ごとの表示用出力。据え置きせず毎手番上書きする
        state["partner_expression"] = output.partner_expression
        state["partner_gesture"] = output.partner_gesture

        if epilogue:
            # エピローグでは LLM 申告や max_turns 到達で run を終わらせない。
            # 成功エンド済み run は「全マイルストーン達成」が恒久的に真のため、
            # 「新規に全達成へ遷移したとき」だけ成功への逆転として扱う
            newly_complete = (
                bool(valid_ids)
                and completed == valid_ids
                and previously_completed != valid_ids
            )
            status = "success" if newly_complete else "continue"
        else:
            status = output.ending_status
            if completed == valid_ids and valid_ids:
                status = "success"
            elif turn_number >= run.max_turns and status == "continue":
                status = "partial" if completed else "failure"
        ending_title = output.ending_title
        ending_summary = output.ending_summary
        if status != "continue" and not ending_title:
            ending_title = _default_ending_title(run.preset, status)
        if status != "continue" and not ending_summary:
            ending_summary = output.narrative
        if not epilogue or status != "continue":
            # エピローグの continue ターンで None を書くと確定済みリザルトが消える
            state["ending_summary"] = ending_summary
        return state, status, visual_changed, clothing_changed

    def _explicit_clothing_from_input(
        self, user_input: str, language: str
    ) -> str | None:
        patterns = (
            r"(?P<item>[^。！？\n]{1,100}?)を(?:着る|着用する|身につける|身に着ける)",
            r"(?P<item>[^。！？\n]{1,100}?)に(?:着替える|着替えます)",
        )
        clothing = None
        for pattern in patterns:
            match = re.search(pattern, user_input.strip())
            if match:
                clothing = match.group("item").strip(" 、。！？")
                break
        if clothing is None and language != "ja":
            match = re.search(
                r"\b(?:put on|wear|change into)\s+(?:the\s+|an?\s+)?"
                r"(?P<item>[^.!?\n]{1,100})",
                user_input.strip(),
                flags=re.IGNORECASE,
            )
            if match:
                clothing = re.split(
                    r",|\s+(?:and|then)\s+", match.group("item"), maxsplit=1
                )[0].strip()
        if not clothing:
            return None

        clothing = re.sub(
            r"^(?:私は|僕は|俺は|自分は|君は|主人公は|すぐに|今すぐ|その場で)\s*",
            "",
            clothing,
        ).strip()
        return clothing or None

    def _clothing_narrative_suffix(
        self,
        clothing: str | None,
        narrative: str,
        language: str,
        *,
        narration_voice: str = NARRATION_VOICE_DEFAULT,
        narration_pronoun: str = NARRATION_PRONOUN_DEFAULT,
    ) -> str:
        if not clothing:
            return ""
        voice = normalize_narration_voice(narration_voice)
        if language == "ja":
            if re.search(r"(?:着た|着ている|着用した|着替えた)", narrative):
                return ""
            if voice == "first_person":
                subject = f"{normalize_narration_pronoun(narration_pronoun)}は"
            elif voice == "third_person":
                # 変身で性別が変わりうるため主語は補わず省略する
                subject = ""
            else:
                subject = "君は"
            return f"{subject}{clothing}を着用した。"
        if re.search(
            r"\b(?:put on|wearing|wore|changed into)\b",
            narrative,
            flags=re.IGNORECASE,
        ):
            return ""
        if voice == "first_person":
            return f"I put on {clothing}."
        if voice == "third_person":
            return f"They put on {clothing}."
        return f"You put on {clothing}."

    def _resolve_template_action(
        self,
        template: dict[str, Any] | None,
        state: dict[str, Any],
        user_input: str,
    ) -> dict[str, Any]:
        rule = template.get("rule", {}) if template else {}
        if rule.get("type") != "equipment_score":
            return {}

        template_state = state.setdefault(
            "template_state",
            {
                "worn_items": [],
                "flags": {},
                "score": 0,
                "transformed": False,
            },
        )
        worn_items = set(template_state.get("worn_items", []))
        item_actions: dict[str, str] = {}
        alias_by_item: dict[str, tuple[str, ...]] = {}
        for item in rule.get("items", []):
            item_id = str(item.get("id") or "")
            aliases = tuple(str(alias) for alias in item.get("aliases", []))
            if item_id and aliases:
                alias_by_item[item_id] = aliases
        for item in rule.get("items", []):
            item_id = str(item.get("id") or "")
            aliases = alias_by_item.get(item_id)
            if not item_id or not aliases:
                continue
            # 他アイテムの語で走査を打ち切り、隣の衣類の動詞を拾わないようにする。
            # 共有エイリアス（例: 「下着」）は境界にせず、両方の判定に残す。
            own = set(aliases)
            other_aliases = tuple(
                alias
                for other_id, other in alias_by_item.items()
                if other_id != item_id
                for alias in other
                if alias not in own
            )
            action = _last_equipment_action(
                user_input, aliases, other_aliases=other_aliases
            )
            if action == "wear":
                worn_items.add(item_id)
                worn_items.update(str(value) for value in item.get("implies", []))
                item_actions[item_id] = action
            elif action == "remove":
                worn_items.discard(item_id)
                item_actions[item_id] = action

        flags = dict(template_state.get("flags", {}))
        rule_read = bool(template_state.get("rule_read") or flags.get("rule_read"))
        if any(
            re.search(str(pattern), user_input, re.IGNORECASE)
            for pattern in rule.get("read_rule_patterns", [])
        ):
            rule_read = True
        flags["rule_read"] = rule_read

        goal_checked = bool(
            any(
                re.search(str(pattern), user_input, re.IGNORECASE)
                for pattern in rule.get("goal_subject_patterns", [])
            )
            and any(
                re.search(str(pattern), user_input, re.IGNORECASE)
                for pattern in rule.get("goal_action_patterns", [])
            )
        )
        base_outfit = {str(value) for value in rule.get("base_outfit", [])}
        required_items = {str(value) for value in rule.get("required_items", [])}
        scores = rule.get("scores", {})
        event = "continue"
        score = int(template_state.get("score", template_state.get("door_score", 0)))
        if goal_checked and required_items.issubset(worn_items):
            score = int(scores.get("success", 100))
            template_state["transformed"] = True
            event = "perfect_score"
        elif goal_checked and base_outfit.issubset(worn_items):
            score = int(scores.get("almost", 90))
            event = "almost_complete"
        elif goal_checked:
            score = int(scores.get("incomplete", 0))
            event = "incomplete"

        milestone_ids = rule.get("milestone_ids", {})
        completed: list[str] = []
        if rule_read and milestone_ids.get("rule_read"):
            completed.append(str(milestone_ids["rule_read"]))
        if base_outfit.issubset(worn_items) and milestone_ids.get("base_outfit"):
            completed.append(str(milestone_ids["base_outfit"]))
        if score == int(scores.get("success", 100)) and milestone_ids.get("success"):
            completed.append(str(milestone_ids["success"]))

        template_state.update(
            {
                "worn_items": sorted(worn_items),
                "flags": flags,
                "score": score,
                "rule_read": rule_read,
                "door_score": score,
            }
        )
        state["completed_milestones"] = completed
        return {
            "event": event,
            "goal_checked": goal_checked,
            "score": score,
            "door_score": score,
            "worn_items": sorted(worn_items),
            "item_actions": item_actions,
            "transformation_triggered": event == "perfect_score",
        }

    def _template_event_config(
        self, template: dict[str, Any] | None, resolution: dict[str, Any]
    ) -> dict[str, Any]:
        rule = template.get("rule", {}) if template else {}
        if rule.get("type") != "equipment_score":
            return {}
        return rule.get("events", {}).get(resolution.get("event"), {}) or {}

    def _template_narrative_suffix(
        self,
        template: dict[str, Any] | None,
        resolution: dict[str, Any],
        language: str,
    ) -> str:
        narrative_suffix = self._template_event_config(template, resolution).get(
            "narrative_suffix", {}
        )
        return str(narrative_suffix.get(language) or narrative_suffix.get("en") or "")

    def _enforce_template_visual(
        self,
        template: dict[str, Any] | None,
        state: dict[str, Any],
        visual_state: AdventureVisualState,
        resolution: dict[str, Any],
        language: str,
    ) -> None:
        rule = template.get("rule", {}) if template else {}
        if rule.get("type") != "equipment_score":
            return

        worn_items = set(resolution.get("worn_items", []))
        visible_clothing: list[str] = []
        for item in rule.get("items", []):
            item_id = str(item.get("id") or "")
            if item_id not in worn_items:
                continue
            labels = item.get("labels", {})
            visible_clothing.append(
                str(labels.get(language) or labels.get("en") or item_id)
            )
        visual_state.clothing = (
            "、".join(visible_clothing)
            if language == "ja"
            else ", ".join(visible_clothing)
        )
        if not visible_clothing:
            empty_clothing = rule.get("empty_clothing", {})
            visual_state.clothing = str(
                empty_clothing.get(language)
                or empty_clothing.get("en")
                or "not wearing any clothing"
            )

        appearance_transform = self._template_event_config(template, resolution).get(
            "appearance_transform"
        )
        if isinstance(appearance_transform, dict):
            visual_state.appearance = _transform_appearance(
                str(state.get("appearance_lock") or visual_state.appearance),
                appearance_transform,
            )

        # 毎ターン強制上書きすると visual_state が不変になり画像生成が常にスキップされる。
        # 地下室・ロッカー室などへ逸脱したときだけ authored visual_style で矯正する。
        if resolution.get("event") != "perfect_score":
            _apply_visual_style_to_state(
                visual_state,
                _template_visual_style(template),
                language,
                force=False,
            )

    def _missing_equipment_labels(
        self,
        template: dict[str, Any] | None,
        worn_items: set[str] | list[str],
        language: str,
    ) -> list[str]:
        rule = template.get("rule", {}) if template else {}
        required = {str(item) for item in rule.get("required_items", [])}
        worn = {str(item) for item in worn_items}
        missing = required - worn
        labels: list[str] = []
        for item in rule.get("items", []):
            item_id = str(item.get("id") or "")
            if item_id not in missing:
                continue
            item_labels = item.get("labels", {})
            labels.append(
                str(item_labels.get(language) or item_labels.get("en") or item_id)
            )
        return labels

    def _authored_event_choices(
        self,
        template: dict[str, Any] | None,
        resolution: dict[str, Any],
        language: str,
    ) -> list[dict[str, str]]:
        """テンプレート event に定義された作者 choices を正規化して返す。"""
        event_config = self._template_event_config(template, resolution)
        if not event_config:
            return []
        choices = event_config.get("choices", {}) or {}
        localized = choices.get(language) or choices.get("en") or []
        if not isinstance(localized, list):
            return []
        return _sanitize_choices(
            localized,
            language=language,
            fallback=[],
            source="authored_event_choices",
        )

    def _apply_equipment_score_choices(
        self,
        template: dict[str, Any] | None,
        state: dict[str, Any],
        language: str,
        *,
        resolution: dict[str, Any] | None = None,
        prefer_authored: bool = True,
    ) -> list[dict[str, str]] | None:
        """equipment_score の次手3択を返す。作者 choices 優先。非対象は None。"""
        if prefer_authored and resolution is not None:
            authored = self._authored_event_choices(template, resolution, language)
            if len(authored) == 3:
                return authored
            event_config = self._template_event_config(template, resolution)
            if event_config and event_config.get("ending_status"):
                # 成功/失敗エンディング時は着用導線を押し付けない
                return None
        return _equipment_score_choices(template, state, language)

    def _override_output_equipment_choices(
        self,
        template: dict[str, Any] | None,
        state: dict[str, Any],
        output: AdventureDirectorOutput,
        resolution: dict[str, Any],
        language: str,
    ) -> None:
        """LLM choices を equipment_score 決定論3択で上書きする（作者 choices は維持）。"""
        choices = self._apply_equipment_score_choices(
            template,
            state,
            language,
            resolution=resolution,
            prefer_authored=True,
        )
        if not choices:
            return
        # 作者 choices は _enforce_template_output 側で既に入っている場合がある
        authored = self._authored_event_choices(template, resolution, language)
        if len(authored) == 3:
            return
        output.choices = [AdventureChoice.model_validate(item) for item in choices]

    def _enforce_template_output(
        self,
        template: dict[str, Any] | None,
        state: dict[str, Any],
        output: AdventureDirectorOutput,
        resolution: dict[str, Any],
        language: str,
        *,
        apply_visual: bool = True,
        apply_narrative_suffix: bool = True,
    ) -> None:
        rule = template.get("rule", {}) if template else {}
        if rule.get("type") != "equipment_score":
            return

        output.completed_milestones = []
        output.ending_status = "continue"
        output.ending_title = None
        output.ending_summary = None
        if apply_visual:
            self._enforce_template_visual(
                template, state, output.visual_state, resolution, language
            )

        event_config = self._template_event_config(template, resolution)
        if not event_config and not resolution.get("goal_checked"):
            self._override_output_equipment_choices(
                template, state, output, resolution, language
            )
            return
        clues = event_config.get("clues", {}) if event_config else {}
        localized_clues = list(clues.get(language) or clues.get("en") or [])
        missing_labels = self._missing_equipment_labels(
            template, resolution.get("worn_items", []), language
        )
        if resolution.get("goal_checked") and missing_labels:
            if language == "ja":
                localized_clues.append(
                    "まだ不足している品: " + "、".join(missing_labels)
                )
            else:
                localized_clues.append("Still missing: " + ", ".join(missing_labels))
        if localized_clues:
            output.discovered_clues = list(
                dict.fromkeys([*output.discovered_clues, *localized_clues])
            )[:10]
        if apply_narrative_suffix:
            suffix = self._template_narrative_suffix(template, resolution, language)
            if suffix:
                output.narrative = f"{output.narrative.rstrip()}\n\n{suffix}"
        if (
            resolution.get("goal_checked")
            and missing_labels
            and resolution.get("event") in {"incomplete", "almost_complete"}
        ):
            if language == "ja":
                missing_line = "不足しているのは " + "、".join(missing_labels) + "。"
            else:
                missing_line = "Still missing: " + ", ".join(missing_labels) + "."
            if missing_line not in output.narrative:
                output.narrative = f"{output.narrative.rstrip()}\n\n{missing_line}"
        choices = event_config.get("choices", {}) if event_config else {}
        localized_choices = choices.get(language) or choices.get("en") or []
        if localized_choices:
            output.choices = [
                AdventureChoice.model_validate(item) for item in localized_choices
            ]
        else:
            self._override_output_equipment_choices(
                template, state, output, resolution, language
            )
        ending_status = event_config.get("ending_status") if event_config else None
        if ending_status:
            output.ending_status = str(ending_status)
            ending_title = event_config.get("ending_title", {})
            ending_summary = event_config.get("ending_summary", {})
            output.ending_title = (
                str(ending_title.get(language) or ending_title.get("en") or "") or None
            )
            output.ending_summary = (
                str(ending_summary.get(language) or ending_summary.get("en") or "")
                or None
            )

    async def stream_turn(
        self,
        *,
        run_id: str,
        client_turn_id: str,
        user_input: str,
        input_kind: str,
        gift_id: str | None = None,
        generate_portrait: bool = True,
        generate_partner_portrait: bool = True,
        generate_clues: bool = True,
        item_action: dict[str, Any] | None = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """ナラティブを逐次配信し、手がかり抽出と画像生成を並列実行する。

        流れ: 冪等性チェック → 状態の補正 → 文脈組み立て → 本文ストリーム →
        resolution / visual の並列生成（`_produce_turn_resolution` /
        `_produce_turn_visuals`） → 成果物の回収（`_collect_turn_artifacts`） →
        state と run への反映（`_apply_turn_state`） → 永続化（`_persist_turn`） →
        turn / image / cost / complete の配信。
        """
        # このターンで発生したAPI料金(OpenRouter)を集計し、終端でcostイベントを送る
        cost_tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            for existing in run.turns:
                if existing.client_turn_id == client_turn_id:
                    yield {
                        "event": "turn",
                        "data": self._serialize_turn(existing, language=run.language),
                    }
                    yield {"event": "complete", "data": {"status": run.status}}
                    return
            state = _json_load(run.state_json, {})
            epilogue = bool(state.get("epilogue"))
            if run.status != "active" and not epilogue:
                raise AdventureError("run_completed", "このシナリオは終了しています")
            _require_opening_started(state)
            await self._prepare_turn_state(run, state)

            # 衣装差分(同じキャラクターの VRM)があれば、物語と判定の両方へ渡す
            outfit_options = await self._companion_outfit_options(run, state)
            contexts = self._build_turn_contexts(
                run,
                state,
                user_input=user_input,
                input_kind=input_kind,
                gift_id=gift_id,
                epilogue=epilogue,
                outfit_options=outfit_options,
                item_action=item_action,
                recent_talk=await self._recent_chat_for_run(run),
            )
            input_kind = contexts.input_kind

            # 補助の生成も NovelAI へ向かう構成では、1 回の操作で文章を 1 回しか
            # 作れない。判定を本文と同じ生成で受け取り、絵の状態は手番では作らない
            single_call = novelai_aux_text_limited()
            yield {"event": "status", "data": {"phase": "narrative"}}
            narrative_result = _TurnNarrative()
            async for event in self._stream_turn_narrative(
                run,
                contexts,
                user_input=user_input,
                result=narrative_result,
                generate_clues=generate_clues,
                single_call=single_call,
            ):
                yield event
            narrative = narrative_result.text

            previous_visual = state.get("visual_state", {})
            job = _TurnVisualJob(
                run=run,
                state=state,
                contexts=contexts,
                narrative=narrative,
                explicit_clothing=narrative_result.explicit_clothing,
                previous_visual=previous_visual,
                generate_portrait=generate_portrait,
                generate_partner_portrait=generate_partner_portrait,
            )
            queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
            if single_call:
                resolution_task = asyncio.create_task(
                    self._deliver_inline_resolution(queue, narrative_result.resolution)
                )
                visual_task = asyncio.create_task(
                    self._defer_turn_visuals(
                        job, queue, resolution=narrative_result.resolution
                    )
                )
            else:
                resolution_task = asyncio.create_task(
                    self._produce_turn_resolution(
                        queue,
                        run=run,
                        contexts=contexts,
                        narrative=narrative,
                        generate_clues=generate_clues,
                    )
                )
                visual_task = asyncio.create_task(
                    self._produce_turn_visuals(job, queue)
                )
                yield {"event": "status", "data": {"phase": "clue_check"}}

            artifacts = _TurnArtifacts()
            async for event in self._collect_turn_artifacts(
                queue, run.id, artifacts, resolution_task, visual_task
            ):
                yield event
            for phase, error in artifacts.failures:
                yield {
                    "event": "error",
                    "data": {
                        "code": error.code
                        if isinstance(error, AdventureError)
                        else "generation_failed",
                        "message": str(error),
                        "phase": phase,
                        "retryable": True,
                    },
                }

            turn_result = self._apply_turn_state(
                run,
                state,
                contexts,
                artifacts,
                narrative=narrative,
                epilogue=epilogue,
                generate_clues=generate_clues,
            )
            turn = await self._persist_turn(
                run,
                client_turn_id=client_turn_id,
                user_input=user_input,
                input_kind=input_kind,
                result=turn_result,
            )
            result = self._turn_result_payload(run, turn, turn_result)

            yield {"event": "turn", "data": result}
            if artifacts.image_path is not None:
                yield {
                    "event": "image",
                    "data": {
                        "image_url": self.image_url(run.id, artifacts.image_path),
                        "turn_id": turn.id,
                    },
                }
            if cost_tracker.total_usd > 0:
                yield {
                    "event": "cost",
                    "data": {"cost_usd": cost_tracker.total_usd},
                }
            yield {
                "event": "complete",
                "data": {
                    "status": result["run_status"],
                    "ending_title": result["ending_title"],
                    "ending_summary": result["ending_summary"],
                },
            }

    async def _prepare_turn_state(
        self, run: AdventureRun, state: dict[str, Any]
    ) -> None:
        """旧 run の state を補正し、初回ターンなら手番0のスナップショットを保存する。"""
        # 開始時外見のバックフィル。旧runは「今の姿」を基準に採用するため
        # 過去の改変までは遡れないが、以後の改変は正しく追える。手番0の
        # スナップショットにも載るよう opening_state_json 保存の前で行う
        if "initial_appearance_lock" not in state:
            state["initial_appearance_lock"] = str(state.get("appearance_lock") or "")
        sim_backfill = state.get("sim")
        if isinstance(sim_backfill, dict) and "initial_partner_appearance" not in state:
            state["initial_partner_appearance"] = str(
                sim_backfill.get("partner_appearance") or ""
            )
        # 同一性タグ署名と画像シードのバックフィル(identity_signature.py)。
        # 旧 run は直近の画像タグ、無ければ外見ロックから署名を起こす
        _run_image_seed(state)
        last_prompt = state.get("last_image_prompt")
        stored_prompt = last_prompt if isinstance(last_prompt, dict) else {}
        if not str(state.get("identity_tags") or ""):
            backfilled = signature_from_tags(
                str(stored_prompt.get("player_tags") or "")
            ) or signature_from_tags(str(state.get("appearance_lock") or ""))
            if backfilled:
                state["identity_tags"] = backfilled
        if isinstance(sim_backfill, dict) and not str(
            state.get("partner_identity_tags") or ""
        ):
            _entry, partner_tags = _romance_partner_visual_entry(
                list(state.get("visual_state", {}).get("main_characters") or []),
                [str(tag) for tag in (stored_prompt.get("npc_tags") or [])],
                str(sim_backfill.get("partner_name") or ""),
            )
            backfilled_partner = signature_from_tags(
                identity_tags_only(partner_tags)
            ) or signature_from_tags(
                identity_tags_only(str(sim_backfill.get("partner_appearance") or ""))
            )
            if backfilled_partner:
                state["partner_identity_tags"] = backfilled_partner

        self._complete_current_age_signatures(state, stored_prompt)

        # 手番0への巻き戻し用に、最初のターン処理前の状態を保存する。
        # 旧runの初回ターンでも拾えるようここで行う(create_run 直後とは
        # 開幕画像生成の分だけ state が違うため、この時点の値が正)
        if run.turn_count == 0 and not run.opening_state_json:
            run.opening_state_json = json.dumps(
                {
                    "state": state,
                    "current_image_path": run.current_image_path,
                    "portrait_image_path": run.portrait_image_path,
                    "background_image_path": run.background_image_path,
                },
                ensure_ascii=False,
            )
            async with async_session_factory() as db:
                persisted_run = await db.get(AdventureRun, run.id)
                if persisted_run is not None:
                    persisted_run.opening_state_json = run.opening_state_json
                    await db.commit()

    async def _stream_turn_narrative(
        self,
        run: AdventureRun,
        contexts: _TurnContexts,
        *,
        user_input: str,
        result: _TurnNarrative,
        generate_clues: bool = True,
        single_call: bool = False,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """本文を逐次配信し、確定した本文と明示着替えを `result` に入れる。

        single_call は本文と判定を 1 回で生成する手番。本文に続けて判定の JSON を
        書かせ、JSON は配信せずに `result.resolution` へ入れる。
        """
        template = contexts.template
        narrative = ""
        # 判定の JSON は画面へ流さず、本文だけを流す
        sections = JsonSectionStream("tail") if single_call else None
        data_section = (
            self._turn_data_section(
                run.language,
                look_clothing_allowed=template is None,
                look_appearance_allowed=contexts.appearance_update_allowed,
                **self._resolution_options(contexts, generate_clues=generate_clues),
            )
            if single_call
            else ""
        )
        stream = llm_service.generate_feeling_stream(
            self._narrative_system_prompt(
                run.language,
                narration_voice=contexts.narration_voice,
                narration_pronoun=contexts.narration_pronoun,
                speech_rule=contexts.speech_rule,
                romance=contexts.romance_sim is not None,
                script_names=contexts.script_names,
                wardrobe=bool(contexts.outfit_options),
                inventory=contexts.inventory_enabled,
                reality_cost=contexts.reality_cost_enabled,
                data_section=data_section,
            ),
            _turn_user_prompt(contexts.turn_context, single_call=single_call),
            provider_override=resolve_text_provider(),
            novelai_model_override=run.text_model,
            usage_callback=record_cost,
        )
        try:
            async for chunk in stream:
                if not chunk:
                    continue
                if sections is not None:
                    chunk = sections.feed(chunk)
                    if not chunk:
                        continue
                narrative += chunk
                yield {"event": "narrative_chunk", "data": {"chunk": chunk}}
        except (LLMServiceError, LiteLLMClientError) as error:
            # 受け側(ルーター)が画面へ出せるのは AdventureError だけ
            logger.error("Adventure narrative stream failed: %s", error)
            raise AdventureError(
                "narrative_failed",
                getattr(error, "user_message", None)
                or _narrative_failed_message(run.language),
            ) from error
        if sections is not None:
            held = sections.flush()
            if held:
                yield {"event": "narrative_chunk", "data": {"chunk": held}}
            # 本文は JSON の切り出し(extract_json_object)に掛けない。掛けると
            # 本文に波かっこがあるだけで本文が削られる
            narrative, resolution_json = sections.finish()
            narrative = narrative[:3000].strip()
            resolution_model = (
                AdventureRomanceResolutionOutput
                if contexts.romance_sim is not None
                else AdventureResolutionOutput
            )
            resolution_context = {
                "fallback_choices": _default_director_choices(run.language),
                "language": run.language,
            }
            result.resolution = validate_optional_json(
                resolution_model, resolution_json, context=resolution_context
            ) or _salvage_turn_resolution(
                resolution_model,
                resolution_json,
                language=run.language,
                context=resolution_context,
            )
        else:
            narrative = extract_json_object(narrative.strip())[:3000].strip()
        if not narrative:
            raise AdventureError(
                "invalid_model_output",
                "物語生成結果を解析できませんでした。もう一度お試しください",
            )

        # 持ち物パネルの行動は定型文(「〜を身につける」)なので明示着替え検出に
        # 掛けない。掛けると visual_state.clothing が品名で丸ごと置き換わる
        explicit_clothing = (
            None
            if template or contexts.input_kind == "item_action"
            else self._explicit_clothing_from_input(user_input, run.language)
        )
        suffix = (
            self._template_narrative_suffix(
                template, contexts.template_resolution, run.language
            )
            if template
            else self._clothing_narrative_suffix(
                explicit_clothing,
                narrative,
                run.language,
                narration_voice=contexts.narration_voice,
                narration_pronoun=contexts.narration_pronoun,
            )
        )
        if suffix:
            narrative = f"{narrative.rstrip()}\n\n{suffix}"
            yield {"event": "narrative_chunk", "data": {"chunk": f"\n\n{suffix}"}}
        # 確定した持ち物行動(着脱・破棄)を本文が書き落としたときだけ1文補う
        item_suffix = item_resolution_narrative_suffix(
            contexts.item_resolution,
            narrative,
            run.language,
            narration_voice=contexts.narration_voice,
            narration_pronoun=contexts.narration_pronoun,
        )
        if item_suffix:
            narrative = f"{narrative.rstrip()}\n\n{item_suffix}"
            yield {"event": "narrative_chunk", "data": {"chunk": f"\n\n{item_suffix}"}}
        yield {"event": "narrative_done", "data": {"narrative": narrative}}
        result.text = narrative
        result.explicit_clothing = explicit_clothing

    @staticmethod
    def _resolution_options(
        contexts: _TurnContexts, *, generate_clues: bool
    ) -> dict[str, Any]:
        """判定のプロンプトを決める、その手番の設定。

        判定だけを生成する呼び出しと、本文に続けて判定を書かせる呼び出しで共有する。
        """
        return {
            "narration_voice": contexts.narration_voice,
            "narration_pronoun": contexts.narration_pronoun,
            "romance": contexts.romance_sim is not None,
            "include_clues": generate_clues,
            "companion": contexts.script_names is not None,
            "outfit_keys": tuple(
                str(option["key"]) for option in contexts.outfit_options
            ),
            "inventory": contexts.inventory_enabled,
            "reality_patch": contexts.input_kind == "reality_alter",
            "work": contexts.input_kind == "work",
            "reality_cost": contexts.reality_cost_enabled,
            "reality_cost_due": contexts.reality_cost_source is not None,
        }

    async def _produce_turn_resolution(
        self,
        queue: asyncio.Queue[tuple[str, Any]],
        *,
        run: AdventureRun,
        contexts: _TurnContexts,
        narrative: str,
        generate_clues: bool,
    ) -> None:
        """確定本文から選択肢・手掛かり・結果を抽出してキューへ積む。"""
        try:
            resolution = await self._generate_resolution_output(
                narrative=narrative,
                turn_context=contexts.turn_context,
                language=run.language,
                text_model=run.text_model,
                **self._resolution_options(contexts, generate_clues=generate_clues),
            )
            await queue.put(("resolution", resolution))
        except Exception as error:
            logger.warning("Adventure resolution generation failed: %s", error)
            await queue.put(("resolution_error", error))

    async def _produce_turn_visuals(
        self, job: _TurnVisualJob, queue: asyncio.Queue[tuple[str, Any]]
    ) -> None:
        """visual 出力を生成し、背景・立ち絵・合成シーンを作ってキューへ積む。

        キューに積むメッセージ: visual / visual_error / status / background /
        portrait / portrait_error / portrait_skipped / partner_portrait /
        partner_skipped / image / image_error / image_skipped。
        消費側は portrait と image の終了メッセージで読み取りを止めるため、
        partner_skipped は必ずそれより前に積む。
        """
        run = job.run
        state = job.state
        contexts = job.contexts
        template = contexts.template
        template_resolution = contexts.template_resolution
        romance_sim = contexts.romance_sim
        previous_visual = job.previous_visual

        async def skip_partner(code: str) -> None:
            # 攻略対象の立ち絵を描かなかった理由の記録(romance のみ)。
            # 毎ターン描く OFF はどのゲートで止まっても not_requested にまとめる
            if romance_sim is None:
                return
            await queue.put(
                (
                    "partner_skipped",
                    code
                    if job.generate_partner_portrait
                    else PARTNER_PORTRAIT_NOT_REQUESTED,
                )
            )

        try:
            visual = await self._generate_visual_output(
                narrative=job.narrative,
                turn_context=contexts.visual_turn_context,
                previous_visual=previous_visual,
                appearance_lock=contexts.appearance_lock,
                language=run.language,
                text_model=run.text_model,
                previous_image_tags=state.get("last_image_prompt"),
                respect_clothing_layers=bool(state.get("respect_clothing_layers")),
                romance=romance_sim is not None,
                romance_partner={
                    "name": str(romance_sim.get("partner_name") or ""),
                    "appearance": str(romance_sim.get("partner_appearance") or ""),
                    "identity_tags": contexts.partner_identity_tags or None,
                }
                if romance_sim is not None
                else None,
                inventory_worn=bool(
                    contexts.visual_turn_context.get("worn_inventory_items")
                ),
                identity_tags=contexts.identity_tags,
            )
        except Exception as error:
            logger.warning("Adventure visual generation failed: %s", error)
            await skip_partner(PARTNER_PORTRAIT_VISUAL_FAILED)
            await queue.put(("visual_error", error))
            return
        if template:
            self._enforce_template_visual(
                template,
                state,
                visual.visual_state,
                template_resolution,
                run.language,
            )
        elif job.explicit_clothing:
            visual.visual_state.clothing = job.explicit_clothing
        # 外見が変わり得る手番だけロックの更新を許可し、変化を以後の
        # ターンへ引き継ぐ。それ以外のターンは従来どおりロックで固定する
        self._apply_appearance_lock(
            state,
            visual.visual_state,
            allow_update=contexts.appearance_update_allowed,
        )
        # 同一性タグ署名も外見が変わり得る手番(現実改変・宣言の反映・進行型
        # ルール・作品シナリオの変身)だけ、この手番の出力から作り直す。
        # 画像ヘルパは DB から state を読み直すため、値は override で渡す
        if contexts.appearance_update_allowed or (
            template_resolution.get("event") == "perfect_score"
        ):
            self._refresh_identity_tags(
                state,
                visual,
                template=template,
                template_resolution=template_resolution,
            )
            if romance_sim is not None:
                self._refresh_partner_identity_tags(state, visual, romance_sim)
        else:
            self._complete_current_age_signatures(state, visual.model_dump())
        identity_override = str(state.get("identity_tags") or "")
        partner_identity_override = str(state.get("partner_identity_tags") or "")
        await queue.put(("visual", visual))

        next_visual = visual.visual_state.model_dump()
        clothing_changed = previous_visual.get("clothing", "") != next_visual.get(
            "clothing", ""
        )
        item_actions = bool(template_resolution.get("item_actions"))
        # このターンで確定した装備。DBへの永続化はターン終了後なので、
        # 画像生成には state 経由ではなく解決結果をそのまま渡す。
        resolved_worn_items = (
            [str(item) for item in template_resolution.get("worn_items", [])]
            if template
            else None
        )
        should_generate_image = (
            clothing_changed
            or item_actions
            or _visual_state_changed(previous_visual, next_visual)
            or _image_tags_changed(state.get("last_image_prompt"), visual)
        )
        if not should_generate_image:
            await skip_partner(PARTNER_PORTRAIT_SCENE_UNCHANGED)
            await queue.put(("portrait_skipped", None))
            await queue.put(("image_skipped", None))
            return
        # romance は現在地と時間帯ごとに背景を用意する。合成モードでは
        # この背景が img2img の下地、非合成モードではステージ背景になるため、
        # 合成シーンより前に確定させる
        fresh_background_path: Path | None = None
        # 対面会話モード(romance 専用): 手番の画像は背景+攻略対象だけ。
        # 背景は現在地が変わったときだけ描き直し、昼夜では変えない
        companion = romance_sim is not None and bool(state.get("companion_mode"))
        location_changed = romance_location_key(
            str(previous_visual.get("location") or "")
        ) != romance_location_key(str(next_visual.get("location") or ""))

        async def background_step() -> None:
            nonlocal fresh_background_path
            if romance_sim is None:
                return
            background_slot: str | None
            if companion:
                if not location_changed and getattr(run, "background_image_path", None):
                    return
                background_slot = None
                background_tags = strip_romance_time_of_day(visual.scene_tags)
            else:
                _, background_slot = romance_day_slot(run.turn_count + 1)
                background_tags = apply_romance_time_of_day(
                    visual.scene_tags, background_slot
                )
            try:
                background_result = await self._ensure_romance_background_unlocked(
                    run.id,
                    scene_tags=background_tags,
                    location=str(visual.visual_state.location or ""),
                    slot=background_slot,
                    nsfw_mode=bool(run.nsfw_mode),
                )
            except Exception as error:
                # 背景の失敗はターン進行を止めない。既存背景のまま続ける
                logger.warning(
                    "Adventure romance background generation failed: %s", error
                )
                return
            if background_result is not None:
                fresh_background_path = background_result[0]
                await queue.put(("background", background_result))

        # 旧 run のキー未設定時は _serialize_run と同じく合成モード扱いにする。
        # 既定を食い違わせると、UIは合成モード表示のままターン中は合成画像を
        # 描き直さないため、ステージの絵が更新されなくなる
        enable_composite = (
            False if companion else bool(state.get("enable_composite_scene", True))
        )
        # 立ち絵の毎ターン生成OFF。合成モード・精密参照の有無に関わらず効く。
        # 主人公と攻略対象は個別に省略でき、省略した側は前ターンの1枚を
        # 使い回す。合成モードでは前ターンの立ち絵をキャラクター参照へ流用する。
        # 対面会話モードでは主人公立ち絵と合成シーンを設定に関わらず省く
        skip_player_portrait = True if companion else not job.generate_portrait
        draw_partner_portrait = (
            romance_sim is not None and job.generate_partner_portrait
        )
        if drawing_needs_click():
            # NovelAI は生成ごとに人の操作が要るため、手番では描かずに段取りだけを
            # 残し、「描く」を押すたびに 1 枚ずつ描く(draw_pending_image)
            await self._queue_pending_turn_images(
                run,
                state,
                queue,
                romance_sim=romance_sim,
                turn_number=run.turn_count + 1,
                visual=visual,
                companion=companion,
                location_changed=location_changed,
                enable_composite=enable_composite,
                skip_player_portrait=skip_player_portrait,
                draw_partner_portrait=draw_partner_portrait,
                redraw_from_reference=clothing_changed or item_actions,
                worn_items=resolved_worn_items,
                identity=identity_override,
                partner_identity=partner_identity_override,
                skip_partner=skip_partner,
            )
            return
        # 合成シーンは立ち絵の設定に関わらず毎ターン描き直すため、
        # 画像工程が全く無くなるのは非合成モードのときだけ
        if not enable_composite and skip_player_portrait and not draw_partner_portrait:
            await background_step()
            await skip_partner(PARTNER_PORTRAIT_NOT_REQUESTED)
            await queue.put(("portrait_skipped", None))
            await queue.put(("image_skipped", None))
            return
        # step 情報はフロントのプログレスバー用。phase は既存契約を維持する
        image_step_count = (
            int(not skip_player_portrait)
            + int(draw_partner_portrait)
            + int(enable_composite)
        )
        # 立ち絵・攻略対象立ち絵・合成シーンで run 固定のシードを共有し、
        # 手番をまたいでも顔立ち・衣装の描画差を抑える
        turn_seed = _run_image_seed(state)

        async def portrait_step() -> Path | None:
            if skip_player_portrait:
                await queue.put(("portrait_skipped", None))
                return None
            try:
                path, _ = await self._generate_portrait_unlocked(
                    run.id,
                    None,
                    redraw_from_reference=clothing_changed or item_actions,
                    prompt_override=visual,
                    turn_number=run.turn_count + 1,
                    worn_items_override=resolved_worn_items,
                    seed_override=turn_seed,
                    identity_tags_override=identity_override,
                    partner_identity_override=partner_identity_override,
                )
            except Exception as error:
                logger.warning("Adventure turn portrait generation failed: %s", error)
                await queue.put(("portrait_error", error))
                return None
            await queue.put(("portrait", path))
            return path

        # romance の攻略対象立ち絵。毎ターン生成してそのターンの表情・服装を
        # 反映する。非合成モードでは主人公と並置表示し、合成モードでは
        # 合成シーンの2枚目のキャラクター参照として使う
        partner_tags = ""
        if draw_partner_portrait:
            partner_tags = _romance_partner_turn_portrait_tags(
                list(visual.visual_state.main_characters),
                list(visual.npc_tags),
                str(romance_sim.get("partner_name") or ""),
                str(romance_sim.get("partner_appearance") or ""),
            )
        if romance_sim is not None and not partner_tags:
            # 相手が場面に居ない(タグを組めない)手番は描き直さず前の1枚を残す。
            # 合成モードで毎ターン描く OFF のときもここに落ちるが、
            # skip_partner が not_requested に写す
            await skip_partner(PARTNER_PORTRAIT_PARTNER_ABSENT)

        async def partner_step() -> Path | None:
            if not partner_tags:
                return None
            try:
                path = await self._generate_partner_portrait_unlocked(
                    run.id,
                    partner_tags=partner_tags,
                    turn_number=run.turn_count + 1,
                    seed_override=turn_seed,
                    partner_identity_override=partner_identity_override,
                )
            except Exception as error:
                # 相手立ち絵の失敗はターン進行を止めない
                logger.warning(
                    "Adventure partner portrait generation failed: %s", error
                )
                await skip_partner(PARTNER_PORTRAIT_FAILED)
                return None
            await queue.put(("partner_portrait", path))
            return path

        def status_message(step: str, step_index: int) -> tuple[str, dict[str, Any]]:
            return (
                "status",
                {
                    "phase": "image_generation",
                    "step": step,
                    "step_index": step_index,
                    "step_count": image_step_count,
                },
            )

        portrait_path: Path | None = None
        partner_path: Path | None = None
        if _image_calls_parallelizable():
            # OpenRouterは従量課金のクラウドAPIなので、背景・主人公立ち絵・
            # 攻略対象立ち絵を並列生成して待ち時間を短縮する。工程単位の
            # 進捗は追えないため、先頭工程のstatusを1件だけ出す
            if not skip_player_portrait or partner_tags:
                await queue.put(
                    status_message(
                        "portrait" if not skip_player_portrait else "partner", 1
                    )
                )
            _, portrait_path, partner_path = await asyncio.gather(
                background_step(), portrait_step(), partner_step()
            )
        else:
            # 主人公→攻略対象→合成シーンの順に直列生成する
            await background_step()
            if not skip_player_portrait:
                await queue.put(status_message("portrait", 1))
            portrait_path = await portrait_step()
            if partner_tags:
                # 主人公を省略したターンでは先頭の工程になる
                await queue.put(
                    status_message("partner", int(not skip_player_portrait) + 1)
                )
            partner_path = await partner_step()
        if not enable_composite:
            await queue.put(("image_skipped", None))
            return
        await queue.put(status_message("composite", image_step_count))
        try:
            # このターンで背景を描き直した場合はその1枚を下地にする。
            # run オブジェクトはターン開始時点の読みなので直接は使えない
            background_file = (
                fresh_background_path
                if fresh_background_path is not None
                else _stored_image(getattr(run, "background_image_path", None))
            )
            background_bytes = (
                background_file.read_bytes() if background_file is not None else None
            )
            # 立ち絵を省略したターンは前ターンの1枚を参照に流用する。
            # 描き直した直後の1枚ではないため参照強度は弱める
            reference_path = portrait_path
            if reference_path is None:
                reference_path = _stored_image(
                    getattr(run, "portrait_image_path", None)
                )
            image_path, _ = await self._generate_image_unlocked(
                run.id,
                None,
                redraw_from_reference=clothing_changed or item_actions,
                prompt_override=visual,
                turn_number=run.turn_count + 1,
                source_image_override=background_bytes,
                character_reference_image_override=reference_path.read_bytes()
                if reference_path is not None
                else None,
                character_reference_is_fresh=portrait_path is not None,
                partner_reference_image_override=partner_path.read_bytes()
                if partner_path is not None
                else None,
                worn_items_override=resolved_worn_items,
                seed_override=turn_seed,
                identity_tags_override=identity_override,
                partner_identity_override=partner_identity_override,
            )
            await queue.put(("image", image_path))
        except Exception as error:
            logger.warning("Adventure turn image generation failed: %s", error)
            await queue.put(("image_error", error))

    @staticmethod
    async def _deliver_inline_resolution(
        queue: asyncio.Queue[tuple[str, Any]],
        resolution: AdventureResolutionOutput | None,
    ) -> None:
        """本文と同じ生成で受け取った判定を、成果物のキューへ積む。"""
        if resolution is None:
            # 本文は使い、選択肢と判定は既定の値にする(_apply_turn_state)
            await queue.put(
                (
                    "resolution_error",
                    AdventureError(
                        "invalid_model_output",
                        "選択肢と判定を読み取れなかったため、既定の選択肢で続けます",
                    ),
                )
            )
            return
        await queue.put(("resolution", resolution))

    def _visual_state_from_look_change(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        contexts: _TurnContexts,
        *,
        look_change: AdventureLookChange | None,
        explicit_clothing: str | None,
    ) -> AdventureVisualState:
        """絵の状態を作る生成を呼ばない手番の、手番後の見た目。

        前の手番の見た目に、判定が返した場所・服装・外見の変化だけを反映する。
        採否の規則は絵の状態を作る生成と同じ(服装は作品シナリオでは作者の判定、
        外見は外見が変わり得る手番だけ)。同行者や周囲の様子は、最初の「絵を描く」で
        場面を読み取るまで前のまま。
        """
        template = contexts.template
        visual_state = self._fallback_visual_state(
            state.get("visual_state", {}), contexts.appearance_lock
        )
        appearance_changed = False
        if look_change is not None:
            if look_change.location and not _template_visual_style(template):
                visual_state.location = look_change.location
            if look_change.clothing and template is None:
                visual_state.clothing = look_change.clothing
            if look_change.appearance and contexts.appearance_update_allowed:
                visual_state.appearance = look_change.appearance
                appearance_changed = True
        if template:
            self._enforce_template_visual(
                template,
                state,
                visual_state,
                contexts.template_resolution,
                run.language,
            )
            if contexts.template_resolution.get("event") == "perfect_score":
                # 作品シナリオの変身は規則どおりのタグの置き換えなので、
                # 同一性署名も絵の状態を待たずに作り直せる
                transform = self._template_event_config(
                    template, contexts.template_resolution
                ).get("appearance_transform")
                if isinstance(transform, dict):
                    transformed = signature_from_tags(
                        _transform_appearance(
                            str(state.get("identity_tags") or ""), transform
                        )
                    )
                    if transformed:
                        state["identity_tags"] = transformed
        elif explicit_clothing:
            visual_state.clothing = explicit_clothing
        self._apply_appearance_lock(
            state, visual_state, allow_update=appearance_changed
        )
        return visual_state

    async def _defer_turn_visuals(
        self,
        job: _TurnVisualJob,
        queue: asyncio.Queue[tuple[str, Any]],
        *,
        resolution: AdventureResolutionOutput | None,
    ) -> None:
        """本文と判定を 1 回で生成する手番: 絵の状態は作らず、描く段取りだけを残す。

        1 回の操作で文章を 1 回しか作れないので、絵のためのタグづくりは手番で呼ばない。
        判定が返した見た目の変化だけを反映し、描く順の見込みと場面の読み取りに使う
        材料を images_pending で積む。最初の「絵を描く」が場面を読み取って 1 枚描く
        (_read_pending_scene)。キューに積むメッセージは _produce_turn_visuals と同じ。
        """
        run = job.run
        state = job.state
        contexts = job.contexts
        romance_sim = contexts.romance_sim
        previous_visual = job.previous_visual

        async def skip_partner(code: str) -> None:
            if romance_sim is None:
                return
            await queue.put(
                (
                    "partner_skipped",
                    code
                    if job.generate_partner_portrait
                    else PARTNER_PORTRAIT_NOT_REQUESTED,
                )
            )

        try:
            visual_state = self._visual_state_from_look_change(
                run,
                state,
                contexts,
                look_change=resolution.look_change if resolution else None,
                explicit_clothing=job.explicit_clothing,
            )
        except Exception as error:
            logger.warning("Adventure look change could not be applied: %s", error)
            await skip_partner(PARTNER_PORTRAIT_VISUAL_FAILED)
            await queue.put(("visual_error", error))
            return
        await queue.put(("visual_state", visual_state))

        next_visual = visual_state.model_dump()
        template_resolution = contexts.template_resolution
        clothing_changed = previous_visual.get("clothing", "") != next_visual.get(
            "clothing", ""
        )
        item_actions = bool(template_resolution.get("item_actions"))
        companion = romance_sim is not None and bool(state.get("companion_mode"))
        location_changed = romance_location_key(
            str(previous_visual.get("location") or "")
        ) != romance_location_key(str(next_visual.get("location") or ""))
        scene = _unread_scene_material(
            state.get("pending_images"),
            narrative=job.narrative,
            contexts=contexts,
            explicit_clothing=job.explicit_clothing,
            redraw_from_reference=clothing_changed or item_actions,
            generate_portrait=job.generate_portrait,
            generate_partner_portrait=job.generate_partner_portrait,
        )
        try:
            await self._queue_pending_turn_images(
                run,
                state,
                queue,
                romance_sim=romance_sim,
                turn_number=run.turn_count + 1,
                # タグは場面を読み取るまで無い。描く順の見込みを作るための仮の値
                visual=AdventureVisualOutput(
                    visual_state=visual_state,
                    scene_tags=_UNREAD_SCENE_TAGS,
                    player_tags=_UNREAD_SCENE_TAGS,
                ),
                companion=companion,
                location_changed=location_changed,
                enable_composite=False
                if companion
                else bool(state.get("enable_composite_scene", True)),
                skip_player_portrait=True if companion else not job.generate_portrait,
                draw_partner_portrait=romance_sim is not None
                and job.generate_partner_portrait,
                redraw_from_reference=bool(scene["redraw_from_reference"]),
                worn_items=[
                    str(item) for item in template_resolution.get("worn_items", [])
                ]
                if contexts.template
                else None,
                identity="",
                partner_identity="",
                skip_partner=skip_partner,
                unread_scene=scene,
            )
        except Exception as error:
            # 段取りを作れなくても手番は進める(その手番の絵が描けないだけ)
            logger.warning("Adventure pending image plan failed: %s", error)
            await queue.put(("portrait_skipped", None))
            await queue.put(("image_skipped", None))

    async def _queue_pending_turn_images(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        queue: asyncio.Queue[tuple[str, Any]],
        *,
        romance_sim: dict[str, Any] | None,
        turn_number: int,
        visual: AdventureVisualOutput,
        companion: bool,
        location_changed: bool,
        enable_composite: bool,
        skip_player_portrait: bool,
        draw_partner_portrait: bool,
        redraw_from_reference: bool,
        worn_items: list[str] | None,
        identity: str,
        partner_identity: str,
        skip_partner: Callable[[str], Awaitable[None]],
        unread_scene: dict[str, Any] | None = None,
    ) -> None:
        """NovelAI の手番: 絵は描かず、描く順と描くための材料を images_pending で積む。

        描かずに済む背景(同じ場所・時間帯の描き置き)はこの場で反映する。手番中と
        同じ材料(タグ・シード・同一性署名)で描けるよう、draw_pending_image へ渡す。

        unread_scene は絵の状態を作る生成を手番で呼ばなかったとき(本文と判定を 1 回で
        生成する手番)の、場面の読み取りに使う材料。このとき visual のタグは仮の値で、
        描く順は見込みになる。段取りにはタグを入れずに材料を残し、最初の「描く」で
        場面を読み取ってから段取りを作り直す(_read_pending_scene)。
        """
        steps: list[str] = []
        background: dict[str, Any] | None = None
        if romance_sim is not None and not (
            companion
            and not location_changed
            and getattr(run, "background_image_path", None)
        ):
            background_slot: str | None
            if companion:
                background_slot = None
                background_tags = strip_romance_time_of_day(visual.scene_tags)
            else:
                _, background_slot = romance_day_slot(turn_number)
                background_tags = apply_romance_time_of_day(
                    visual.scene_tags, background_slot
                )
            location = str(visual.visual_state.location or "")
            if await self._romance_background_needs_drawing(
                run.id, location=location, slot=background_slot
            ):
                steps.append("background")
                background = {
                    "scene_tags": background_tags,
                    "location": location,
                    "slot": background_slot,
                }
            else:
                # 描き置きがあれば生成せずに差し替わる(無ければ今の背景のまま)
                try:
                    cached = await self._ensure_romance_background_unlocked(
                        run.id,
                        scene_tags=background_tags,
                        location=location,
                        slot=background_slot,
                        nsfw_mode=bool(run.nsfw_mode),
                    )
                except Exception as error:
                    logger.warning(
                        "Adventure romance background lookup failed: %s", error
                    )
                    cached = None
                if cached is not None:
                    await queue.put(("background", cached))
        if not skip_player_portrait:
            steps.append("portrait")
        partner_tags = ""
        if draw_partner_portrait and romance_sim is not None:
            partner_tags = _romance_partner_turn_portrait_tags(
                list(visual.visual_state.main_characters),
                list(visual.npc_tags),
                str(romance_sim.get("partner_name") or ""),
                str(romance_sim.get("partner_appearance") or ""),
            )
            if partner_tags:
                steps.append("partner")
        if enable_composite:
            steps.append("composite")
        await skip_partner(
            PARTNER_PORTRAIT_PENDING
            if partner_tags
            else PARTNER_PORTRAIT_PARTNER_ABSENT
        )
        if steps:
            plan: dict[str, Any] = {
                "phase": "turn",
                "turn_number": turn_number,
                "steps": steps,
                "drawn": [],
                "prompt": visual.model_dump(mode="json"),
                "redraw_from_reference": redraw_from_reference,
                "worn_items": worn_items,
                "seed": _run_image_seed(state),
                "identity": identity,
                "partner_identity": partner_identity,
                "background": background,
                "partner_tags": partner_tags,
            }
            if unread_scene is not None:
                # タグと同一性署名は場面を読み取ってから入れる
                plan.update(
                    prompt=None,
                    identity=None,
                    partner_identity=None,
                    partner_tags="",
                    scene=unread_scene,
                )
                if background is not None:
                    plan["background"] = {**background, "scene_tags": ""}
            await queue.put(("images_pending", plan))
        await queue.put(("portrait_skipped", None))
        await queue.put(("image_skipped", None))

    async def _collect_turn_artifacts(
        self,
        queue: asyncio.Queue[tuple[str, Any]],
        run_id: str,
        artifacts: _TurnArtifacts,
        resolution_task: asyncio.Task[None],
        visual_task: asyncio.Task[None],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """両プロデューサーの完了までキューを読み、途中経過の画像イベントを配信する。"""
        try:
            while not artifacts.complete:
                kind, payload = await queue.get()
                if kind == "status":
                    yield {"event": "status", "data": payload}
                elif kind == "resolution":
                    artifacts.resolution = payload
                    artifacts.resolution_done = True
                elif kind == "resolution_error":
                    artifacts.failures.append(("clue_check", payload))
                    artifacts.resolution_done = True
                elif kind == "visual":
                    artifacts.visual = payload
                    artifacts.visual_done = True
                elif kind == "visual_state":
                    # 絵の状態を作る生成を呼ばない手番。見た目だけを受け取る
                    artifacts.visual_state = payload
                    artifacts.visual_done = True
                elif kind == "visual_error":
                    artifacts.failures.append(("image_generation", payload))
                    artifacts.visual_done = True
                    artifacts.portrait_done = True
                    artifacts.image_done = True
                elif kind == "portrait":
                    artifacts.portrait_path = payload
                    artifacts.portrait_done = True
                    yield {
                        "event": "portrait_image",
                        "data": {"image_url": self.image_url(run_id, payload)},
                    }
                elif kind == "portrait_error":
                    artifacts.failures.append(("image_generation", payload))
                    artifacts.portrait_done = True
                elif kind == "portrait_skipped":
                    artifacts.portrait_done = True
                elif kind == "background":
                    # romance の現在地・時間帯別背景。攻略対象立ち絵と同様、
                    # 最終の state コミットが古い値で上書きしないよう保持する
                    artifacts.background_path, artifacts.background_cache = payload
                    yield {
                        "event": "background_image",
                        "data": {
                            "image_url": self.image_url(
                                run_id, artifacts.background_path
                            ),
                        },
                    }
                elif kind == "partner_portrait":
                    # romance の攻略対象立ち絵(非合成モードのみ)。
                    # 最終の state コミットが古いパスで上書きしないよう保持する
                    artifacts.partner_sprite_path = payload
                    artifacts.partner_portrait_status = PARTNER_PORTRAIT_GENERATED
                    yield {
                        "event": "partner_image",
                        "data": {"image_url": self.image_url(run_id, payload)},
                    }
                elif kind == "partner_skipped":
                    # 攻略対象の立ち絵を据え置いた理由。表示用の記録だけで、
                    # 終了判定のフラグには関与しない
                    artifacts.partner_portrait_status = str(payload)
                elif kind == "image":
                    artifacts.image_path = payload
                    artifacts.image_done = True
                elif kind == "image_error":
                    artifacts.failures.append(("image_generation", payload))
                    artifacts.image_done = True
                elif kind == "image_skipped":
                    artifacts.image_done = True
                elif kind == "images_pending":
                    artifacts.pending_images = payload
                    yield {
                        "event": "images_pending",
                        "data": {"steps": list(payload.get("steps") or [])},
                    }
        finally:
            await asyncio.gather(resolution_task, visual_task, return_exceptions=True)

    def _apply_turn_state(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        contexts: _TurnContexts,
        artifacts: _TurnArtifacts,
        *,
        narrative: str,
        epilogue: bool,
        generate_clues: bool,
    ) -> _TurnStateResult:
        """成果物を検証・補完し、state と run（max_turns / status）へ反映する。"""
        input_kind = contexts.input_kind
        template = contexts.template
        template_resolution = contexts.template_resolution
        romance_sim = contexts.romance_sim
        romance_resolution = contexts.romance_resolution
        turn_number = run.turn_count + 1

        resolution = artifacts.resolution
        if resolution is None:
            logger.warning(
                "Adventure resolution missing after producers: run_id=%s "
                "turn=%s failures=%s fallback=default_director_choices",
                run.id,
                turn_number,
                artifacts.failure_summary(),
            )
            # romance では基底クラスに落とすと apply_romance_outcome が
            # affection_delta / money_* を読めず、好感度が黙って据え置きになる
            fallback_model: type[AdventureResolutionOutput] = (
                AdventureRomanceResolutionOutput
                if romance_sim is not None
                else AdventureResolutionOutput
            )
            fallback_payload: dict[str, Any] = {
                "choices": _default_director_choices(run.language)
            }
            if (
                romance_sim is not None
                and str((romance_resolution or {}).get("kind") or "") == "talk"
            ):
                # 「友好的な働きかけは最低 +1」のガイダンスに合わせ、
                # 生成失敗をプレイヤーへの減点にしない
                fallback_payload["affection_delta"] = ROMANCE_TALK_FALLBACK_DELTA
            resolution = fallback_model.model_validate(
                fallback_payload,
                context={
                    "fallback_choices": _default_director_choices(run.language),
                    "language": run.language,
                },
            )
        visual_output = artifacts.visual
        if visual_output is not None:
            visual_state = visual_output.visual_state
        elif artifacts.visual_state is not None:
            visual_state = artifacts.visual_state
        else:
            visual_state = self._fallback_visual_state(
                state.get("visual_state", {}), contexts.appearance_lock
            )
        if visual_output is None and artifacts.visual_state is None:
            logger.warning(
                "Adventure visual missing after producers: run_id=%s turn=%s "
                "fallback=previous_visual_state failures=%s",
                run.id,
                turn_number,
                artifacts.failure_summary(),
            )

        if not generate_clues:
            # プロンプト指示に従わない出力への保険。作品シナリオの決定論的な
            # 手掛かりは後段の _enforce_template_output が別途追加するため無傷
            resolution.discovered_clues = []

        # 着替え(衣装差分の切替)。判定が返したキーを登録 ID へ写す。
        # 候補外・欠落は None で据え置き
        partner_avatar_id = _resolve_outfit_choice(
            resolution.partner_outfit, contexts.outfit_options
        )
        output = AdventureDirectorOutput(
            narrative=narrative,
            choices=resolution.choices,
            discovered_clues=resolution.discovered_clues,
            completed_milestones=resolution.completed_milestones,
            visual_state=visual_state,
            ending_status=resolution.ending_status,
            ending_title=resolution.ending_title,
            ending_summary=resolution.ending_summary,
            bgm=resolution.bgm,
            bgm_reason=resolution.bgm_reason,
            partner_expression=resolution.partner_expression,
            partner_gesture=resolution.partner_gesture,
        )
        if (
            contexts.inventory_enabled
            and romance_resolution is not None
            and any(
                event.get("type") == "boundary_violation"
                for event in resolution.world_events
            )
        ):
            # 境界侵害を申告した手番は好感度を必ず下げる(会話採点の幅は従来どおり)
            resolution.affection_delta = min(
                int(getattr(resolution, "affection_delta", 0) or 0),
                -BOUNDARY_AFFECTION_FLOOR,
            )
        if romance_resolution is not None:
            sim_before = state.get("sim")
            previous_partner_appearance = (
                str(sim_before.get("partner_appearance") or "")
                if isinstance(sim_before, dict)
                else ""
            )
            # sim を更新し、milestone と ending_status を Python 算出値で上書き
            apply_romance_outcome(state, output, romance_resolution, resolution)
            # 攻略対象の外見は、実際にその手番を描いた visual 出力を優先する。
            # resolution は visual を見ない別呼び出しで、入れ替わりの宣言でも
            # 元の外見を restate してくることがあり、上書きされると次の手番で
            # 相手が元の姿へ戻ってしまう
            if contexts.appearance_update_allowed and visual_output is not None:
                self._apply_partner_appearance_lock(state, visual_output)
            if contexts.appearance_update_allowed:
                # 相手不在の手番に updated_partner_appearance で変わった外見にも
                # 署名を追従させる(visual 由来の更新は同じ値になる)
                self._sync_partner_identity_tags(
                    state, previous_appearance=previous_partner_appearance
                )
            # 専用ボタンと重複する選択肢は選んでも機械処理が走らず空振りする。
            # プロンプトの禁止指示に LLM が従わないため、ここで確実に落とす
            output.choices = [
                AdventureChoice.model_validate(item)
                for item in strip_duplicate_action_choices(
                    [
                        {"id": choice.id, "label": choice.label}
                        for choice in output.choices
                    ],
                    romance_sim or {},
                    run.language,
                )
            ]
        if template:
            self._enforce_template_output(
                template,
                state,
                output,
                template_resolution,
                run.language,
                apply_visual=False,
                apply_narrative_suffix=False,
            )
        if (
            contexts.previous_choice_key
            and _choice_label_key(output.choices) == contexts.previous_choice_key
        ):
            # テンプレート作者 choices など据え置きが正しい場面もあるため
            # 警告に留める。頻発するならプロンプト側の焼き直しを疑う
            logger.warning(
                "Adventure choices unchanged from previous turn: run_id=%s "
                "turn=%s preset=%s input_kind=%s labels=%s",
                run.id,
                turn_number,
                run.preset,
                input_kind,
                _choices_preview([choice.model_dump() for choice in output.choices]),
            )
        # 持ち物: 判定が返した World Event を検証して適用し、現実改変ターンは
        # reality_patch も反映、パネル由来の確定行動(着脱・破棄)は最後に適用する。
        # state_override 経由で state_delta にも載る。空でも毎手番書き、
        # 前手番の記録が残らないようにする
        if contexts.inventory_enabled:
            world_events_applied: list[dict[str, Any]] = []
            world_events_applied.extend(
                apply_world_events(
                    state,
                    resolution.world_events,
                    turn_number=turn_number,
                    input_kind=input_kind,
                )
            )
            if input_kind == "reality_alter":
                world_events_applied.extend(
                    apply_reality_patch(
                        state, resolution.reality_patch, turn_number=turn_number
                    )
                )
            world_events_applied.extend(
                apply_item_resolution(
                    state, contexts.item_resolution, turn_number=turn_number
                )
            )
            state["world_events_applied"] = world_events_applied
        else:
            state.pop("world_events_applied", None)
        # 改変の代償。宣言手番の解決申告は無視する(改変で代償は消せない)。
        # 空でも毎手番書き、前手番の記録が残らないようにする
        if contexts.reality_cost_enabled:
            costs_applied: list[dict[str, Any]] = []
            if contexts.reality_cost_source is None and input_kind != "reality_alter":
                costs_applied.extend(
                    applied_entry("resolved", cost)
                    for cost in resolve_reality_costs(
                        state,
                        resolution.resolved_reality_cost_ids,
                        turn_number=turn_number,
                    )
                )
            if contexts.reality_cost_source is not None:
                created = add_reality_cost(
                    state,
                    resolution.reality_cost,
                    turn_number=turn_number,
                    source_rule=contexts.reality_cost_source,
                    romance=romance_sim is not None,
                )
                if created is not None:
                    costs_applied.append(applied_entry("created", created))
                elif resolution.reality_cost is None:
                    logger.warning(
                        "Adventure reality cost missing on alteration turn: "
                        "run_id=%s turn=%s",
                        run.id,
                        turn_number,
                    )
            state["reality_costs_applied"] = costs_applied
        else:
            state.pop("reality_costs_applied", None)
        # 現実改変宣言によるタイムリミット変更。_merge_output の手数切れ
        # 判定より前に run.max_turns(romance は sim["total_days"] も)へ反映する
        _apply_time_limit_alteration(
            run,
            state,
            resolution,
            input_kind=input_kind,
            turn_number=turn_number,
            epilogue=epilogue,
        )
        if partner_avatar_id and partner_avatar_id != _companion_avatar_id(run, state):
            # state_override 経由で state_delta にも載り、_serialize_turn が
            # companion_avatar_id / url として配信する
            state["companion_avatar_id"] = partner_avatar_id
        next_state, next_status, _, _ = self._merge_output(
            run, output, turn_number, state_override=state, epilogue=epilogue
        )
        if not epilogue:
            # 未解決の代償を残した成功は部分成功に留める。全マイルストーン達成による
            # 成功(_merge_output)と romance の Python 判定の両方に掛けるため、ここで行う。
            # エピローグの逆転成功は対象外(結末が確定済みのため)
            next_status, blocking_costs = gate_ending_status(next_state, next_status)
            if blocking_costs:
                note = gated_ending_note(blocking_costs, run.language)
                summary = str(next_state.get("ending_summary") or "").strip()
                next_state["ending_summary"] = (
                    f"{summary}\n\n{note}" if summary else note
                )
                # 成功を前提に書かれた題を使わず、部分成功の既定題にする
                output.ending_title = None
        # 立ち絵(主人公または攻略対象)を描いた手番はタグを更新する。対面会話モードは
        # 主人公立ち絵を常に省くため、主人公側だけを条件にすると開幕値のまま凍り、
        # 「場面に変化なし」判定・visual LLM の previous_image_tags・↻ の再描画タグが
        # すべて開幕基準になる
        if visual_output is not None and (
            artifacts.portrait_path is not None
            or artifacts.partner_sprite_path is not None
        ):
            next_state["last_image_prompt"] = _image_prompt_payload(visual_output)
        # このターンで生成した攻略対象立ち絵を state と state_delta に反映する。
        # 生成ヘルパのDB保存はこの後の全stateコミットで上書きされるため必須
        if artifacts.partner_sprite_path is not None:
            next_state["partner_portrait_path"] = stored_image_path(
                artifacts.partner_sprite_path
            )
        if romance_sim is not None:
            # state_delta は全 state なので、書かないと前手番の値が残る。
            # None は「記録なし」として FE が理由未記録の文言に倒す
            next_state["partner_portrait_status"] = artifacts.partner_portrait_status
        # 背景キャッシュも同じ理由で state へ書き戻す
        if artifacts.background_cache is not None:
            next_state["background_cache"] = artifacts.background_cache
        if artifacts.background_path is not None:
            next_state["background_image_path"] = stored_image_path(
                artifacts.background_path
            )
        # NovelAI で描く操作を待つ絵。前の手番の残りは持ち越さない
        next_state["pending_images"] = artifacts.pending_images

        # 絵の工程の失敗だけを「失敗」にする。判定の読み取り失敗(clue_check)は絵とは
        # 別で、描く操作を待つ手番ではまだ絵を描いていない
        image_failed = any(
            phase == "image_generation" for phase, _ in artifacts.failures
        )
        if artifacts.image_path is not None:
            turn_image_path = stored_image_path(artifacts.image_path)
            image_status = "completed"
        else:
            turn_image_path = run.current_image_path
            image_status = "failed" if image_failed else "not_requested"

        if artifacts.portrait_path is not None:
            turn_portrait_path = stored_image_path(artifacts.portrait_path)
            portrait_status = "completed"
        else:
            turn_portrait_path = getattr(run, "portrait_image_path", None)
            portrait_status = "failed" if image_failed else "not_requested"

        # run へ書く status とエンディング文言を確定する。
        # エピローグの continue ターンでは確定済みリザルトを上書きしない
        if epilogue and next_status == "continue":
            resolved_status = run.status
            resolved_ending_title = run.ending_title
            resolved_ending_summary = run.ending_summary
        else:
            resolved_status = "active" if next_status == "continue" else next_status
            resolved_ending_title = output.ending_title or (
                next_state.get("ending_summary")
                and _default_ending_title(run.preset, next_status)
            )
            resolved_ending_summary = next_state.get("ending_summary")
            if next_status != "continue":
                # 巻き戻し時に当時の run.status を復元できるよう、終了(と
                # エピローグ中の逆転)ターンの state に記録する。
                # フルスナップショットの伝播で以降のターンへ引き継がれる
                next_state["final_status"] = next_status
                next_state["final_ending_title"] = resolved_ending_title

        return _TurnStateResult(
            output=output,
            next_state=next_state,
            next_status=next_status,
            turn_number=turn_number,
            resolved_status=resolved_status,
            resolved_ending_title=resolved_ending_title,
            resolved_ending_summary=resolved_ending_summary,
            turn_image_path=turn_image_path,
            image_status=image_status,
            turn_portrait_path=turn_portrait_path,
            portrait_status=portrait_status,
        )

    async def _persist_turn(
        self,
        run: AdventureRun,
        *,
        client_turn_id: str,
        user_input: str,
        input_kind: str,
        result: _TurnStateResult,
    ) -> AdventureTurn:
        """AdventureTurn を作成し、run の state / status と一緒にコミットする。"""
        turn = AdventureTurn(
            id=str(uuid.uuid4()),
            run_id=run.id,
            client_turn_id=client_turn_id,
            turn_number=result.turn_number,
            user_input=user_input,
            input_kind=input_kind,
            narrative=result.output.narrative,
            choices_json=json.dumps(
                [choice.model_dump() for choice in result.output.choices],
                ensure_ascii=False,
            ),
            state_delta_json=json.dumps(result.next_state, ensure_ascii=False),
            image_path=result.turn_image_path,
            image_status=result.image_status,
            portrait_image_path=result.turn_portrait_path,
            portrait_status=result.portrait_status,
        )
        async with async_session_factory() as db:
            persisted = await db.get(AdventureRun, run.id)
            if persisted is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted.state_json = json.dumps(result.next_state, ensure_ascii=False)
            persisted.turn_count = result.turn_number
            # 現実改変でタイムリミットが変わったターンを含めて常に同期する
            persisted.max_turns = run.max_turns
            persisted.status = result.resolved_status
            persisted.ending_title = result.resolved_ending_title
            persisted.ending_summary = result.resolved_ending_summary
            persisted.updated_at = datetime.now()
            db.add(turn)
            await db.commit()
            await db.refresh(turn)
        return turn

    def _turn_result_payload(
        self, run: AdventureRun, turn: AdventureTurn, result: _TurnStateResult
    ) -> dict[str, Any]:
        """`turn` イベントで配信する手番の要約を作る。"""
        payload = self._serialize_turn(turn, language=run.language)
        payload["run_status"] = result.resolved_status
        payload["remaining_turns"] = max(0, run.max_turns - result.turn_number)
        payload["clues"] = result.next_state.get("clues", [])
        payload["completed_milestones"] = result.next_state.get(
            "completed_milestones", []
        )
        payload["visual_state"] = _sanitize_visual_state(
            result.next_state.get("visual_state")
        )
        payload["ending_title"] = result.resolved_ending_title or _default_ending_title(
            run.preset, result.next_status
        )
        payload["ending_summary"] = result.resolved_ending_summary
        # romance の sim / partner_note は _serialize_turn が
        # state_delta_json から復元して載せる
        return payload

    def _apply_appearance_lock(
        self,
        state: dict[str, Any],
        visual_state: AdventureVisualState,
        *,
        allow_update: bool = False,
    ) -> None:
        template_state = state.get("template_state", {})
        transformed = bool(
            isinstance(template_state, dict) and template_state.get("transformed")
        )
        if allow_update:
            # reality_alter ターン限定: 宣言を織り込んでLLMが更新した外見を
            # 新しいロックとして採用する。以後のターンはこの外見で固定される。
            # 空の出力は採用せず、従来のロック適用へフォールスルーする
            new_appearance = str(visual_state.appearance or "").strip()
            if new_appearance:
                state["appearance_lock"] = new_appearance
                return
        appearance_lock = state.get("appearance_lock")
        if (
            not transformed
            and isinstance(appearance_lock, str)
            and appearance_lock.strip()
        ):
            visual_state.appearance = appearance_lock

    def _build_turn_contexts(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        *,
        user_input: str,
        input_kind: str,
        gift_id: str | None,
        epilogue: bool,
        outfit_options: list[dict[str, Any]] | None = None,
        item_action: dict[str, Any] | None = None,
        recent_talk: list[dict[str, Any]] | None = None,
    ) -> _TurnContexts:
        """1手番のLLMへ渡す文脈を組み立てる。

        state を破壊的に更新する(宣言ルールの追記・未反映付与の取り出し)ため、
        プレビュー用途では state のコピーを渡すこと。
        資金不足などはここで AdventureError を送出し、手番を消費させない。
        """
        narration_voice, narration_pronoun = _narration_from_state(state)
        # 宣言はこの手番から有効にする
        declared_rule = _detect_reality_declaration(user_input)
        if declared_rule:
            _append_reality_rule(state, declared_rule)
            input_kind = "reality_alter"
        # 手番を使わず付与されたルールも、この手番で初めて世界へ反映させる
        declared_this_turn = _take_established_reality_rules(state, declared_rule)
        reality_rules = list(state.get("reality_rules", []))
        # 進行型ルール(毎ターン徐々に変化する宣言)が残っている間は、宣言ターン
        # 以外でも毎ターン外見が進むため、外見ロックの更新を許し続ける
        progressive_rules = _progressive_reality_rules(reality_rules)
        # 外見ロックの更新は「外見が変わり得る手番」だけに許す。手番を使わない
        # 付与でも、その手番の visual 出力を新しいロックとして採用する
        # 絵の状態を作らなかった手番(本文と判定を 1 回で生成)で外見が変わり、その場面を
        # まだ読み取っていない間は、同一性署名が古いままなので作り直しを許し続ける
        unread_scene = _unread_scene(state.get("pending_images"))
        appearance_update_allowed = (
            input_kind == "reality_alter"
            or declared_this_turn is not None
            or bool(progressive_rules)
            or bool(unread_scene and unread_scene.get("appearance_update_allowed"))
        )
        template = SCENARIO_TEMPLATES.get(str(state.get("scenario_template_id")))
        template_resolution = self._resolve_template_action(template, state, user_input)
        scenario_guidance = _preset_guidance(
            run.preset, player_persona=bool(state.get("player_persona"))
        )
        if template:
            scenario_guidance = f"{scenario_guidance} {template['guidance']}"
        if epilogue:
            scenario_guidance = f"{scenario_guidance} {EPILOGUE_GUIDANCE}"
        # romance はターンの機械的結果(金銭・採点・告白成否)を先に確定する。
        # 資金不足などはターン未消費のままエラーで弾く
        romance_sim = (
            state.get("sim")
            if run.preset == "romance" and isinstance(state.get("sim"), dict)
            else None
        )
        romance_resolution: dict[str, Any] | None = None
        if romance_sim is not None:
            try:
                romance_resolution = resolve_romance_action(
                    romance_sim,
                    user_input=user_input,
                    input_kind=input_kind,
                    gift_id=gift_id,
                    turn_number=run.turn_count + 1,
                    total_turns=run.max_turns,
                )
            except RomanceActionError as error:
                raise AdventureError(error.code, str(error)) from error
        previous_turns = [
            {"user_input": item.user_input, "narrative": item.narrative}
            for item in sorted(run.turns, key=lambda item: item.turn_number)
        ]
        appearance_lock = str(
            state.get("appearance_lock")
            or state.get("visual_state", {}).get("appearance")
            or "Preserve the source image appearance"
        )
        turn_context: dict[str, Any] = {
            "task": "Resolve the player's next action.",
            "preset": run.preset,
            "scenario_guidance": scenario_guidance,
            "authored_template_resolution": template_resolution,
            "objective": run.objective,
            "max_turns": run.max_turns,
            "next_turn": run.turn_count + 1,
            "state": _lean_state_for_llm(state),
            "recent_turns": previous_turns[-7:],
            "player_input": user_input,
            "previous_choices": _previous_choice_labels(state),
            "reality_rules": reality_rules,
            "reality_rule_declared_this_turn": declared_this_turn,
            "progressive_reality_rules": progressive_rules,
            "required_visual_appearance": appearance_lock,
            # resolution プロンプトの current_bgm ルールが名前参照する
            "current_bgm": state.get("bgm") or get_bgm_default(),
        }
        script_names: tuple[str, str] | None = None
        if romance_resolution is not None:
            turn_context["romance_resolution"] = romance_resolution
        if romance_sim is not None:
            # キャラチャット(adventure 種)で交わした会話のうち、直前の手番以降の分を
            # 文脈として渡す(呼び出し側が character_chat_service から読んで渡す)
            if recent_talk:
                turn_context["recent_talk"] = recent_talk
            if state.get("companion_mode"):
                script_names = romance_script_names(romance_sim, run.language)
                turn_context["companion_mode"] = True
                if outfit_options:
                    # 着替え先の候補。物語生成と判定の両方が同じ一覧を見る
                    turn_context["partner_wardrobe"] = _wardrobe_context(outfit_options)
                if romance_resolution is not None:
                    # 対面会話モードには昼夜の枠が無い。判定結果は残し、
                    # 時間帯のキーだけを LLM から隠す
                    turn_context["romance_resolution"] = {
                        key: value
                        for key, value in romance_resolution.items()
                        if key not in _COMPANION_HIDDEN_RESOLUTION_KEYS
                    }
        if epilogue:
            turn_context["epilogue"] = True
        # 持ち物システム。所持品・NPC 状態は上限付きの整形版を別キーで渡す。
        # パネル由来の行動は成立しなければここで弾き、手番を消費させない
        enabled = inventory_enabled(state)
        item_resolution: dict[str, Any] | None = None
        if input_kind == "item_action":
            if not enabled:
                raise AdventureError("inventory_disabled", "持ち物システムが無効です")
            try:
                item_resolution = resolve_item_action(state, item_action, run.language)
            except InventoryActionError as error:
                raise AdventureError(error.code, str(error)) from error
        if enabled:
            turn_context["inventory"] = lean_inventory_for_llm(state)
            turn_context["npc_states"] = npc_states_for_llm(state)
            if item_action:
                turn_context["item_action"] = item_action
            if item_resolution is not None:
                turn_context["item_resolution"] = item_resolution
        # 改変の代償。未解決分を毎手番渡し、改変が確定した手番は新たな代償を求める。
        # エピローグでは結末が確定済みのため発生させない
        cost_enabled = reality_cost_enabled(state)
        reality_cost_source: str | None = None
        if cost_enabled:
            turn_context["active_reality_costs"] = reality_costs_for_llm(state)
            if not epilogue and (
                input_kind == "reality_alter" or declared_this_turn is not None
            ):
                reality_cost_source = declared_this_turn or user_input
                turn_context["reality_cost_due"] = True
        visual_turn_context = {
            **turn_context,
            "authored_visual_style": _template_visual_style(template),
            "authored_scene_tags": _authored_scene_tags(template=template, state=state),
            # 着用中の持ち物(この手番の確定行動を仮適用した後の状態)
            "worn_inventory_items": worn_inventory_items(state, pending=item_resolution)
            if enabled
            else None,
        }
        return _TurnContexts(
            turn_context=turn_context,
            visual_turn_context=visual_turn_context,
            input_kind=input_kind,
            narration_voice=narration_voice,
            narration_pronoun=narration_pronoun,
            speech_rule=_turn_style_rules(state),
            appearance_update_allowed=appearance_update_allowed,
            template=template,
            template_resolution=template_resolution,
            romance_sim=romance_sim,
            romance_resolution=romance_resolution,
            appearance_lock=appearance_lock,
            previous_choice_key=_choice_label_key(state.get("choices")),
            script_names=script_names,
            outfit_options=list(outfit_options or []) if script_names else [],
            inventory_enabled=enabled,
            item_resolution=item_resolution,
            reality_cost_enabled=cost_enabled,
            reality_cost_source=reality_cost_source,
            identity_tags=str(state.get("identity_tags") or ""),
            partner_identity_tags=str(state.get("partner_identity_tags") or "")
            if romance_sim is not None
            else "",
        )

    def _complete_current_age_signatures(
        self, state: dict[str, Any], image_prompt: dict[str, Any]
    ) -> None:
        """通常時と旧 run の署名に、現在の外見で明示された年齢・身体比率を補う。"""
        visual = image_prompt.get("visual_state") or state.get("visual_state") or {}
        identity = complete_age_signature(
            str(state.get("identity_tags") or ""),
            str(state.get("appearance_lock") or ""),
            str(visual.get("appearance") or ""),
            str(image_prompt.get("identity_tags") or ""),
            str(image_prompt.get("player_tags") or ""),
        )
        if identity:
            state["identity_tags"] = identity
        sim = state.get("sim")
        if not isinstance(sim, dict):
            return
        _entry, partner_tags = _romance_partner_visual_entry(
            list(visual.get("main_characters") or []),
            [str(tag) for tag in (image_prompt.get("npc_tags") or [])],
            str(sim.get("partner_name") or ""),
        )
        partner_identity = complete_age_signature(
            str(state.get("partner_identity_tags") or ""),
            str(sim.get("partner_appearance") or ""),
            partner_tags,
        )
        if partner_identity:
            state["partner_identity_tags"] = partner_identity

    def _refresh_identity_tags(
        self,
        state: dict[str, Any],
        visual: AdventureVisualOutput,
        *,
        template: dict[str, Any] | None,
        template_resolution: dict[str, Any],
    ) -> None:
        """外見が変わり得る手番に、主人公の同一性タグ署名をこの手番の出力から作り直す。

        古い署名は補完にも使わない(現実改変・変身を必ず通すため)。player_tags を
        最優先にするのは、LLM が identity_tags に旧署名を写しながら player_tags
        だけ新しい体を書く失敗が既知のため。作品シナリオの変身イベントでは
        テンプレートの appearance_transform を安全網として掛ける。空出力は据え置き。
        """
        candidate = compose_signature(
            age_identity_tags(visual.player_tags),
            age_identity_tags(visual.visual_state.appearance),
            visual.player_tags,
            visual.identity_tags,
            visual.visual_state.appearance,
        )
        if template and template_resolution.get("event") == "perfect_score":
            transform = self._template_event_config(template, template_resolution).get(
                "appearance_transform"
            )
            if isinstance(transform, dict):
                candidate = signature_from_tags(
                    _transform_appearance(
                        candidate or str(state.get("identity_tags") or ""),
                        transform,
                    )
                )
        if candidate:
            state["identity_tags"] = candidate

    def _refresh_partner_identity_tags(
        self,
        state: dict[str, Any],
        visual: AdventureVisualOutput,
        romance_sim: dict[str, Any],
    ) -> None:
        """外見が変わり得る手番に、攻略対象の署名をこの手番の npc_tags から作り直す。

        相手が場面に居ない・タグを取れない手番は据え置く。
        """
        entry, partner_tags = _romance_partner_visual_entry(
            list(visual.visual_state.main_characters),
            list(visual.npc_tags),
            str(romance_sim.get("partner_name") or ""),
        )
        candidate = (
            compose_signature(
                identity_tags_only(partner_tags),
                age_identity_tags(str((entry or {}).get("description") or "")),
            )
            if entry is not None
            else ""
        )
        if candidate:
            state["partner_identity_tags"] = candidate

    def _sync_partner_identity_tags(
        self, state: dict[str, Any], *, previous_appearance: str
    ) -> None:
        """コミット時に sim["partner_appearance"] の変化へ攻略対象の署名を追従させる。

        visual 出力から書き戻した場合は producer 側の更新と同じ値になり、相手が
        不在で resolution の updated_partner_appearance だけが変わった場合を拾う。
        外見が変わっていなければ触らない(npc_tags 由来の詳しい署名を残す)。
        """
        sim = state.get("sim")
        if not isinstance(sim, dict):
            return
        current = str(sim.get("partner_appearance") or "")
        if _normalized_appearance(current) == _normalized_appearance(
            previous_appearance
        ):
            return
        candidate = signature_from_tags(identity_tags_only(current))
        if candidate:
            state["partner_identity_tags"] = candidate

    def _adopt_user_edited_identity(
        self,
        state: dict[str, Any],
        prompt_override: AdventureImagePromptOutput,
        *,
        identity: str,
        partner_identity: str,
    ) -> tuple[str, str]:
        """画像プロンプトモーダルで手編集された同一性タグを新しい署名として採用する。

        未編集の再生成は last_image_prompt(raw)と同じタグを送ってくるため、
        同一性部分が raw と異なるときだけユーザーの編集とみなす(服装だけの編集で
        LLM 由来のずれを署名に取り込まないため)。採用した署名は state に書き、
        呼び出し側が last_image_prompt と一緒に永続化する。
        """
        last_prompt = state.get("last_image_prompt")
        stored = last_prompt if isinstance(last_prompt, dict) else {}
        edited = signature_from_tags(prompt_override.player_tags)
        stored_identity = signature_from_tags(str(stored.get("player_tags") or ""))
        if edited and _normalized_appearance(edited) != _normalized_appearance(
            stored_identity
        ):
            identity = edited
            state["identity_tags"] = edited
        sim_state = state.get("sim")
        if isinstance(sim_state, dict):
            index = _romance_partner_member_index(
                list(state.get("visual_state", {}).get("main_characters") or []),
                str(sim_state.get("partner_name") or ""),
            )
            stored_npc = [str(tag) for tag in (stored.get("npc_tags") or [])]
            if index is not None and index < len(prompt_override.npc_tags):
                edited_partner = signature_from_tags(
                    identity_tags_only(prompt_override.npc_tags[index])
                )
                stored_partner = signature_from_tags(
                    identity_tags_only(
                        stored_npc[index] if index < len(stored_npc) else ""
                    )
                )
                if edited_partner and _normalized_appearance(
                    edited_partner
                ) != _normalized_appearance(stored_partner):
                    partner_identity = edited_partner
                    state["partner_identity_tags"] = edited_partner
        return identity, partner_identity

    async def _persist_opening_identity(
        self,
        run_id: str,
        state: dict[str, Any],
        image_prompt: AdventureImagePromptOutput,
    ) -> None:
        """開幕コンバータの出力から同一性タグ署名を確定し、各 step より前に永続化する。

        立ち絵・合成の各 step は DB から state を読み直すため、ここで書いておく。
        開幕だけ identity_tags を優先し、欠けたカテゴリは player_tags で補う。
        空出力なら開始素材由来の署名(_build_initial_state)を残す。
        """
        opening_identity = compose_signature(
            age_identity_tags(str(state.get("identity_tags") or "")),
            age_identity_tags(str(state.get("appearance_lock") or "")),
            image_prompt.identity_tags,
            image_prompt.player_tags,
        )
        partner_identity = ""
        sim_state = state.get("sim")
        if isinstance(sim_state, dict):
            _entry, partner_tags = _romance_partner_visual_entry(
                list(state.get("visual_state", {}).get("main_characters") or []),
                list(image_prompt.npc_tags),
                str(sim_state.get("partner_name") or ""),
            )
            partner_identity = compose_signature(
                age_identity_tags(str(state.get("partner_identity_tags") or "")),
                age_identity_tags(str(sim_state.get("partner_appearance") or "")),
                identity_tags_only(partner_tags),
            )
        if not opening_identity and not partner_identity:
            return
        if opening_identity:
            state["identity_tags"] = opening_identity
        if partner_identity:
            state["partner_identity_tags"] = partner_identity
        async with self._persist_locks[run_id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run_id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_state = _json_load(persisted_run.state_json, {})
            if opening_identity:
                persisted_state["identity_tags"] = opening_identity
            if partner_identity:
                persisted_state["partner_identity_tags"] = partner_identity
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            await db.commit()

    def _apply_partner_appearance_lock(
        self, state: dict[str, Any], visual_output: AdventureVisualOutput
    ) -> None:
        """現実改変ターンで攻略対象の外見を visual 出力から書き戻す。

        主人公の _apply_appearance_lock と対称の処理。resolution の
        updated_partner_appearance は宣言を取りこぼすことがあるため、その手番の
        絵をすでに正しく描いている visual 出力を安全網として採用する。
        攻略対象がその手番の場面に居ない、タグが取れない、服装しか無いといった
        場合はすべて no-op で、既存の外見を消さない。
        """
        sim = state.get("sim")
        if not isinstance(sim, dict):
            return
        _entry, partner_tags = _romance_partner_visual_entry(
            list(visual_output.visual_state.main_characters),
            list(visual_output.npc_tags),
            str(sim.get("partner_name") or ""),
        )
        identity = _identity_tags_only(partner_tags)
        if identity:
            sim["partner_appearance"] = identity

    def _fallback_visual_state(
        self, previous_visual: dict[str, Any], appearance_lock: str
    ) -> AdventureVisualState:
        try:
            return AdventureVisualState.model_validate(
                previous_visual, context={"fallback_appearance": appearance_lock}
            )
        except ValidationError as error:
            raise AdventureError(
                "invalid_image_prompt", "場面の見た目を解析できませんでした"
            ) from error

    @aux_text_generation
    async def _generate_image_prompt_output(
        self,
        visual_state: dict[str, Any],
        text_model: str,
        *,
        authored_scene_tags: str = "",
        respect_clothing_layers: bool = False,
        required_identity_tags: str = "",
    ) -> AdventureImagePromptOutput:
        system_prompt = """Convert a visual_state into NovelAI image tags.
Return one JSON object only: {"scene_tags":"...","player_tags":"...","npc_tags":["..."],"identity_tags":"..."}.
All values must be concise English comma-separated tags. scene_tags contains only environment, camera, composition, lighting, and the observable interaction; it must not contain any character's gender, body, face, hair, or clothing. player_tags describes only the player from visual_state.appearance and visual_state.clothing. The player is always the primary subject in the center foreground. visual_state.clothing is authoritative and must never be replaced with an NPC outfit. main_characters contains NPCs, not the player. npc_tags must contain one entry per important NPC in the same order, describing only that NPC; every NPC is a secondary subject placed to the side or behind the player. Never merge player and NPC attributes. Do not add text, UI, split panels, or unstated changes. When authored_scene_tags is provided, reuse those environment tags as the base of scene_tags and only append concrete changes required by visual_state."""
        system_prompt += _IDENTITY_TAGS_CONVERTER_INSTRUCTION
        if respect_clothing_layers:
            system_prompt += _CLOTHING_LAYER_TAG_RULE
        payload = {
            "visual_state": visual_state,
            "authored_scene_tags": authored_scene_tags or None,
            "required_identity_tags": required_identity_tags or None,
        }
        try:
            image_prompt = await generate_validated(
                AdventureImagePromptOutput,
                generate=lambda system, user: _generate_text(
                    system, user, text_model=text_model
                ),
                system_prompt=system_prompt,
                user_prompt=json.dumps(payload, ensure_ascii=False),
                repair_prompt=lambda first_error, source: (
                    "Repair this into valid JSON without adding facts. "
                    f"Fix these validation errors:\n{first_error}\n\n" + source
                ),
            )
        except StructuredOutputError as exc:
            raise AdventureError(
                "invalid_image_prompt",
                "画像プロンプトの生成結果を解釈できませんでした",
            ) from exc
        if authored_scene_tags:
            image_prompt.scene_tags = _merge_scene_tags(
                authored_scene_tags, image_prompt.scene_tags
            )
        return image_prompt

    async def generate_image(
        self,
        run_id: str,
        turn_id: str | None = None,
        *,
        redraw_from_reference: bool = False,
        prompt_override: AdventureImagePromptOutput | None = None,
    ) -> dict[str, Any]:
        tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            image_path, effective_turn_id = await self._generate_image_unlocked(
                run_id,
                turn_id,
                redraw_from_reference=redraw_from_reference,
                prompt_override=prompt_override,
                honor_user_edits=prompt_override is not None,
            )
        result: dict[str, Any] = {
            "image_url": self.image_url(run_id, image_path),
            "turn_id": effective_turn_id,
        }
        if tracker.total_usd > 0:
            result["cost_usd"] = tracker.total_usd
        return result

    async def generate_portrait(
        self,
        run_id: str,
        turn_id: str | None = None,
        *,
        redraw_from_reference: bool = False,
        prompt_override: AdventureImagePromptOutput | None = None,
    ) -> dict[str, Any]:
        """立ち絵だけを作り直す。生成失敗ターンからの復旧導線で使う。"""
        tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            portrait_path, effective_turn_id = await self._generate_portrait_unlocked(
                run_id,
                turn_id,
                redraw_from_reference=redraw_from_reference,
                prompt_override=prompt_override,
                honor_user_edits=prompt_override is not None,
            )
        result: dict[str, Any] = {
            "image_url": self.image_url(run_id, portrait_path),
            "turn_id": effective_turn_id,
        }
        if tracker.total_usd > 0:
            result["cost_usd"] = tracker.total_usd
        return result

    @staticmethod
    def _partner_portrait_tags_from_state(
        state: dict[str, Any], *, npc_tags: list[str] | None = None
    ) -> str:
        """保存済み state から攻略対象の立ち絵タグを組み立てる。romance 以外は空。

        手番中と同じく main_characters の該当エントリと npc_tags を使い、
        取れなければ sim の外見と服装で補う。
        """
        sim_state = state.get("sim")
        if not isinstance(sim_state, dict):
            return ""
        stored_tags = npc_tags
        if stored_tags is None:
            last_prompt = state.get("last_image_prompt")
            stored_tags = (
                [str(tag) for tag in last_prompt.get("npc_tags", [])]
                if isinstance(last_prompt, dict)
                else []
            )
        main_characters = list(
            state.get("visual_state", {}).get("main_characters") or []
        )
        partner_name = str(sim_state.get("partner_name") or "")
        partner_appearance = str(sim_state.get("partner_appearance") or "")
        signature = complete_age_signature(
            str(state.get("partner_identity_tags") or ""), partner_appearance
        )
        tags = _romance_partner_turn_portrait_tags(
            main_characters, stored_tags, partner_name, partner_appearance
        )
        if tags:
            return apply_identity_signature(tags, signature)
        entry, _ = _romance_partner_visual_entry(
            main_characters, stored_tags, partner_name
        )
        clothing = entry["clothing"] if entry else ""
        fallback = ", ".join(part for part in (partner_appearance, clothing) if part)
        return apply_identity_signature(fallback, signature) if fallback else fallback

    async def generate_partner_portrait(self, run_id: str) -> dict[str, Any]:
        """romance の攻略対象の立ち絵だけを作り直す(対面会話モードの↻)。"""
        tracker = begin_cost_tracking()
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            state = _json_load(run.state_json, {})
            _require_opening_started(state)
            partner_tags = self._partner_portrait_tags_from_state(state)
            if not partner_tags:
                raise AdventureError(
                    "partner_not_available",
                    "攻略対象の立ち絵を描く情報がありません",
                )
            partner_path = await self._generate_partner_portrait_unlocked(
                run_id, partner_tags=partner_tags, turn_number=run.turn_count
            )
            # 最新手番のスナップショットにも反映し、フレーム表示と巻き戻しを揃える
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            latest_turn = turns[-1] if turns else None
            effective_turn_id = latest_turn.id if latest_turn is not None else None
            if latest_turn is not None:
                async with (
                    self._persist_locks[run_id],
                    async_session_factory() as db,
                ):
                    persisted_turn = await db.get(AdventureTurn, latest_turn.id)
                    if persisted_turn is not None:
                        delta = _json_load(persisted_turn.state_delta_json, {})
                        delta["partner_portrait_path"] = stored_image_path(partner_path)
                        delta["partner_portrait_status"] = PARTNER_PORTRAIT_GENERATED
                        persisted_turn.state_delta_json = json.dumps(
                            delta, ensure_ascii=False
                        )
                        await db.commit()
        result: dict[str, Any] = {
            "image_url": self.image_url(run_id, partner_path),
            "turn_id": effective_turn_id,
        }
        if tracker.total_usd > 0:
            result["cost_usd"] = tracker.total_usd
        return result

    @staticmethod
    async def _resolve_image_model(
        nsfw_mode: bool, state: dict[str, Any] | None = None
    ) -> str:
        """NovelAI 画像生成モデルを解決する。

        run の state に image_model_override があればそれを最優先し、
        無ければ従来どおりユーザー設定と nsfw_mode から決める。
        """
        override = str((state or {}).get("image_model_override") or "")
        if override in NOVELAI_IMAGE_MODELS:
            return override
        user_settings = await session_store.get_user_settings()
        return resolve_user_image_model(user_settings, nsfw_mode)

    async def _resolve_provider_and_model(
        self, state: dict[str, Any] | None, nsfw_mode: bool
    ) -> tuple[str, str | None]:
        """画像プロバイダーと、NovelAI のときだけ実効画像モデルを返す。"""
        provider = resolve_image_provider()
        if provider != "novelai":
            return provider, None
        return provider, await self._resolve_image_model(nsfw_mode, state)

    @staticmethod
    async def _dispatch_image_generation(
        prompt: str, *, empty_message: str, scenery: bool = False, **kwargs: Any
    ) -> Any:
        """image_service を呼び、料金を集計し、画像が無ければ AdventureError にする。

        scene / 立ち絵 / 相手立ち絵 / 背景の 4 経路で共通。scenery=True は
        NovelAI の背景専用 API（generate_scenery）を使う。
        """
        if scenery:
            result = await image_service.generate_scenery(prompt=prompt, **kwargs)
        else:
            result = await image_service.generate_image(prompt, **kwargs)
        record_cost(getattr(result, "cost_usd", None))
        if not result.images:
            raise AdventureError("image_generation_failed", empty_message)
        return result

    async def _generate_image_unlocked(
        self,
        run_id: str,
        turn_id: str | None = None,
        *,
        redraw_from_reference: bool = False,
        prompt_override: AdventureImagePromptOutput | None = None,
        turn_number: int | None = None,
        source_image_override: bytes | None = None,
        character_reference_image_override: bytes | None = None,
        character_reference_is_fresh: bool = True,
        partner_reference_image_override: bytes | None = None,
        worn_items_override: list[str] | None = None,
        seed_override: int | None = None,
        identity_tags_override: str | None = None,
        partner_identity_override: str | None = None,
        honor_user_edits: bool = False,
    ) -> tuple[Path, str | None]:
        """呼び出し側が既に run ロックを保持している前提で画像を生成する。

        character_reference_is_fresh は、渡された参照画像がこのターンに描き直した
        立ち絵かどうか。立ち絵の毎ターン生成をOFFにしたターンでは前ターンの
        立ち絵を流用するため False になり、衣装変更時の参照強度を弱める。
        """
        run = await self.get_run_orm(run_id)
        _require_opening_started(_json_load(run.state_json, {}))
        effective_turn_number = run.turn_count if turn_number is None else turn_number
        effective_turn_id = turn_id
        if effective_turn_id is None and turn_number is None and run.turn_count > 0:
            async with async_session_factory() as db:
                latest_turn = await db.scalar(
                    select(AdventureTurn)
                    .where(AdventureTurn.run_id == run.id)
                    .order_by(AdventureTurn.turn_number.desc())
                    .limit(1)
                )
                effective_turn_id = latest_turn.id if latest_turn else None
        state = _json_load(run.state_json, {})
        current_path = _stored_image(run.current_image_path)
        initial_path = _stored_image(run.initial_image_path)
        if current_path is None or initial_path is None:
            raise AdventureError(
                "image_not_found", "アドベンチャー画像が見つかりません"
            )
        try:
            (
                image_prompt,
                outfit_changed,
                nsfw_mode,
                use_precise_reference,
                extra_negative,
                raw_image_prompt,
            ) = await self._prepare_image_prompt(
                run,
                state,
                redraw_from_reference=redraw_from_reference,
                prompt_override=prompt_override,
                worn_items_override=worn_items_override,
                turn_number=effective_turn_number,
                identity_tags_override=identity_tags_override,
                partner_identity_override=partner_identity_override,
                honor_user_edits=honor_user_edits,
            )
            player_prompt = enhance_prompt_for_novelai(
                image_prompt.player_tags + _PLAYER_PROMPT_SUFFIX,
                nsfw_mode=nsfw_mode,
            )
            characters = _scene_character_frames(
                image_prompt, player_prompt=player_prompt, nsfw_mode=nsfw_mode
            )
            source_image = (
                source_image_override
                if source_image_override is not None
                else (None if outfit_changed else current_path.read_bytes())
            )
            provider, effective_image_model = await self._resolve_provider_and_model(
                state, nsfw_mode
            )
            character_references = None
            if use_precise_reference and supports_character_references(
                effective_image_model
            ):
                reference_bytes = (
                    character_reference_image_override
                    if character_reference_image_override is not None
                    else initial_path.read_bytes()
                )
                character_references = [
                    _character_reference_entry(
                        reference_bytes,
                        outfit_changed=outfit_changed,
                        has_fresh_portrait=(
                            character_reference_image_override is not None
                            and character_reference_is_fresh
                        ),
                        image_model=effective_image_model,
                    )
                ]
                # romance では攻略対象がシーンに登場するターンに限り、
                # そのターンの立ち絵(無ければ開始素材)を2枚目の参照として追加する
                partner_reference = _romance_partner_scene_reference(
                    state,
                    image_prompt,
                    reference_override=partner_reference_image_override,
                    image_model=effective_image_model,
                )
                if partner_reference is not None:
                    character_references.append(partner_reference)
            scene_prompt = enhance_prompt_for_novelai(
                _compose_scene_base_tags(image_prompt) + _SCENE_PROMPT_SUFFIX,
                nsfw_mode=nsfw_mode,
            )
            scene_empty_message = "画像が生成されませんでした"
            if provider == "novelai":
                result = await self._dispatch_image_generation(
                    scene_prompt,
                    empty_message=scene_empty_message,
                    image_bytes=source_image,
                    provider_override="novelai",
                    # 追加negativeを渡すと provider 側の既定UCが置き換わるため、
                    # 品質系の基本negativeを土台にして結合する
                    negative_prompt=merge_negative_prompt(
                        settings.novelai_negative_prompt, extra_negative or ""
                    ),
                    nsfw_mode=nsfw_mode,
                    character_references=character_references,
                    characters=characters,
                    seed=seed_override,
                    size_override="landscape",
                    novelai_model_override=effective_image_model,
                )
            elif _nanogpt_draws_from_text(provider):
                # 場面と人物のタグを 1 本のプロンプトへまとめて描く(まとめるのは
                # 画像サービス側)
                result = await self._dispatch_image_generation(
                    scene_prompt,
                    empty_message=scene_empty_message,
                    image_bytes=None,
                    provider_override=provider,
                    nsfw_mode=nsfw_mode,
                    characters=characters,
                    seed=seed_override,
                    size_override="landscape",
                )
            else:
                # キャラクター枠を持たないプロバイダーは単一プロンプトへ畳む。
                # OpenRouter は編集元が無いターンで立ち絵/初期画像を編集元に
                # 昇格させて同一性を保ち、ComfyUI は編集元画像が必須
                flat_prompt = _flatten_scene_prompt(
                    scene_prompt,
                    player_prompt,
                    [str(entry["prompt"]) for entry in characters[1:]],
                )
                edit_source = source_image
                reference_bytes = (
                    character_reference_image_override
                    if character_reference_image_override is not None
                    else initial_path.read_bytes()
                )
                if provider == "selfhost":
                    if edit_source is None:
                        edit_source = current_path.read_bytes()
                    # ComfyUIワークフローは参照画像を受けない
                    reference_bytes = None
                elif edit_source is None:
                    edit_source, reference_bytes = reference_bytes, None
                instruction = _scene_edit_instruction(
                    has_background=edit_source is not None,
                    has_reference=reference_bytes is not None,
                )
                result = await self._dispatch_image_generation(
                    instruction + flat_prompt,
                    empty_message=scene_empty_message,
                    image_bytes=edit_source,
                    reference_image_bytes=reference_bytes,
                    provider_override=provider,
                    nsfw_mode=nsfw_mode,
                )
        except AdventureError:
            await self._mark_image_failed(run.id, effective_turn_id)
            raise
        except Exception as error:
            await self._mark_image_failed(run.id, effective_turn_id)
            logger.exception(
                "Adventure image generation failed: run_id=%s turn_id=%s",
                run.id,
                turn_id,
            )
            raise AdventureError(
                "image_generation_failed",
                "場面画像の生成に失敗しました。画像を再生成してください",
            ) from error
        filename = f"turn-{effective_turn_number}-{uuid.uuid4().hex[:8]}.png"
        image_path = self._images_dir / run.id / filename
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(result.images[0])
        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run.id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_run.current_image_path = stored_image_path(image_path)
            persisted_run.updated_at = datetime.now()
            persisted_state = _json_load(persisted_run.state_json, {})
            # 決定論変換後ではなく LLM 出力を保存する（_prepare_image_prompt 参照）
            persisted_state["last_image_prompt"] = _image_prompt_payload(
                raw_image_prompt
            )
            if effective_turn_number == 0:
                persisted_state["opening_image_path"] = stored_image_path(image_path)
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            if effective_turn_id:
                persisted_turn = await db.get(AdventureTurn, effective_turn_id)
                if persisted_turn and persisted_turn.run_id == run.id:
                    persisted_turn.image_path = stored_image_path(image_path)
                    persisted_turn.image_status = "completed"
            await db.commit()
        return image_path, effective_turn_id

    async def _mark_image_failed(self, run_id: str, turn_id: str | None) -> None:
        if not turn_id:
            return
        try:
            async with async_session_factory() as db:
                turn = await db.get(AdventureTurn, turn_id)
                if turn and turn.run_id == run_id:
                    turn.image_status = "failed"
                    await db.commit()
        except Exception:
            logger.exception(
                "Adventure image failure status could not be saved: run_id=%s turn_id=%s",
                run_id,
                turn_id,
            )

    async def _mark_portrait_failed(self, run_id: str, turn_id: str | None) -> None:
        if not turn_id:
            return
        try:
            async with async_session_factory() as db:
                turn = await db.get(AdventureTurn, turn_id)
                if turn and turn.run_id == run_id:
                    turn.portrait_status = "failed"
                    await db.commit()
        except Exception:
            logger.exception(
                "Adventure portrait failure status could not be saved: "
                "run_id=%s turn_id=%s",
                run_id,
                turn_id,
            )

    async def _prepare_image_prompt(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        *,
        redraw_from_reference: bool,
        prompt_override: AdventureImagePromptOutput | None,
        worn_items_override: list[str] | None = None,
        turn_number: int | None = None,
        identity_tags_override: str | None = None,
        partner_identity_override: str | None = None,
        honor_user_edits: bool = False,
    ) -> tuple[
        AdventureImagePromptOutput,
        bool,
        bool,
        bool,
        str | None,
        AdventureImagePromptOutput,
    ]:
        """画像プロンプトと生成条件（服装変化・NSFW・精密参照・追加negative）を算出する。

        ポートレート生成・合成シーン生成の両方から共通で使う準備処理。
        末尾の raw_image_prompt は決定論変換前の LLM 出力。last_image_prompt には
        こちらを保存する。変換後を保存すると、次ターンの previous_image_tags 経由で
        露出状態タグや装備タグが LLM 出力へ再入し、状態変化後も残留するため。
        romance の時間帯タグも同じ理由でここ（複製側）だけに適用する。
        """
        visual_state = state.get("visual_state", {})
        template = SCENARIO_TEMPLATES.get(str(state.get("scenario_template_id") or ""))
        authored_scene_tags = _authored_scene_tags(template=template, state=state)
        respect_clothing_layers = bool(state.get("respect_clothing_layers"))
        # 同一性タグ署名(identity_signature.py)。手番中は DB の state が古いため
        # 呼び出し側の override を優先する
        identity = (
            identity_tags_override
            if identity_tags_override is not None
            else str(state.get("identity_tags") or "")
        )
        sim_state = state.get("sim")
        partner_identity = ""
        if isinstance(sim_state, dict):
            partner_identity = (
                partner_identity_override
                if partner_identity_override is not None
                else str(state.get("partner_identity_tags") or "")
            )
        # 明示 override はこの手番の確定値。DB の古い外見からは補完しない。
        if identity_tags_override is None and not honor_user_edits:
            identity = complete_age_signature(
                identity,
                str(state.get("appearance_lock") or ""),
                str(visual_state.get("appearance") or ""),
            )
        if (
            isinstance(sim_state, dict)
            and partner_identity_override is None
            and not honor_user_edits
        ):
            partner_identity = complete_age_signature(
                partner_identity, str(sim_state.get("partner_appearance") or "")
            )
        if prompt_override is not None:
            raw_image_prompt = prompt_override
            if honor_user_edits:
                # 画像プロンプトモーダルでの手編集は署名より優先し、以後も固定する
                identity, partner_identity = self._adopt_user_edited_identity(
                    state,
                    prompt_override,
                    identity=identity,
                    partner_identity=partner_identity,
                )
            # 呼び出し側の prompt_override を last_image_prompt として保存する経路が
            # あるため、決定論変換は複製に対して行い、元は書き換えない。
            image_prompt = prompt_override.model_copy(deep=True)
            if authored_scene_tags:
                image_prompt.scene_tags = _merge_scene_tags(
                    authored_scene_tags, image_prompt.scene_tags
                )
        else:
            raw_image_prompt = await self._generate_image_prompt_output(
                visual_state,
                run.text_model,
                authored_scene_tags=authored_scene_tags,
                respect_clothing_layers=respect_clothing_layers,
                required_identity_tags=identity,
            )
            image_prompt = raw_image_prompt.model_copy(deep=True)
        # 同一性署名は変換後の複製にだけ先頭注入する(raw は last_image_prompt へ
        # 保存され、次の手番の previous_image_tags になる)。攻略対象は該当する
        # npc 枠だけに付け、他の NPC は書き換えない
        identity = complete_age_signature(
            identity,
            raw_image_prompt.identity_tags,
            image_prompt.player_tags,
        )
        image_prompt.player_tags = apply_identity_signature(
            image_prompt.player_tags, identity
        )
        if partner_identity and isinstance(sim_state, dict):
            override_visual = getattr(prompt_override, "visual_state", None)
            main_characters = (
                list(override_visual.main_characters)
                if override_visual is not None
                else list((visual_state or {}).get("main_characters") or [])
            )
            partner_index = _romance_partner_member_index(
                main_characters, str(sim_state.get("partner_name") or "")
            )
            if partner_index is not None and partner_index < len(image_prompt.npc_tags):
                npc_tags = list(image_prompt.npc_tags)
                npc_tags[partner_index] = apply_identity_signature(
                    npc_tags[partner_index], partner_identity
                )
                image_prompt.npc_tags = npc_tags
        # romance は昼/夜が turn_number から決まる。LLM 任せにすると夜のターンで
        # 真昼の絵が出るため、照明タグを決定論で確定させる
        if getattr(run, "preset", "") == "romance" and turn_number is not None:
            # 開幕(turn 0)は最初の枠(Day1 昼)として扱う
            _, romance_slot = romance_day_slot(max(1, int(turn_number)))
            image_prompt.scene_tags = apply_romance_time_of_day(
                image_prompt.scene_tags, romance_slot
            )
        # 画像生成は state を DB から読み直すため、ターン中は永続化前の古い
        # worn_items を掴む。呼び出し側が確定値を持つ場合はそちらを優先する。
        if worn_items_override is not None:
            worn_items: list[str] = [str(item) for item in worn_items_override]
        else:
            template_state = state.get("template_state") or {}
            worn_items = list(template_state.get("worn_items") or [])
        # 装備採点シナリオでは worn_items が唯一の服装情報。LLM が書いた服装タグは
        # 補正前の visual_state 由来なので落とし、装備タグで置き直す。
        image_prompt.player_tags = _strip_clothing_tags_for_equipment_scenario(
            template, image_prompt.player_tags
        )
        equipment_tags = _equipment_image_tags(
            template, worn_items, respect_clothing_layers=respect_clothing_layers
        )
        nude_tags = _equipment_clothing_state_tags(template, worn_items)
        if nude_tags:
            image_prompt.player_tags = _merge_player_tags(
                image_prompt.player_tags, nude_tags
            )
        if equipment_tags:
            image_prompt.player_tags = _merge_player_tags(
                image_prompt.player_tags, equipment_tags
            )
        covered = _equipment_layers_covered(worn_items, respect_clothing_layers)
        image_prompt.player_tags, extra_negative = (
            _apply_clothing_layers_to_player_tags(
                image_prompt.player_tags, covered=covered
            )
        )
        extra_negative = merge_negative_prompt(
            extra_negative, _equipment_negative_tags(template, worn_items)
        )
        outfit_changed = redraw_from_reference or bool(equipment_tags)
        if "dress" in {str(item) for item in worn_items}:
            outfit_changed = True
        user_settings = await session_store.get_user_settings()
        if "nsfw_mode" in user_settings:
            nsfw_mode = bool(user_settings.get("nsfw_mode"))
        else:
            nsfw_mode = bool(run.nsfw_mode)
        use_precise_reference = bool(state.get("use_precise_reference"))
        return (
            image_prompt,
            outfit_changed,
            nsfw_mode,
            use_precise_reference,
            extra_negative,
            raw_image_prompt,
        )

    async def _generate_background_image_unlocked(
        self,
        run_id: str,
        *,
        scene_tags: str,
        nsfw_mode: bool,
        filename: str = "background.png",
    ) -> Path:
        """背景画像を1枚生成して run の現在背景に設定する。

        既定の filename は開幕用。romance では現在地と時間帯ごとに別名で生成し、
        _ensure_romance_background_unlocked がキャッシュとして使い回す。
        """
        run = await self.get_run_orm(run_id)
        provider = resolve_image_provider()
        # scene_tags は「観察可能な相互作用」を含みうるため、no humans 等の
        # 除外タグを前置して人物非表示を強く指示する
        scenery_prompt = enhance_prompt_for_novelai(
            "no humans, empty, uninhabited, scenery, background, " + scene_tags,
            nsfw_mode=nsfw_mode,
        )
        background_empty_message = "背景画像が生成されませんでした"
        if provider == "novelai":
            result = await self._dispatch_image_generation(
                scenery_prompt,
                empty_message=background_empty_message,
                scenery=True,
                size="landscape",
                nsfw_mode=nsfw_mode,
                include_people=False,
                provider_override="novelai",
                novelai_model_override=await self._resolve_image_model(
                    nsfw_mode, _json_load(getattr(run, "state_json", None), {})
                ),
            )
        elif provider == Provider.NANOGPT:
            # タグだけで描く(英文の指示を足すと、既定の画風の語が付かなくなる)
            result = await self._dispatch_image_generation(
                scenery_prompt,
                empty_message=background_empty_message,
                image_bytes=None,
                provider_override=provider,
                nsfw_mode=nsfw_mode,
                size_override="landscape",
            )
        else:
            # OpenRouter は txt2img、selfhost(ComfyUI) は txt2img 用ワークフローで
            # 編集元画像なしに描く。横長固定で人物を含めない
            result = await self._dispatch_image_generation(
                "Generate one wide background scenery illustration containing "
                "no people at all.\n" + scenery_prompt,
                empty_message=background_empty_message,
                image_bytes=None,
                provider_override=provider,
                nsfw_mode=nsfw_mode,
                size_override="landscape",
            )
        background_path = self._images_dir / run.id / Path(filename).name
        background_path.parent.mkdir(parents=True, exist_ok=True)
        background_path.write_bytes(result.images[0])
        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run.id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_run.background_image_path = stored_image_path(background_path)
            persisted_run.updated_at = datetime.now()
            await db.commit()
        return background_path

    async def _ensure_romance_background_unlocked(
        self,
        run_id: str,
        *,
        scene_tags: str,
        location: str,
        slot: str | None,
        nsfw_mode: bool,
    ) -> tuple[Path, dict[str, str]] | None:
        """現在地と時間帯に対応する背景を用意し、(パス, キャッシュ) を返す。

        同じ (現在地, 時間帯) では生成せず既存画像を使い回す。生成上限に達した
        場合と現在地が不明な場合は None を返し、既存の背景をそのまま使わせる。
        slot が None のとき(対面会話モード)は現在地だけをキーにし、
        昼夜が変わっても同じ場所なら描き直さない。
        """
        location_key = romance_location_key(location)
        if not location_key:
            return None
        key = location_key if slot is None else f"{location_key}|{slot}"
        run = await self.get_run_orm(run_id)
        state = _json_load(run.state_json, {})
        cache = state.get("background_cache")
        cache = dict(cache) if isinstance(cache, dict) else {}
        cached_name = cache.get(key)
        if cached_name:
            cached_path = self._images_dir / run_id / Path(str(cached_name)).name
            if cached_path.is_file():
                if stored_image_path(
                    run.background_image_path or ""
                ) != stored_image_path(cached_path):
                    async with async_session_factory() as db:
                        persisted_run = await db.get(AdventureRun, run_id)
                        if persisted_run is not None:
                            persisted_run.background_image_path = stored_image_path(
                                cached_path
                            )
                            persisted_run.updated_at = datetime.now()
                            await db.commit()
                return cached_path, cache
            cache.pop(key, None)
        if len(cache) >= ROMANCE_BACKGROUND_CACHE_MAX:
            logger.info(
                "Adventure romance background cache is full: run_id=%s key=%s",
                run_id,
                key,
            )
            return None
        filename = f"background-{uuid.uuid4().hex[:8]}.png"
        background_path = await self._generate_background_image_unlocked(
            run_id, scene_tags=scene_tags, nsfw_mode=nsfw_mode, filename=filename
        )
        cache[key] = background_path.name
        return background_path, cache

    async def _generate_portrait_unlocked(
        self,
        run_id: str,
        turn_id: str | None = None,
        *,
        redraw_from_reference: bool = False,
        prompt_override: AdventureImagePromptOutput | None = None,
        turn_number: int | None = None,
        worn_items_override: list[str] | None = None,
        seed_override: int | None = None,
        identity_tags_override: str | None = None,
        partner_identity_override: str | None = None,
        honor_user_edits: bool = False,
    ) -> tuple[Path, str | None]:
        """呼び出し側が既に run ロックを保持している前提で中央の立ち絵を生成する。"""
        run = await self.get_run_orm(run_id)
        _require_opening_started(_json_load(run.state_json, {}))
        effective_turn_number = run.turn_count if turn_number is None else turn_number
        effective_turn_id = turn_id
        if effective_turn_id is None and turn_number is None and run.turn_count > 0:
            async with async_session_factory() as db:
                latest_turn = await db.scalar(
                    select(AdventureTurn)
                    .where(AdventureTurn.run_id == run.id)
                    .order_by(AdventureTurn.turn_number.desc())
                    .limit(1)
                )
                effective_turn_id = latest_turn.id if latest_turn else None
        state = _json_load(run.state_json, {})
        initial_path = _stored_image(run.initial_image_path)
        if initial_path is None:
            raise AdventureError(
                "image_not_found", "アドベンチャー画像が見つかりません"
            )
        try:
            (
                image_prompt,
                outfit_changed,
                nsfw_mode,
                use_precise_reference,
                extra_negative,
                raw_image_prompt,
            ) = await self._prepare_image_prompt(
                run,
                state,
                redraw_from_reference=redraw_from_reference,
                prompt_override=prompt_override,
                worn_items_override=worn_items_override,
                turn_number=effective_turn_number,
                identity_tags_override=identity_tags_override,
                partner_identity_override=partner_identity_override,
                honor_user_edits=honor_user_edits,
            )
            provider, effective_image_model = await self._resolve_provider_and_model(
                state, nsfw_mode
            )
            portrait_empty_message = "ポートレート画像が生成されませんでした"
            # 立ち絵はフロント側で背景を透過するため、必ず白背景で生成させる。
            # （V5モデルのみ透過背景をネイティブ生成させる）
            player_prompt = build_portrait_prompt(
                image_prompt.player_tags,
                effective_image_model,
                nsfw_mode=nsfw_mode,
            )
            # 現実改変で外見が変わった後の初期画像は元の姿のままで、参照に
            # 使うと毎ターン引き戻す。乖離後は直近の立ち絵へ、それも無ければ
            # 参照なしにする(古い姿を参照するより無参照の方が正しい)
            reference_path: Path | None = initial_path
            if _appearance_diverged(state):
                reference_path = _stored_image(
                    getattr(run, "portrait_image_path", None)
                )
            if provider == "novelai":
                character_references = None
                if (
                    use_precise_reference
                    and reference_path is not None
                    and supports_character_references(effective_image_model)
                ):
                    # 参照は前ターン以前の1枚なので fresh portrait 扱いにしない
                    character_references = [
                        _character_reference_entry(
                            reference_path.read_bytes(),
                            outfit_changed=outfit_changed,
                            has_fresh_portrait=False,
                            image_model=effective_image_model,
                        )
                    ]
                result = await self._dispatch_image_generation(
                    player_prompt,
                    empty_message=portrait_empty_message,
                    image_bytes=None,
                    provider_override="novelai",
                    # 追加negativeを渡すと provider 側の既定UCが置き換わるため、
                    # 品質系の基本negativeを土台にして結合する
                    negative_prompt=merge_negative_prompt(
                        merge_negative_prompt(
                            settings.novelai_negative_prompt, extra_negative or ""
                        ),
                        _PORTRAIT_EXTRA_NEGATIVE,
                    ),
                    nsfw_mode=nsfw_mode,
                    character_references=character_references,
                    characters=None,
                    seed=seed_override,
                    size_override="portrait",
                    novelai_model_override=effective_image_model,
                )
            elif _nanogpt_draws_from_text(provider):
                result = await self._dispatch_image_generation(
                    player_prompt,
                    empty_message=portrait_empty_message,
                    image_bytes=None,
                    provider_override=provider,
                    nsfw_mode=nsfw_mode,
                    seed=seed_override,
                    size_override="portrait",
                )
            else:
                # 参照は追加課金なしで常に使い、同一性を保つ。OpenRouterは
                # 参照を編集元として渡し、ComfyUIは編集元画像が必須なので
                # 参照が無いときも初期画像を編集元に使う(引き戻しの懸念より
                # 生成不能の方が悪い)
                edit_source: bytes | None = (
                    reference_path.read_bytes()
                    if reference_path is not None and reference_path.is_file()
                    else None
                )
                if provider == "selfhost" and edit_source is None:
                    edit_source = initial_path.read_bytes()
                instruction = (
                    _REDRAW_REFERENCE_INSTRUCTION if edit_source is not None else ""
                )
                result = await self._dispatch_image_generation(
                    instruction + player_prompt,
                    empty_message=portrait_empty_message,
                    image_bytes=edit_source,
                    provider_override=provider,
                    nsfw_mode=nsfw_mode,
                )
        except AdventureError:
            await self._mark_portrait_failed(run.id, effective_turn_id)
            raise
        except Exception as error:
            await self._mark_portrait_failed(run.id, effective_turn_id)
            logger.exception(
                "Adventure portrait generation failed: run_id=%s turn_id=%s",
                run.id,
                effective_turn_id,
            )
            raise AdventureError(
                "image_generation_failed",
                "ポートレート画像の生成に失敗しました",
            ) from error
        filename = f"portrait-{effective_turn_number}-{uuid.uuid4().hex[:8]}.png"
        portrait_path = self._images_dir / run.id / filename
        portrait_path.parent.mkdir(parents=True, exist_ok=True)
        portrait_path.write_bytes(result.images[0])
        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run.id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_run.portrait_image_path = stored_image_path(portrait_path)
            persisted_run.updated_at = datetime.now()
            persisted_state = _json_load(persisted_run.state_json, {})
            # 決定論変換後ではなく LLM 出力を保存する（_prepare_image_prompt 参照）
            persisted_state["last_image_prompt"] = _image_prompt_payload(
                raw_image_prompt
            )
            if effective_turn_number == 0:
                persisted_state["opening_portrait_path"] = stored_image_path(
                    portrait_path
                )
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            if effective_turn_id:
                persisted_turn = await db.get(AdventureTurn, effective_turn_id)
                if persisted_turn and persisted_turn.run_id == run.id:
                    persisted_turn.portrait_image_path = stored_image_path(
                        portrait_path
                    )
                    persisted_turn.portrait_status = "completed"
            await db.commit()
        return portrait_path, effective_turn_id

    async def _generate_partner_portrait_unlocked(
        self,
        run_id: str,
        *,
        partner_tags: str,
        turn_number: int,
        seed_override: int | None = None,
        partner_identity_override: str | None = None,
    ) -> Path:
        """romance の攻略対象の立ち絵を生成する(非合成モードの並置表示用)。

        主人公の立ち絵と同じく白背景で生成し、フロント側で透過する
        (V5モデルのみ透過背景をネイティブ生成させる)。
        最新の1枚だけを state["partner_portrait_path"] に保持する。
        """
        run = await self.get_run_orm(run_id)
        state = _json_load(run.state_json, {})
        nsfw_mode = bool(run.nsfw_mode)
        provider, effective_image_model = await self._resolve_provider_and_model(
            state, nsfw_mode
        )
        partner_empty_message = "相手の立ち絵が生成されませんでした"
        # 同一性タグ署名を先頭注入する(手番中は override、↻ は保存済み state)
        partner_identity = complete_age_signature(
            partner_identity_override
            if partner_identity_override is not None
            else str(state.get("partner_identity_tags") or ""),
            ""
            if partner_identity_override is not None
            else str((state.get("sim") or {}).get("partner_appearance") or ""),
        )
        partner_tags = apply_identity_signature(partner_tags, partner_identity)
        prompt = build_portrait_prompt(
            partner_tags,
            effective_image_model,
            nsfw_mode=nsfw_mode,
        )
        character_references = None
        # 参照は開始セッションの元画像。ただし現実改変で外見が変わった後は
        # その1枚が元の姿のままなので、直近の相手立ち絵へ切り替える。
        # 立ち絵が無ければ参照なしで描く
        reference_key = (
            "partner_portrait_path"
            if _partner_appearance_diverged(state)
            else "partner_image_path"
        )
        reference_path = _stored_image(state.get(reference_key))
        if provider == "novelai":
            if (
                bool(state.get("use_precise_reference"))
                and reference_path is not None
                and supports_character_references(effective_image_model)
            ):
                # 服装は変化し得るため弱めに参照する
                character_references = [
                    _character_reference_entry(
                        reference_path.read_bytes(),
                        outfit_changed=True,
                        has_fresh_portrait=False,
                        image_model=effective_image_model,
                    )
                ]
            result = await self._dispatch_image_generation(
                prompt,
                empty_message=partner_empty_message,
                image_bytes=None,
                provider_override="novelai",
                negative_prompt=merge_negative_prompt(
                    settings.novelai_negative_prompt,
                    f"{_PORTRAIT_EXTRA_NEGATIVE}, {_PARTNER_SOLO_NEGATIVE}",
                ),
                nsfw_mode=nsfw_mode,
                character_references=character_references,
                characters=None,
                seed=seed_override,
                size_override="portrait",
                novelai_model_override=effective_image_model,
            )
        elif _nanogpt_draws_from_text(provider):
            result = await self._dispatch_image_generation(
                prompt,
                empty_message=partner_empty_message,
                image_bytes=None,
                provider_override=provider,
                nsfw_mode=nsfw_mode,
                seed=seed_override,
                size_override="portrait",
            )
        else:
            # 参照は追加課金なしで常に使い、同一性を保つ。参照が無いときは
            # OpenRouter / ComfyUI とも txt2img で新規に描く
            edit_source: bytes | None = (
                reference_path.read_bytes() if reference_path is not None else None
            )
            instruction = (
                _REDRAW_REFERENCE_INSTRUCTION if edit_source is not None else ""
            )
            result = await self._dispatch_image_generation(
                instruction + prompt,
                empty_message=partner_empty_message,
                image_bytes=edit_source,
                provider_override=provider,
                nsfw_mode=nsfw_mode,
                size_override="portrait",
            )
        filename = f"partner-{turn_number}-{uuid.uuid4().hex[:8]}.png"
        partner_path = self._images_dir / run.id / filename
        partner_path.parent.mkdir(parents=True, exist_ok=True)
        partner_path.write_bytes(result.images[0])
        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run.id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_state = _json_load(persisted_run.state_json, {})
            persisted_state["partner_portrait_path"] = stored_image_path(partner_path)
            # ↻(手番外の描き直し)で run の記録も「描いた」に戻す。stream_turn 経由は
            # 最終コミットが同値で上書きする
            persisted_state["partner_portrait_status"] = PARTNER_PORTRAIT_GENERATED
            if turn_number == 0:
                # 開幕フレーム表示用に、開幕時の1枚は別キーでも保持する
                persisted_state["opening_partner_portrait_path"] = stored_image_path(
                    partner_path
                )
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            persisted_run.updated_at = datetime.now()
            await db.commit()
        return partner_path

    async def _generate_opening_visuals(self, run_id: str) -> None:
        """Run作成直後に、背景・ポートレート・（設定時のみ）合成シーンを生成する。

        NovelAI/セルフホストは従来どおり直列、OpenRouterは従量課金APIなので
        背景・主人公立ち絵・攻略対象立ち絵を並列生成して開幕を短縮する。
        """
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id)
            state = _json_load(run.state_json, {})
            # 決定論変換は各生成メソッド内で再適用されるため、後続へは変換前の
            # LLM 出力を渡す。変換後を渡すと turn 0 の last_image_prompt に
            # 露出状態タグ等が保存され、次ターンの LLM へ再入する。
            (
                _prepared_prompt,
                _outfit_changed,
                nsfw_mode,
                _use_precise_reference,
                _extra_negative,
                image_prompt,
            ) = await self._prepare_image_prompt(
                run,
                state,
                redraw_from_reference=True,
                prompt_override=None,
                turn_number=1,
            )
            # 同一性タグ署名を開幕コンバータの出力で確定し、各 step(DB から state を
            # 読み直す)より前に永続化する
            await self._persist_opening_identity(run_id, state, image_prompt)
            # 立ち絵・攻略対象立ち絵・合成シーンで run 固定のシードを共有する
            opening_seed = _run_image_seed(state)

            # 対面会話モード: 開幕背景も現在地キーでキャッシュに登録し、
            # 手番1で同じ場所なら描き直さない(時間帯タグは落として生成する)
            companion = bool(state.get("companion_mode")) and isinstance(
                state.get("sim"), dict
            )
            seeded_background_cache: dict[str, str] | None = None

            async def background_step() -> Path | None:
                nonlocal seeded_background_cache
                # 背景には時間帯タグ適用済みの scene_tags を渡す。
                # image_prompt(変換前)は後続の prompt_override 用に温存する。
                # 背景の失敗で開幕全体を止めない
                try:
                    if companion:
                        ensured = await self._ensure_romance_background_unlocked(
                            run_id,
                            scene_tags=strip_romance_time_of_day(
                                _prepared_prompt.scene_tags
                            ),
                            location=str(
                                state.get("visual_state", {}).get("location") or ""
                            ),
                            slot=None,
                            nsfw_mode=nsfw_mode,
                        )
                        if ensured is None:
                            return None
                        seeded_background_cache = ensured[1]
                        return ensured[0]
                    return await self._generate_background_image_unlocked(
                        run_id,
                        scene_tags=_prepared_prompt.scene_tags,
                        nsfw_mode=nsfw_mode,
                    )
                except Exception:
                    logger.warning(
                        "Adventure opening background generation failed: run_id=%s",
                        run_id,
                    )
                    return None

            async def portrait_step() -> Path:
                path, _ = await self._generate_portrait_unlocked(
                    run_id,
                    None,
                    redraw_from_reference=True,
                    prompt_override=image_prompt,
                    turn_number=0,
                    seed_override=opening_seed,
                )
                return path

            # romance では攻略対象の立ち絵も開幕時に用意する(非合成モードの
            # 並置表示用。合成へ切り替えた場合もそのまま無害)
            partner_tags = ""
            sim_state = state.get("sim")
            if isinstance(sim_state, dict):
                partner_entry, partner_tags = _romance_partner_visual_entry(
                    list(state.get("visual_state", {}).get("main_characters") or []),
                    list(image_prompt.npc_tags),
                    str(sim_state.get("partner_name") or ""),
                )
                if not partner_tags:
                    clothing = partner_entry["clothing"] if partner_entry else ""
                    partner_tags = ", ".join(
                        part
                        for part in (
                            str(sim_state.get("partner_appearance") or ""),
                            clothing,
                        )
                        if part
                    )

            async def partner_step() -> None:
                if not partner_tags:
                    return
                try:
                    await self._generate_partner_portrait_unlocked(
                        run_id,
                        partner_tags=partner_tags,
                        turn_number=0,
                        seed_override=opening_seed,
                    )
                except Exception:
                    logger.exception(
                        "Adventure opening partner portrait failed: run_id=%s",
                        run_id,
                    )

            if _image_calls_parallelizable():
                (
                    background_result,
                    portrait_result,
                    _partner_result,
                ) = await asyncio.gather(
                    background_step(),
                    portrait_step(),
                    partner_step(),
                    return_exceptions=True,
                )
                if isinstance(portrait_result, BaseException):
                    raise portrait_result
                portrait_path = portrait_result
                background_path = (
                    None
                    if isinstance(background_result, BaseException)
                    else background_result
                )
            else:
                background_path = await background_step()
                portrait_path = await portrait_step()
                await partner_step()

            # 立ち絵生成が state を更新するため読み直す
            run = await self.get_run_orm(run_id)
            state = _json_load(run.state_json, {})
            enable_composite_scene = bool(state.get("enable_composite_scene"))
            if enable_composite_scene and not companion:
                await self._generate_image_unlocked(
                    run_id,
                    None,
                    redraw_from_reference=True,
                    prompt_override=image_prompt,
                    turn_number=0,
                    source_image_override=background_path.read_bytes()
                    if background_path is not None
                    else None,
                    character_reference_image_override=portrait_path.read_bytes(),
                    seed_override=opening_seed,
                )
            elif background_path is not None:
                async with (
                    self._persist_locks[run_id],
                    async_session_factory() as db,
                ):
                    persisted_run = await db.get(AdventureRun, run_id)
                    if persisted_run is None:
                        raise AdventureError(
                            "run_not_found", "アドベンチャーが見つかりません"
                        )
                    persisted_run.current_image_path = stored_image_path(
                        background_path
                    )
                    if seeded_background_cache is not None:
                        # 開幕背景を現在地キーで登録し、手番1の描き直しを防ぐ
                        persisted_state = _json_load(persisted_run.state_json, {})
                        persisted_state["background_cache"] = seeded_background_cache
                        persisted_state["background_image_path"] = stored_image_path(
                            background_path
                        )
                        persisted_run.state_json = json.dumps(
                            persisted_state, ensure_ascii=False
                        )
                    persisted_run.updated_at = datetime.now()
                    await db.commit()

    async def _romance_background_needs_drawing(
        self, run_id: str, *, location: str, slot: str | None
    ) -> bool:
        """_ensure_romance_background_unlocked が新しく描くことになるか(描き置きが無い)。"""
        location_key = romance_location_key(location)
        if not location_key:
            return False
        key = location_key if slot is None else f"{location_key}|{slot}"
        run = await self.get_run_orm(run_id)
        cache = _json_load(run.state_json, {}).get("background_cache")
        cache = dict(cache) if isinstance(cache, dict) else {}
        cached_name = cache.get(key)
        if cached_name:
            if (self._images_dir / run_id / Path(str(cached_name)).name).is_file():
                return False
            # 絵の無い描き置きは _ensure_romance_background_unlocked が捨てて描き直す。
            # 数に入れたままだと「上限なので描かない」と見込んだ手番の中で描いてしまう
            cache.pop(key, None)
        return len(cache) < ROMANCE_BACKGROUND_CACHE_MAX

    @staticmethod
    def _opening_partner_tags(
        state: dict[str, Any], image_prompt: AdventureImagePromptOutput
    ) -> str:
        """開幕に描く攻略対象の立ち絵タグ(romance 以外は空)。"""
        sim_state = state.get("sim")
        if not isinstance(sim_state, dict):
            return ""
        partner_entry, partner_tags = _romance_partner_visual_entry(
            list(state.get("visual_state", {}).get("main_characters") or []),
            list(image_prompt.npc_tags),
            str(sim_state.get("partner_name") or ""),
        )
        if partner_tags:
            return partner_tags
        clothing = partner_entry["clothing"] if partner_entry else ""
        return ", ".join(
            part
            for part in (str(sim_state.get("partner_appearance") or ""), clothing)
            if part
        )

    async def _plan_opening_visuals(
        self, run_id: str, *, defer_prompt: bool = False
    ) -> None:
        """NovelAI の開幕: 絵は描かず、描く順と材料を state の pending_images に残す。

        画像プロンプトの準備と同一性署名の確定は _generate_opening_visuals と同じ。
        defer_prompt は絵のためのタグづくり(文章の生成)も最初の「描く」へ回すとき。
        """
        async with self._run_locks[run_id]:
            await self._plan_opening_visuals_unlocked(run_id, defer_prompt=defer_prompt)

    async def _plan_opening_visuals_unlocked(
        self, run_id: str, *, defer_prompt: bool = False
    ) -> dict[str, Any]:
        """開幕の絵の段取りを作って保存し、その段取りを返す(run ロックは呼び出し側)。

        defer_prompt のときはタグを作らず、描く順だけを残す。最初の「描く」が
        defer_prompt なしで呼び直し、タグを入れた段取りに置き換える。
        """
        run = await self.get_run_orm(run_id)
        state = _json_load(run.state_json, {})
        image_prompt: AdventureImagePromptOutput | None = None
        background_tags = ""
        if not defer_prompt:
            (
                prepared_prompt,
                _outfit_changed,
                _nsfw_mode,
                _use_precise_reference,
                _extra_negative,
                image_prompt,
            ) = await self._prepare_image_prompt(
                run,
                state,
                redraw_from_reference=True,
                prompt_override=None,
                turn_number=1,
            )
            background_tags = prepared_prompt.scene_tags
            await self._persist_opening_identity(run_id, state, image_prompt)
            run = await self.get_run_orm(run_id)
            state = _json_load(run.state_json, {})
        romance = isinstance(state.get("sim"), dict)
        companion = bool(state.get("companion_mode")) and romance
        # タグが無い間は相手の立ち絵のタグも作れない。恋愛なら開幕に必ず描く
        # (タグを取れなくても外見から描く)ので、描く順には先に入れておく
        partner_tags = (
            self._opening_partner_tags(state, image_prompt)
            if image_prompt is not None
            else ""
        )
        steps = ["background", "portrait"]
        if partner_tags or (image_prompt is None and romance):
            steps.append("partner")
        if bool(state.get("enable_composite_scene")) and not companion:
            steps.append("composite")
        plan: dict[str, Any] = {
            "phase": "opening",
            "turn_number": 0,
            "steps": steps,
            "drawn": [],
            "prompt": image_prompt.model_dump(mode="json")
            if image_prompt is not None
            else None,
            "redraw_from_reference": True,
            "worn_items": None,
            "seed": _run_image_seed(state),
            "identity": None,
            "partner_identity": None,
            "background": {
                "scene_tags": background_tags,
                "location": str(state.get("visual_state", {}).get("location") or ""),
                "slot": None,
                "companion": companion,
            },
            "partner_tags": partner_tags,
        }
        async with self._persist_locks[run_id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run_id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_state = _json_load(persisted_run.state_json, {})
            persisted_state["pending_images"] = plan
            persisted_state["image_seed"] = state.get("image_seed")
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            await db.commit()
        return plan

    async def _read_pending_scene(
        self,
        run: AdventureRun,
        state: dict[str, Any],
        plan: dict[str, Any],
        *,
        turn_id: str | None,
    ) -> dict[str, Any] | None:
        """手番で読み取らなかった場面を読み取り、描く段取りを作り直して保存する。

        本文と判定を 1 回で生成する手番は、絵の状態を作る生成を呼ばない。その生成を
        ここで 1 回だけ呼び(最初の「絵を描く」の中)、手番で呼んだときと同じ規則で
        見た目・外見ロック・同一性署名を反映する。描かずに進めた手番の本文も
        まとめて読む。作り直した段取りを返す(描く絵が無くなったら None)。
        """
        scene = _unread_scene(plan)
        if scene is None:
            raise AdventureError("no_pending_image", "描く絵が残っていません")
        context = scene.get("context")
        context = dict(context) if isinstance(context, dict) else {}
        template = SCENARIO_TEMPLATES.get(str(state.get("scenario_template_id") or ""))
        template_resolution = scene.get("template_resolution")
        template_resolution = (
            template_resolution if isinstance(template_resolution, dict) else {}
        )
        romance_sim = (
            state.get("sim")
            if run.preset == "romance" and isinstance(state.get("sim"), dict)
            else None
        )
        previous_visual = state.get("visual_state", {})
        appearance_lock = str(
            state.get("appearance_lock")
            or previous_visual.get("appearance")
            or "Preserve the source image appearance"
        )
        update_allowed = bool(scene.get("appearance_update_allowed"))
        visual = await self._generate_visual_output(
            narrative="\n\n".join(
                str(item) for item in scene.get("narratives") or [] if item
            ),
            turn_context=context,
            previous_visual=previous_visual,
            appearance_lock=appearance_lock,
            language=run.language,
            text_model=run.text_model,
            previous_image_tags=state.get("last_image_prompt"),
            respect_clothing_layers=bool(state.get("respect_clothing_layers")),
            romance=romance_sim is not None,
            romance_partner={
                "name": str(romance_sim.get("partner_name") or ""),
                "appearance": str(romance_sim.get("partner_appearance") or ""),
                "identity_tags": str(state.get("partner_identity_tags") or "") or None,
            }
            if romance_sim is not None
            else None,
            inventory_worn=bool(context.get("worn_inventory_items")),
            identity_tags=str(state.get("identity_tags") or ""),
        )
        if template:
            self._enforce_template_visual(
                template, state, visual.visual_state, template_resolution, run.language
            )
        elif scene.get("explicit_clothing"):
            visual.visual_state.clothing = str(scene["explicit_clothing"])
        self._apply_appearance_lock(
            state, visual.visual_state, allow_update=update_allowed
        )
        if update_allowed or template_resolution.get("event") == "perfect_score":
            self._refresh_identity_tags(
                state,
                visual,
                template=template,
                template_resolution=template_resolution,
            )
            if romance_sim is not None:
                self._refresh_partner_identity_tags(state, visual, romance_sim)
        else:
            self._complete_current_age_signatures(state, visual.model_dump())
        if update_allowed and romance_sim is not None:
            previous_partner_appearance = str(
                romance_sim.get("partner_appearance") or ""
            )
            self._apply_partner_appearance_lock(state, visual)
            self._sync_partner_identity_tags(
                state, previous_appearance=previous_partner_appearance
            )

        next_visual = visual.visual_state.model_dump()
        state["visual_state"] = next_visual
        companion = romance_sim is not None and bool(state.get("companion_mode"))
        # 手番の見込みで背景を描くことにしていたら、場所が変わった手番として扱う
        location_changed = "background" in _pending_image_steps(
            {"pending_images": plan}
        ) or romance_location_key(
            str(previous_visual.get("location") or "")
        ) != romance_location_key(str(next_visual.get("location") or ""))
        generate_partner_portrait = bool(scene.get("generate_partner_portrait", True))
        partner_status: list[str] = []

        async def skip_partner(code: str) -> None:
            if romance_sim is None:
                return
            partner_status.append(
                code if generate_partner_portrait else PARTNER_PORTRAIT_NOT_REQUESTED
            )

        queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
        await self._queue_pending_turn_images(
            run,
            state,
            queue,
            romance_sim=romance_sim,
            turn_number=int(plan.get("turn_number") or run.turn_count),
            visual=visual,
            companion=companion,
            location_changed=location_changed,
            enable_composite=False
            if companion
            else bool(state.get("enable_composite_scene", True)),
            skip_player_portrait=True
            if companion
            else not bool(scene.get("generate_portrait", True)),
            draw_partner_portrait=romance_sim is not None and generate_partner_portrait,
            redraw_from_reference=bool(plan.get("redraw_from_reference"))
            or previous_visual.get("clothing", "") != next_visual.get("clothing", ""),
            worn_items=plan.get("worn_items"),
            identity=str(state.get("identity_tags") or ""),
            partner_identity=str(state.get("partner_identity_tags") or ""),
            skip_partner=skip_partner,
        )
        new_plan: dict[str, Any] | None = None
        updates: dict[str, Any] = {
            "visual_state": next_visual,
            "appearance_lock": state.get("appearance_lock"),
            "identity_tags": state.get("identity_tags"),
        }
        if romance_sim is not None:
            updates["sim"] = state.get("sim")
            updates["partner_identity_tags"] = state.get("partner_identity_tags")
            if partner_status:
                updates["partner_portrait_status"] = partner_status[-1]
        while not queue.empty():
            kind, payload = queue.get_nowait()
            if kind == "images_pending":
                new_plan = payload
            elif kind == "background":
                # 描き置きの背景へ差し替わった(run の背景は差し替え済み)
                background_path, background_cache = payload
                updates["background_cache"] = background_cache
                updates["background_image_path"] = stored_image_path(background_path)
        updates["pending_images"] = new_plan

        async with self._persist_locks[run.id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run.id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            persisted_state = _json_load(persisted_run.state_json, {})
            persisted_state.update(updates)
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            persisted_run.updated_at = datetime.now()
            if turn_id:
                # 手番の記録(巻き戻し・フレーム表示)も、読み取った後の値にそろえる
                persisted_turn = await db.get(AdventureTurn, turn_id)
                if persisted_turn is not None and persisted_turn.run_id == run.id:
                    delta = _json_load(persisted_turn.state_delta_json, {})
                    delta.update(updates)
                    persisted_turn.state_delta_json = json.dumps(
                        delta, ensure_ascii=False
                    )
            await db.commit()
        return new_plan

    async def draw_pending_image(self, run_id: str) -> dict[str, Any]:
        """NovelAI で手番・開幕に残した絵のうち、次の 1 枚だけを描く(1 回の操作で 1 枚)。

        返り値の event は SSE のイベント名(background_image / portrait_image /
        partner_image / image)、remaining は残りの描く順。描けなかったときは段取りを
        残したまま例外にし、押し直しで同じ絵を描く。
        """
        tracker = begin_cost_tracking()
        step: str | None = None
        event: str | None = None
        path: Path | None = None
        remaining: list[str] = []
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id)
            state = _json_load(run.state_json, {})
            plan = state.get("pending_images")
            steps = _pending_image_steps(state)
            if not isinstance(plan, dict) or not steps:
                raise AdventureError("no_pending_image", "描く絵が残っていません")
            turn_id = None
            if plan.get("phase") != "opening":
                async with async_session_factory() as db:
                    latest_turn = await db.scalar(
                        select(AdventureTurn)
                        .where(AdventureTurn.run_id == run.id)
                        .order_by(AdventureTurn.turn_number.desc())
                        .limit(1)
                    )
                turn_id = latest_turn.id if latest_turn else None
            if _pending_prompt_unread(plan):
                # 絵のためのタグがまだ無い(本文と判定を 1 回で生成した手番・開幕)。
                # この「描く」で文章を 1 回だけ作り、段取りを確定してから 1 枚描く
                plan = (
                    await self._plan_opening_visuals_unlocked(run_id)
                    if plan.get("phase") == "opening"
                    else await self._read_pending_scene(
                        run, state, plan, turn_id=turn_id
                    )
                )
                steps = _pending_image_steps({"pending_images": plan})
                run = await self.get_run_orm(run_id)
            if isinstance(plan, dict) and steps:
                step = steps[0]
                event, path, extra_state = await self._draw_pending_step(
                    run, plan, step, turn_id=turn_id
                )
                remaining = await self._finish_pending_step(
                    run_id, step, turn_id=turn_id, extra_state=extra_state
                )
        # step が None なのは、場面を読み取った結果、描く絵が無かったとき
        result: dict[str, Any] = {
            "step": step,
            "event": event,
            "image_url": self.image_url(run_id, path) if path is not None else None,
            "turn_id": turn_id,
            "remaining": remaining,
        }
        if tracker.total_usd > 0:
            result["cost_usd"] = tracker.total_usd
        return result

    async def _draw_pending_step(
        self,
        run: AdventureRun,
        plan: dict[str, Any],
        step: str,
        *,
        turn_id: str | None,
    ) -> tuple[str, Path | None, dict[str, Any]]:
        """pending_images の 1 工程を描く。(イベント名, 画像, state へ書き足す値) を返す。"""
        opening = plan.get("phase") == "opening"
        turn_number = int(plan.get("turn_number") or 0)
        prompt_data = plan.get("prompt") or {}
        prompt: AdventureImagePromptOutput = (
            AdventureImagePromptOutput.model_validate(prompt_data)
            if opening
            else AdventureVisualOutput.model_validate(prompt_data)
        )
        seed = plan.get("seed")
        identity = plan.get("identity")
        partner_identity = plan.get("partner_identity")
        worn_items = plan.get("worn_items")
        redraw = bool(plan.get("redraw_from_reference"))
        drawn = [str(item) for item in plan.get("drawn") or []]
        if step == "background":
            background = plan.get("background") or {}
            scene_tags = str(background.get("scene_tags") or prompt.scene_tags)
            if opening and not background.get("companion"):
                path = await self._generate_background_image_unlocked(
                    run.id, scene_tags=scene_tags, nsfw_mode=bool(run.nsfw_mode)
                )
                # 合成場面を描かない開幕は、背景をそのまま場面の絵にする
                extra = (
                    {}
                    if "composite" in _pending_image_steps({"pending_images": plan})
                    else {"current_image_path": stored_image_path(path)}
                )
                return "background_image", path, extra
            if opening:
                scene_tags = strip_romance_time_of_day(scene_tags)
            ensured = await self._ensure_romance_background_unlocked(
                run.id,
                scene_tags=scene_tags,
                location=str(background.get("location") or ""),
                slot=background.get("slot"),
                nsfw_mode=bool(run.nsfw_mode),
            )
            if ensured is None:
                return "background_image", None, {}
            path, cache = ensured
            extra = {
                "background_cache": cache,
                "background_image_path": stored_image_path(path),
            }
            if opening and "composite" not in plan.get("steps", []):
                extra["current_image_path"] = stored_image_path(path)
            return "background_image", path, extra
        if step == "portrait":
            path, _ = await self._generate_portrait_unlocked(
                run.id,
                turn_id,
                redraw_from_reference=redraw,
                prompt_override=prompt,
                turn_number=turn_number,
                worn_items_override=worn_items,
                seed_override=seed,
                identity_tags_override=identity,
                partner_identity_override=partner_identity,
            )
            return "portrait_image", path, {}
        if step == "partner":
            path = await self._generate_partner_portrait_unlocked(
                run.id,
                partner_tags=str(plan.get("partner_tags") or ""),
                turn_number=turn_number,
                seed_override=seed,
                partner_identity_override=partner_identity,
            )
            return "partner_image", path, {}
        if step == "composite":
            # 前の工程で描いた背景・立ち絵を参照する(描いていなければ前の 1 枚)
            current = await self.get_run_orm(run.id)
            current_state = _json_load(current.state_json, {})
            background_file = _stored_image(
                getattr(current, "background_image_path", None)
            )
            portrait_file = _stored_image(getattr(current, "portrait_image_path", None))
            partner_file = (
                _stored_image(current_state.get("partner_portrait_path"))
                if "partner" in drawn
                else None
            )
            path, _ = await self._generate_image_unlocked(
                run.id,
                turn_id,
                redraw_from_reference=redraw,
                prompt_override=prompt,
                turn_number=turn_number,
                source_image_override=background_file.read_bytes()
                if background_file is not None
                else None,
                character_reference_image_override=portrait_file.read_bytes()
                if portrait_file is not None
                else None,
                character_reference_is_fresh="portrait" in drawn,
                partner_reference_image_override=partner_file.read_bytes()
                if partner_file is not None
                else None,
                worn_items_override=worn_items,
                seed_override=seed,
                identity_tags_override=identity,
                partner_identity_override=partner_identity,
            )
            return "image", path, {}
        raise AdventureError("no_pending_image", "描く絵が残っていません")

    async def _finish_pending_step(
        self,
        run_id: str,
        step: str,
        *,
        turn_id: str | None,
        extra_state: dict[str, Any],
    ) -> list[str]:
        """描いた工程を段取りから外し、run の state と最新手番の記録へ反映する。"""
        async with self._persist_locks[run_id], async_session_factory() as db:
            persisted_run = await db.get(AdventureRun, run_id)
            if persisted_run is None:
                raise AdventureError("run_not_found", "アドベンチャーが見つかりません")
            current_image_path = extra_state.get("current_image_path")
            state_updates = {
                key: value
                for key, value in extra_state.items()
                if key != "current_image_path"
            }

            def advance(target: dict[str, Any]) -> list[str]:
                plan = target.get("pending_images")
                remaining: list[str] = []
                if isinstance(plan, dict):
                    remaining = [
                        str(item) for item in plan.get("steps") or [] if item != step
                    ]
                    plan = {
                        **plan,
                        "steps": remaining,
                        "drawn": [*plan.get("drawn", []), step],
                    }
                    target["pending_images"] = plan if remaining else None
                target.update(state_updates)
                if step == "partner" and target.get("partner_portrait_path"):
                    target["partner_portrait_status"] = PARTNER_PORTRAIT_GENERATED
                return remaining

            persisted_state = _json_load(persisted_run.state_json, {})
            remaining = advance(persisted_state)
            persisted_run.state_json = json.dumps(persisted_state, ensure_ascii=False)
            if current_image_path:
                persisted_run.current_image_path = current_image_path
            persisted_run.updated_at = datetime.now()
            if turn_id:
                # 手番の記録(巻き戻し・フレーム表示)にも、描いた絵と残りをそろえる
                persisted_turn = await db.get(AdventureTurn, turn_id)
                if persisted_turn is not None and persisted_turn.run_id == run_id:
                    delta = _json_load(persisted_turn.state_delta_json, {})
                    for key in (
                        "partner_portrait_path",
                        "partner_portrait_status",
                        "background_image_path",
                        "last_image_prompt",
                    ):
                        if key in persisted_state:
                            delta[key] = persisted_state[key]
                    advance(delta)
                    persisted_turn.state_delta_json = json.dumps(
                        delta, ensure_ascii=False
                    )
            await db.commit()
        return remaining

    def image_url(self, run_id: str, image_path: Path) -> str:
        return f"/adventure/images/{run_id}/{image_path.name}"

    def image_file(self, run_id: str, filename: str) -> Path:
        safe_name = Path(filename).name
        path = self._images_dir / run_id / safe_name
        if not path.is_file():
            raise AdventureError("image_not_found", "画像が見つかりません")
        return path

    def _opening_image_path(self, run: AdventureRun, state: dict[str, Any]) -> Path:
        stored_path = _stored_image(state.get("opening_image_path"))
        if stored_path is not None:
            return stored_path
        generated_images = list((self._images_dir / run.id).glob("turn-0-*.png"))
        if generated_images:
            return max(generated_images, key=lambda path: path.stat().st_mtime)
        return Path(run.initial_image_path)

    def _opening_portrait_path(
        self, run: AdventureRun, state: dict[str, Any]
    ) -> Path | None:
        stored_path = _stored_image(state.get("opening_portrait_path"))
        if stored_path is not None:
            return stored_path
        generated_portraits = list((self._images_dir / run.id).glob("portrait-0-*.png"))
        if generated_portraits:
            return max(generated_portraits, key=lambda path: path.stat().st_mtime)
        portrait_path = getattr(run, "portrait_image_path", None)
        return Path(portrait_path) if portrait_path else None

    def _serialize_turn(
        self,
        turn: AdventureTurn,
        fallback_image_path: Path | None = None,
        fallback_portrait_path: Path | None = None,
        *,
        language: str = "ja",
    ) -> dict[str, Any]:
        image_path = Path(turn.image_path) if turn.image_path else fallback_image_path
        portrait_image_path = (
            Path(turn.portrait_image_path)
            if turn.portrait_image_path
            else fallback_portrait_path
        )
        state_delta = _json_load(turn.state_delta_json, {})
        turn_visual = _sanitize_visual_state(state_delta.get("visual_state"))
        result = {
            "id": turn.id,
            "turn_number": turn.turn_number,
            "client_turn_id": turn.client_turn_id,
            "user_input": turn.user_input,
            "input_kind": turn.input_kind,
            "narrative": turn.narrative,
            "location": turn_visual["location"] if turn_visual else None,
            # state_delta はターン適用後の全 state なので、bgm 未出力(据え置き)の
            # ターンにも直近の有効キーと理由が入っている。旧 run は None
            "bgm": state_delta.get("bgm"),
            "bgm_reason": state_delta.get("bgm_reason"),
            "choices": _sanitize_choices(
                _json_load(turn.choices_json, []),
                language=language,
                source=f"serialize_turn:{turn.id}",
            ),
            "image_url": self.image_url(turn.run_id, image_path)
            if image_path
            else None,
            "image_status": turn.image_status,
            "portrait_image_url": self.image_url(turn.run_id, portrait_image_path)
            if portrait_image_path
            else None,
            "portrait_status": turn.portrait_status,
            "created_at": turn.created_at.isoformat() if turn.created_at else None,
        }
        # 持ち物システム: この手番確定時点の所持品と、この手番で適用した変化。
        # 過去フレーム表示にそのまま使う
        if state_delta.get("inventory_enabled") and isinstance(
            state_delta.get("inventory"), dict
        ):
            result["inventory"] = public_inventory_view(state_delta)
            result["world_events_applied"] = [
                entry
                for entry in state_delta.get("world_events_applied") or []
                if isinstance(entry, dict)
            ]
        # 改変の代償: この手番確定時点の一覧と、この手番で発生・解決したもの
        if "reality_costs" in state_delta:
            result["reality_costs"] = public_reality_costs(state_delta)
            result["reality_costs_applied"] = [
                entry
                for entry in state_delta.get("reality_costs_applied") or []
                if isinstance(entry, dict)
            ]
        # romance ではターン確定時点の公開シミュ状態と攻略対象の様子を返す。
        # state_delta は当該ターン適用後の全 state のため、隠し好みは
        # public_sim_view で除外する
        sim_state = state_delta.get("sim")
        if isinstance(sim_state, dict) and sim_state:
            # epilogue はその手番時点のフラグを使う(runの現stateではなく)
            result["sim"] = public_sim_view(
                sim_state,
                turn.turn_number,
                epilogue=bool(state_delta.get("epilogue")),
            )
            partner_entry, _ = _romance_partner_visual_entry(
                list((turn_visual or {}).get("main_characters") or []),
                [],
                str(sim_state.get("partner_name") or ""),
            )
            note = str((partner_entry or {}).get("description") or "").strip()
            result["partner_note"] = note or None
            # 対面会話モードの 3D アバター向け。旧ターンや語彙外は None
            result["partner_expression"] = normalize_avatar_expression(
                state_delta.get("partner_expression")
            )
            result["partner_gesture"] = normalize_avatar_gesture(
                state_delta.get("partner_gesture")
            )
            # このターン確定時点の 3D モデル。着替えで切り替わった手番で FE が
            # run 全体の再取得を待たずにモデルを差し替えるために配信する
            turn_avatar_id = str(state_delta.get("companion_avatar_id") or "").strip()
            result["companion_avatar_id"] = turn_avatar_id or None
            result["companion_avatar_url"] = (
                avatar_file_url(turn_avatar_id) if turn_avatar_id else None
            )
            # このターン確定時点の攻略対象立ち絵。過去フレーム表示に使う
            partner_sprite = _stored_image(state_delta.get("partner_portrait_path"))
            result["partner_portrait_url"] = (
                self.image_url(turn.run_id, partner_sprite)
                if partner_sprite is not None
                else None
            )
            # この手番で立ち絵を描いたか、据え置いた理由。旧ターンは None
            result["partner_portrait_status"] = normalize_partner_portrait_status(
                state_delta.get("partner_portrait_status")
            )
            # このターン確定時点の背景。過去フレームを当時の場所・時間帯で見せる
            turn_background = _stored_image(state_delta.get("background_image_path"))
            result["background_image_url"] = (
                self.image_url(turn.run_id, turn_background)
                if turn_background is not None
                else None
            )
        return result

    async def update_run_settings(
        self,
        run_id: str,
        *,
        use_precise_reference: bool,
        enable_composite_scene: bool,
        respect_clothing_layers: bool | None = None,
        player_speech_style: str | None = None,
        player_speech_custom: str | None = None,
        partner_speech_style: str | None = None,
        image_model: str | None = None,
        companion_mode: bool | None = None,
        companion_avatar_id: str | None = None,
        inventory_enabled: bool | None = None,
        reality_cost_enabled: bool | None = None,
    ) -> dict[str, Any]:
        """実行中シナリオの画像設定と口調を更新する（次の手番から反映）。

        口調はプロンプト注入だけの設定なので、現実改変ルールと同じく手番を
        消費しない。None の項目は既存値を維持する。
        image_model は "default" で上書き解除(グローバル設定へ復帰)、
        モデル名で run 単位の上書きを設定する。
        """
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            state = _json_load(run.state_json, {})
            state["use_precise_reference"] = bool(use_precise_reference)
            state["enable_composite_scene"] = bool(enable_composite_scene)
            if respect_clothing_layers is not None:
                state["respect_clothing_layers"] = bool(respect_clothing_layers)
            if image_model == "default":
                state.pop("image_model_override", None)
            elif image_model in NOVELAI_IMAGE_MODELS:
                state["image_model_override"] = image_model
            if player_speech_style is not None:
                state["player_speech_style"] = normalize_speech_style(
                    player_speech_style
                )
            if player_speech_custom is not None:
                state["player_speech_custom"] = normalize_speech_custom(
                    player_speech_custom
                )
            if partner_speech_style is not None and isinstance(state.get("sim"), dict):
                state["sim"]["partner_speech_style"] = normalize_partner_speech_style(
                    partner_speech_style
                )
            # 対面会話モードは romance 専用。他プリセットでは無視する
            if companion_mode is not None and run.preset == "romance":
                state["companion_mode"] = bool(companion_mode)
            # 3D アバターは "none"(または空)で解除、ID で設定。None は据え置き
            if companion_avatar_id is not None and run.preset == "romance":
                if companion_avatar_id.strip() in {"", "none"}:
                    state.pop("companion_avatar_id", None)
                else:
                    state["companion_avatar_id"] = await _validate_companion_avatar(
                        companion_avatar_id
                    )
            # 持ち物システム。作品シナリオ(装備判定あり)では無視する。
            # OFF にしても所持品データは残し、再度 ON にすると復帰する
            if inventory_enabled is not None and not state.get("scenario_template_id"):
                state["inventory_enabled"] = bool(inventory_enabled)
                if state["inventory_enabled"] and not isinstance(
                    state.get("inventory"), dict
                ):
                    state["inventory"] = init_inventory_state()
            # 改変の代償。作品シナリオでは無視する。OFF にしても代償の記録は残し、
            # OFF の間は発生・結末への影響を止める
            if reality_cost_enabled is not None and not state.get(
                "scenario_template_id"
            ):
                state["reality_cost_enabled"] = bool(reality_cost_enabled)
            async with async_session_factory() as db:
                persisted = await db.get(AdventureRun, run.id)
                if persisted is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                persisted.state_json = json.dumps(state, ensure_ascii=False)
                persisted.updated_at = datetime.now()
                await db.commit()
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            # 最新 state を反映して返す
            run.state_json = json.dumps(state, ensure_ascii=False)
            return self._serialize_run(run, turns)

    async def update_reality_rules(
        self, run_id: str, rules: list[str]
    ) -> dict[str, Any]:
        """付与済みの現実改変ルールを丸ごと置き換える(手番は消費しない)。

        通常ゲームの属性付与と同じく、次のターンのプロンプトへ反映されるだけで
        物語は進まない。turn_count / status / AdventureTurn には触れないため、
        手番切れで失敗エンドになることもない。
        既に確定した外見(appearance_lock / sim["partner_appearance"])はここでは
        戻さない。ルールは以後の判定に効く世界設定で、確定済みの姿とは別管理。
        巻き戻しは対象手番のスナップショットを復元するため、その手番より後に
        ここで加えた変更は巻き戻しで失われる。
        """
        # 検証はロック取得前に済ませ、拒否時はDBに触れない
        normalized = _normalize_reality_rules(rules)
        if len(normalized) > _MAX_REALITY_RULES:
            raise AdventureError(
                "too_many_reality_rules",
                f"付与できる属性は{_MAX_REALITY_RULES}件までです",
            )
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            state = _json_load(run.state_json, {})
            previous = _normalize_reality_rules(state.get("reality_rules", []))
            state["reality_rules"] = normalized
            # 手番を使わずに足したルールは「宣言された手番」を持たない。次の手番で
            # 一度だけ世界へ反映させるため、新規分をここで控えておく
            # (ターン送信前に複数回 PATCH されても取りこぼさないよう既存分と併合)
            pending = _normalize_reality_rules(
                [
                    *state.get("pending_reality_rules", []),
                    *[rule for rule in normalized if rule not in previous],
                ]
            )
            # 反映前に削除されたルールは持ち越さない
            state["pending_reality_rules"] = [
                rule for rule in pending if rule in normalized
            ]
            async with async_session_factory() as db:
                persisted = await db.get(AdventureRun, run.id)
                if persisted is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                persisted.state_json = json.dumps(state, ensure_ascii=False)
                persisted.updated_at = datetime.now()
                await db.commit()
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            run.state_json = json.dumps(state, ensure_ascii=False)
            return self._serialize_run(run, turns)

    async def pay_reality_cost(self, run_id: str, cost_id: str) -> dict[str, Any]:
        """romance の代償(請求)を所持金から支払う(手番は消費しない)。

        update_reality_rules と同じく state だけを書き換える。巻き戻しは対象手番の
        スナップショットを復元するため、その手番より後の支払いは巻き戻しで失われる。
        """
        async with self._run_locks[run_id]:
            run = await self.get_run_orm(run_id, with_turns=True)
            state = _json_load(run.state_json, {})
            if run.status != "active" or state.get("epilogue"):
                raise AdventureError("run_completed", "このシナリオは終了しています")
            if not reality_cost_enabled(state):
                raise AdventureError(
                    "reality_cost_disabled", "改変の代償が無効になっています"
                )
            try:
                pay_reality_bill(state, cost_id, turn_number=run.turn_count)
            except RealityCostError as error:
                raise AdventureError(error.code, str(error)) from error
            async with async_session_factory() as db:
                persisted = await db.get(AdventureRun, run.id)
                if persisted is None:
                    raise AdventureError(
                        "run_not_found", "アドベンチャーが見つかりません"
                    )
                persisted.state_json = json.dumps(state, ensure_ascii=False)
                persisted.updated_at = datetime.now()
                await db.commit()
            turns = sorted(run.turns, key=lambda item: item.turn_number)
            run.state_json = json.dumps(state, ensure_ascii=False)
            return self._serialize_run(run, turns)

    async def preview_turn_prompts(
        self,
        run_id: str,
        *,
        user_input: str,
        input_kind: str,
        gift_id: str | None = None,
        item_action: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """次の手番で送られるプロンプトを、LLMを呼ばずに組み立てて返す。

        ENABLE_PROMPT_PREVIEW が有効なときだけ使える確認用の機能。
        state は書き換えず(コピー上で組み立てる)、手番も消費しない。
        ビジュアル呼び出しの user prompt に入る narrative はこの手番の生成結果
        なので、プレビューでは占位文字列になる(narrative_is_placeholder=True)。
        画像工程は state["last_image_prompt"] を使って組み立てるため、
        「いまの場面のタグで生成したら何が送られるか」を示す。
        """
        if not settings.enable_prompt_preview:
            raise AdventureError(
                "prompt_preview_disabled", "プロンプトプレビューは無効です"
            )
        run = await self.get_run_orm(run_id, with_turns=True)
        # 宣言の追記や未反映付与の取り出しが走るため、必ずコピー上で組み立てる
        state = copy.deepcopy(_json_load(run.state_json, {}))
        epilogue = bool(state.get("epilogue"))
        outfit_options = await self._companion_outfit_options(run, state)
        contexts = self._build_turn_contexts(
            run,
            state,
            user_input=user_input,
            input_kind=input_kind,
            gift_id=gift_id,
            epilogue=epilogue,
            outfit_options=outfit_options,
            item_action=item_action,
            recent_talk=await self._recent_chat_for_run(run),
        )
        romance = contexts.romance_sim is not None
        turn_user_prompt = json.dumps(contexts.turn_context, ensure_ascii=False)
        # 本文と判定を 1 回で生成する構成では、本文のプロンプトに判定の指示が続く
        # (判定だけの呼び出しは送らず、絵の状態は最初の「絵を描く」で作る)
        single_call = novelai_aux_text_limited()
        narrative_user_prompt = _turn_user_prompt(
            contexts.turn_context, single_call=single_call
        )
        narrative_placeholder = (
            "(この手番の本文がここに入ります。物語生成の結果なので事前には確定しません)"
        )
        romance_partner = (
            {
                "name": str((contexts.romance_sim or {}).get("partner_name") or ""),
                "appearance": str(
                    (contexts.romance_sim or {}).get("partner_appearance") or ""
                ),
                "identity_tags": contexts.partner_identity_tags or None,
            }
            if romance
            else None
        )
        result: dict[str, Any] = {
            "input_kind": contexts.input_kind,
            "narrative": {
                "system": self._narrative_system_prompt(
                    run.language,
                    narration_voice=contexts.narration_voice,
                    narration_pronoun=contexts.narration_pronoun,
                    speech_rule=contexts.speech_rule,
                    romance=romance,
                    script_names=contexts.script_names,
                    wardrobe=bool(contexts.outfit_options),
                    inventory=contexts.inventory_enabled,
                    reality_cost=contexts.reality_cost_enabled,
                    data_section=self._turn_data_section(
                        run.language,
                        look_clothing_allowed=contexts.template is None,
                        look_appearance_allowed=contexts.appearance_update_allowed,
                        **self._resolution_options(contexts, generate_clues=True),
                    )
                    if single_call
                    else "",
                ),
                "user": narrative_user_prompt,
            },
            "resolution": {
                "system": self._resolution_system_prompt(
                    run.language,
                    narration_voice=contexts.narration_voice,
                    narration_pronoun=contexts.narration_pronoun,
                    romance=romance,
                    companion=contexts.script_names is not None,
                    outfit_keys=tuple(
                        str(option["key"]) for option in contexts.outfit_options
                    ),
                    inventory=contexts.inventory_enabled,
                    reality_patch=contexts.input_kind == "reality_alter",
                    work=contexts.input_kind == "work",
                    reality_cost=contexts.reality_cost_enabled,
                    reality_cost_due=contexts.reality_cost_source is not None,
                ),
                "user": turn_user_prompt,
            },
            "visual": {
                "system": self._visual_system_prompt(
                    run.language,
                    respect_clothing_layers=bool(state.get("respect_clothing_layers")),
                    romance=romance,
                    inventory_worn=bool(
                        contexts.visual_turn_context.get("worn_inventory_items")
                    ),
                ),
                "user": _visual_user_payload(
                    narrative=narrative_placeholder,
                    turn_context=contexts.visual_turn_context,
                    previous_visual=state.get("visual_state", {}),
                    appearance_lock=contexts.appearance_lock,
                    previous_image_tags=state.get("last_image_prompt"),
                    romance_partner=romance_partner,
                    identity_tags=contexts.identity_tags,
                ),
                "narrative_is_placeholder": True,
            },
            "image": await self._preview_image_prompts(run, state),
        }
        return result

    async def _preview_image_prompts(
        self, run: AdventureRun, state: dict[str, Any]
    ) -> dict[str, Any] | None:
        """いまの場面タグで画像生成したときに実際に送られる文字列を組み立てる。

        LLMを呼ばないよう、state["last_image_prompt"] を prompt_override として
        渡す(None を渡すと画像タグ生成のLLM呼び出しが走るため)。
        """
        stored = state.get("last_image_prompt")
        if not isinstance(stored, dict):
            return None
        try:
            override = AdventureImagePromptOutput.model_validate(stored)
        except ValidationError:
            return None
        (
            image_prompt,
            _outfit_changed,
            nsfw_mode,
            use_precise_reference,
            extra_negative,
            _raw,
        ) = await self._prepare_image_prompt(
            run,
            state,
            redraw_from_reference=False,
            prompt_override=override,
            turn_number=run.turn_count,
        )
        scene_prompt = enhance_prompt_for_novelai(
            _compose_scene_base_tags(image_prompt) + _SCENE_PROMPT_SUFFIX,
            nsfw_mode=nsfw_mode,
        )
        player_prompt = enhance_prompt_for_novelai(
            image_prompt.player_tags + _PLAYER_PROMPT_SUFFIX,
            nsfw_mode=nsfw_mode,
        )
        npc_prompts = [
            enhance_prompt_for_novelai(
                npc_prompt + _NPC_PROMPT_SUFFIX, nsfw_mode=nsfw_mode
            )
            for npc_prompt in image_prompt.npc_tags[:3]
        ]
        provider = resolve_image_provider()
        # 送信経路と同じサフィックス選択（V5のみ透過背景）になるようモデルを解決する
        preview_image_model: str | None = None
        if provider == "novelai":
            preview_image_model = await self._resolve_image_model(nsfw_mode, state)
        # 対面会話モードでは攻略対象の立ち絵だけを描くため、そのプロンプトも示す
        partner_tags = self._partner_portrait_tags_from_state(
            state, npc_tags=list(image_prompt.npc_tags)
        )
        payload = {
            "scene_prompt": scene_prompt,
            "player_prompt": player_prompt,
            "npc_prompts": npc_prompts,
            "portrait_prompt": build_portrait_prompt(
                image_prompt.player_tags,
                preview_image_model,
                nsfw_mode=nsfw_mode,
            ),
            "partner_prompt": build_portrait_prompt(
                partner_tags,
                preview_image_model,
                nsfw_mode=nsfw_mode,
            )
            if partner_tags
            else "",
            "companion_mode": bool(state.get("companion_mode"))
            and run.preset == "romance",
            "negative_prompt": merge_negative_prompt(
                settings.novelai_negative_prompt, extra_negative or ""
            ),
            "nsfw_mode": nsfw_mode,
            "use_precise_reference": use_precise_reference,
            "image_provider": provider,
        }
        if _nanogpt_draws_from_text(provider):
            # 送信経路と同じく、場面と人物のタグを 1 本にまとめた形を示す
            payload["scene_prompt"] = build_nanogpt_image_prompt(
                scene_prompt,
                _scene_character_frames(
                    image_prompt, player_prompt=player_prompt, nsfw_mode=nsfw_mode
                ),
                nanogpt_image_model(),
            )
            payload["negative_prompt"] = ""
        elif provider != "novelai":
            # 非NovelAIはキャラクター枠を持たず、送信経路と同じ関数で
            # 1本に畳んだプロンプトを送る。negative prompt も送られない
            payload["scene_prompt"] = _flatten_scene_prompt(
                scene_prompt, player_prompt, npc_prompts
            )
            payload["negative_prompt"] = ""
        return payload

    def _serialize_run(
        self,
        run: AdventureRun,
        turns: list[AdventureTurn],
        *,
        include_snapshot: bool = True,
    ) -> dict[str, Any]:
        state = _json_load(run.state_json, {})
        opening_image_path = self._opening_image_path(run, state)
        opening_portrait_path = self._opening_portrait_path(run, state)
        serialized_turns = []
        effective_image_path = opening_image_path
        effective_portrait_path = opening_portrait_path
        for turn in turns:
            serialized_turn = self._serialize_turn(
                turn,
                effective_image_path,
                effective_portrait_path,
                language=run.language,
            )
            serialized_turns.append(serialized_turn)
            if turn.image_path:
                effective_image_path = Path(turn.image_path)
            if turn.portrait_image_path:
                effective_portrait_path = Path(turn.portrait_image_path)
        response = {
            "id": run.id,
            "source_session_id": run.source_session_id,
            "source_history_id": run.source_history_id,
            "source_prompt_expander_entry_id": getattr(
                run, "source_prompt_expander_entry_id", None
            ),
            "preset": run.preset,
            "scenario_template_id": state.get("scenario_template_id"),
            "title": run.title,
            "objective": run.objective,
            "setting": state.get("setting", ""),
            "constraints": _json_load(run.constraints_json, []),
            "status": run.status,
            "epilogue": bool(state.get("epilogue")),
            # 手番0への巻き戻しは開幕スナップショットを持つ run だけ可能
            "can_rewind_to_opening": bool(getattr(run, "opening_state_json", None)),
            "turn_count": run.turn_count,
            "max_turns": run.max_turns,
            "remaining_turns": max(0, run.max_turns - run.turn_count),
            "ending_title": run.ending_title,
            "ending_summary": run.ending_summary,
            "clues": state.get("clues", []),
            "reality_rules": state.get("reality_rules", []),
            "milestones": state.get("milestones", []),
            "completed_milestones": state.get("completed_milestones", []),
            "visual_state": _sanitize_visual_state(state.get("visual_state")),
            "opening_narrative": state.get("opening_narrative", ""),
            "opening_image_url": self.image_url(run.id, opening_image_path),
            # BGM は semantic key のみ返す。旧 run は None でフロントが daily に倒す
            "bgm": state.get("bgm"),
            "bgm_reason": state.get("bgm_reason"),
            "opening_bgm": state.get("opening_bgm"),
            "opening_bgm_reason": state.get("opening_bgm_reason"),
            "choices": _sanitize_choices(
                state.get("choices", []),
                language=run.language,
                source=f"serialize_run:{run.id}",
            ),
            "current_image_url": self.image_url(run.id, Path(run.current_image_path)),
            "current_image_prompt": state.get("last_image_prompt"),
            # 旧 run でキー未設定なら OFF（意図しない Anlas 消費を防ぐ）
            "use_precise_reference": bool(state.get("use_precise_reference")),
            # 旧 run でキー未設定なら合成モード扱い（current_image_path に既に合成画像が入っている）
            "enable_composite_scene": bool(state.get("enable_composite_scene", True)),
            "respect_clothing_layers": bool(state.get("respect_clothing_layers")),
            # run 単位の NovelAI 画像モデル上書き。null ならグローバル設定に従う
            "image_model_override": str(state.get("image_model_override") or "")
            or None,
            # 環境変数由来のグローバル設定。通常ゲームは session stats 経由で受け取るが
            # Adventure はそこを見ないため、run のペイロードへ載せる
            "enable_prompt_preview": bool(settings.enable_prompt_preview),
            # 旧 run は既定の二人称・「僕」へ倒す
            "narration_voice": normalize_narration_voice(state.get("narration_voice")),
            "narration_pronoun": normalize_narration_pronoun(
                state.get("narration_pronoun")
            ),
            # 旧 run は既定の丁寧語へ倒す
            "player_speech_style": normalize_speech_style(
                state.get("player_speech_style")
            ),
            "player_speech_custom": normalize_speech_custom(
                state.get("player_speech_custom")
            ),
            # 対面会話モード(romance 専用)。旧 run・他プリセットは OFF
            "companion_mode": run.preset == "romance"
            and bool(state.get("companion_mode")),
            # 対面会話モードで描く 3D アバター(未設定は null。URL は DB を引かない)
            "companion_avatar_id": _companion_avatar_id(run, state),
            "companion_avatar_url": (
                avatar_file_url(_companion_avatar_id(run, state) or "")
                if _companion_avatar_id(run, state)
                else None
            ),
            "background_image_url": (
                self.image_url(run.id, Path(run.background_image_path))
                if getattr(run, "background_image_path", None)
                else None
            ),
            "portrait_image_url": (
                self.image_url(run.id, Path(run.portrait_image_path))
                if getattr(run, "portrait_image_path", None)
                else None
            ),
            "opening_portrait_url": (
                self.image_url(run.id, opening_portrait_path)
                if opening_portrait_path
                else None
            ),
            # 持ち物システム。無効な run は null(データが残っていても配信しない)
            "inventory_enabled": bool(state.get("inventory_enabled")),
            "inventory": public_inventory_view(state)
            if state.get("inventory_enabled")
            else None,
            "npc_states": public_npc_states(state)
            if state.get("inventory_enabled")
            else None,
            # 改変の代償。一度も ON にしていない run は null
            "reality_cost_enabled": reality_cost_enabled(state),
            "reality_costs": public_reality_costs(state)
            if "reality_costs" in state or reality_cost_enabled(state)
            else None,
            "turns": serialized_turns,
            # NovelAI で描く操作を待っている絵(描く順)。無ければ空
            "pending_image_steps": _pending_image_steps(state),
            # 絵のためのタグがまだ無い(最初の「描く」が場面を読み取ってから描く)。
            # このとき描く順は見込みで、読み取ったあとに変わることがある
            "pending_images_unread": bool(_pending_image_steps(state))
            and _pending_prompt_unread(state.get("pending_images")),
            # 開幕が生成待ち(恋愛シミュレーションの「物語を始める」を待っている)
            "opening_pending": _opening_pending(state),
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "updated_at": run.updated_at.isoformat() if run.updated_at else None,
        }
        # romance の sim は hidden_preferences を除いた公開ビューだけ返す
        sim_state = state.get("sim")
        if run.preset == "romance" and isinstance(sim_state, dict):
            response["sim"] = public_sim_view(
                sim_state, run.turn_count, epilogue=bool(state.get("epilogue"))
            )
            # 開幕フレーム(手番0)の表示用。開始値は定数から再構成する
            response["opening_sim"] = opening_sim_view(sim_state)
            partner_portrait = _stored_image(state.get("partner_portrait_path"))
            response["partner_portrait_url"] = (
                self.image_url(run.id, partner_portrait)
                if partner_portrait is not None
                else None
            )
            opening_partner = _stored_image(state.get("opening_partner_portrait_path"))
            response["opening_partner_portrait_url"] = (
                self.image_url(run.id, opening_partner)
                if opening_partner is not None
                else None
            )
            # 最新手番で立ち絵を描いたか、据え置いた理由。旧 run は None
            response["partner_portrait_status"] = normalize_partner_portrait_status(
                state.get("partner_portrait_status")
            )
        if include_snapshot:
            response["snapshot"] = _json_load(run.snapshot_json, {})
        return response


adventure_service = AdventureService()

# キャラチャット(adventure 種)が run の状態を LLM 向けに整形するときに共用する
sanitize_visual_state = _sanitize_visual_state
speech_rule_from_state = _speech_rule_from_state
romance_partner_visual_entry = _romance_partner_visual_entry
