"""
ゲームサービス

着せ替えゲームのコアロジックを実装。
ComfyUI (画像生成) + LiteLLM (画像説明・心境生成) を統合。
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import random
import uuid
import zlib
from collections.abc import (
    AsyncGenerator,
    AsyncIterator,
    Awaitable,
    Callable,
    Sequence,
)
from dataclasses import dataclass, field, replace
from typing import Any

from ..consts.language import normalize_language
from ..consts.nanogpt import NANOGPT_EDIT_REFERENCE_NOTE
from ..consts.novelai_models import (
    resolve_user_image_model,
    supports_character_references,
)
from ..consts.play_limits import REALITY_ATTRIBUTE_PREFIX
from ..consts.prompt_expander import MAX_CHARACTER_PROMPTS_V45, max_character_prompts
from ..consts.session_request import (
    REQUEST_EVALUATION_FAILED,
    REQUEST_EVALUATION_PENDING,
)
from ..databases.base import async_session_factory
from ..databases.character_repo import (
    fetch_latest_character_states,
    fetch_protagonist_session_character,
    latest_history_has_character_states,
)
from ..models import (
    CRITICAL_POINTS,
    DIFFICULTY_PRESETS,
    PENDING_TEXT_FEELING,
    PENDING_TEXT_REQUEST,
    Character,
    CriticalPointEvent,
    PersistedSession,
    SessionStats,
)
from ..settings.config import BASE_DIR, settings
from .achievement_classifier import (
    classify_for_achievement,
    classify_for_achievement_by_rule,
)
from .achievements import (
    ACHIEVEMENTS,
    check_achievement,
    check_achievements,
    get_global_stats,
    get_user_achievements,
    save_user_achievement,
    update_achievement_counts,
)
from .action_prompts import (
    build_action_image_edit_prompt,
    build_action_prompt,
    get_action_image_edit_system_prompt,
    get_action_novelai_prompt_generation_system,
)
from .adult_content_guard import (
    ADULT_IMAGE_SENTENCE,
    ADULT_IMAGE_TAG,
    MINOR_NEGATIVE_TAGS,
    MinorMarkerError,
    find_minor_markers,
)
from .anlas_service import get_anlas_balance
from .aux_text_routing import aux_text_generation, aux_text_scope
from .character_service import (
    CHARACTER_STATS_DEFAULTS,
    StageCharacter,
    TurnTargets,
    apply_stage_positions,
    attach_stage_negatives,
    build_character_states,
    build_novelai_characters_section,
    build_session_characters_prompt_section,
    build_stage_roster,
    extract_protagonist_tags_from_history,
    keep_bystander_looks,
    load_session_characters_for_prompt,
    looks_by_id,
    parse_character_states,
    parse_declared_targets,
    ref_to_stage_index,
    resolve_turn_targets,
    upsert_protagonist_session_character,
    with_protagonist_look,
)
from .character_service import (
    resolve_protagonist_image_identity as _resolve_protagonist_image_identity,
)
from .characters import character_manager
from .clothing_layers import (
    append_clothing_layer_feeling_rule,
    append_clothing_layer_image_rule,
    append_worn_under_layers,
    clothing_layer_negative_suffix,
    ensure_characters_worn_under_layers,
    ensure_worn_under_layers,
    merge_inventory,
    merge_negative_prompt,
    split_json_worn_under_layers,
    split_worn_under_layers,
    strip_characters_worn_under_layers,
    strip_worn_under_layers_for_image,
)
from .comfy import ComfyUIClient
from .cost_tracker import CostTracker, begin_cost_tracking, record_cost
from .custom_sessions import (
    load_custom_session_metadata,
    preset_session_images_dir,
    save_custom_session_metadata,
)
from .endings import judge_ending
from .gender_congruence import (
    GenderCongruenceResult,
    evaluate_gender_congruence,
    is_gender_aware_feeling_mode,
    normalize_feeling_mode,
    should_use_congruence_llm,
)
from .history_context import (
    build_history_context,
    clamp_history_lookback_count,
    resolve_history_lookback_enabled,
)
from .image_generation import ImageGenerationService, image_service
from .image_only_prompts import (
    IMAGE_ONLY_TEXT_TO_IMAGE_RULE,
    build_image_only_edit_prompt,
    build_image_only_generate_prompt,
    get_image_only_edit_system_prompt,
    get_image_only_generate_system_prompt,
)
from .image_paths import resolve_stored_image_path
from .litellm_client import LiteLLMClientError
from .llm_json import strip_code_fence
from .llm_service import (
    LLMServiceError,
    LLMTextFilteredError,
    collect_text_failures,
    filtered_text_raises,
    llm_service,
    note_text_failure,
)
from .lmstudio_config import lmstudio_adult_note_scope
from .memory_prompts import build_memory_priority_instruction
from .preset_sessions import (
    PresetSessionError,
    load_preset_play_source,
    portrait_png_bytes,
)
from .prompts import (
    FEELING_SYSTEM_PROMPT,
    build_enhanced_feeling_prompt,
    build_feeling_prompt,
    build_observer_feeling_prompt,
    build_request_feeling_prompt,
    enhance_prompt_for_novelai,
    get_critical_speech,
)
from .providers import (
    Provider,
    image_generation_needs_click,
    image_prompt_chain_enabled,
    nanogpt_prompt_chain_enabled,
    novelai_aux_text_limited,
    novelai_judge_text_limited,
    novelai_main_text_limited,
    novelai_tag_text_limited,
    resolve_image_provider,
)
from .reality_prompts import (
    build_reality_edit_prompt,
    build_reality_feeling_prompt,
    get_reality_edit_system_prompt,
)
from .self_mode_prompts import build_self_mode_feeling_prompt
from .session import session_store
from .session_request_service import (
    RequestReaction,
    experience_feeling_context,
    experience_image_context,
    feeling_context,
    is_fulfilled,
    previous_satisfaction,
    scored_evaluations,
    session_request_service,
    turns_remaining,
)
from .settings_service import settings_service
from .tag_classifier import TransformationTags
from .tag_classifier_jev import resolve_tags

logger = logging.getLogger(__name__)

# Position mapping for multi-character V4 prompt
_POSITION_MAP: dict[str, tuple[float, float]] = {
    "center": (0.5, 0.5),
    "left": (0.3, 0.5),
    "right": (0.7, 0.5),
}


def _parse_novelai_prompt_json(
    raw_response: str,
) -> tuple[str, list[dict]] | None:
    """Parse LLM response into (scene_prompt, characters_list).

    Supports two formats:
    - Single character: {"character": "...", "scene": "..."}
    - Multiple characters: {"characters": [{"tags": "...", "position": "center"}, ...], "scene": "..."}

    Returns None if parsing fails.
    """
    # 衣装レイヤーの WORN_UNDER_LAYERS が JSON の後ろや中に混ざると読めないため、
    # 先に取り出して主人公のタグに戻す。JSON の後ろの余分な閉じ波括弧などは読み飛ばす
    body, inventory = split_json_worn_under_layers(strip_code_fence(raw_response))
    parsed, _end = json.JSONDecoder().raw_decode(body)
    if not isinstance(parsed, dict):
        return None
    scene_prompt = parsed.get("scene", "").strip()
    if not scene_prompt:
        return None

    # Multi-character format: {"characters": [...], "scene": "..."}
    characters_list = parsed.get("characters")
    if isinstance(characters_list, list) and len(characters_list) > 0:
        entries = [
            (index, entry)
            for index, entry in enumerate(characters_list)
            if isinstance(entry, dict)
        ]
        # 登場人物一覧の ref（"C1" など）が付いていればそれで人物に対応付ける。
        # 付いていない出力（古い形式）は従来どおり配列の順番を使う
        use_refs = any(
            ref_to_stage_index(entry.get("ref")) is not None for _, entry in entries
        )
        seen: set[int] = set()
        result_chars = []
        for index, char_entry in entries:
            tags = str(char_entry.get("tags") or "").strip()
            if not tags:
                continue
            stage_index: int | None = index
            if use_refs:
                stage_index = ref_to_stage_index(char_entry.get("ref"))
                if stage_index is not None and stage_index in seen:
                    stage_index = None
            if stage_index is not None:
                seen.add(stage_index)
            pos_name = char_entry.get("position", "center")
            position = _POSITION_MAP.get(pos_name, (0.5, 0.5))
            # stage_index: 登場人物一覧の何番目か（一覧外の人物は None）
            result_chars.append(
                {"prompt": tags, "position": position, "stage_index": stage_index}
            )
        if use_refs:
            # 上限で切り詰めるときに一覧外の人物から落ちるよう、一覧の順に並べる
            result_chars.sort(
                key=lambda c: (c["stage_index"] is None, c["stage_index"] or 0)
            )
        if result_chars:
            logger.info(
                "Multi-character prompt parsed: %d characters, refs=%s, scene_len=%d",
                len(result_chars),
                use_refs,
                len(scene_prompt),
            )
            return scene_prompt, _with_protagonist_inventory(result_chars, inventory)

    # Single character format: {"character": "...", "scene": "..."}
    char_prompt = parsed.get("character", "").strip()
    if char_prompt:
        return scene_prompt, _with_protagonist_inventory(
            [{"prompt": char_prompt, "position": (0.5, 0.5), "stage_index": 0}],
            inventory,
        )

    return None


def _with_protagonist_inventory(characters: list[dict], inventory: str) -> list[dict]:
    """JSON から取り出した WORN_UNDER_LAYERS を主人公（いなければ先頭）のタグに戻す。"""
    if not inventory or not characters:
        return characters
    target = next((c for c in characters if c["stage_index"] == 0), characters[0])
    visual, existing = split_worn_under_layers(target["prompt"])
    target["prompt"] = append_worn_under_layers(
        visual, merge_inventory(existing, inventory)
    )
    return characters


def _raise_if_minor_markers(*texts: str | None) -> None:
    """成人向けの場面の姿・指示に未成年を思わせる目印があれば止める。"""
    markers = find_minor_markers(*texts)
    if markers:
        logger.warning("Adult scene blocked: minor markers=%s", markers)
        raise MinorMarkerError(
            "姿や指示に子どもを思わせる要素があるため、この場面は描きません"
        )


def _append_tag(prompt: str, tag: str) -> str:
    """タグ列の末尾にタグを足す（既にあれば足さない）。"""
    text = (prompt or "").strip().rstrip(",").strip()
    if tag in (token.strip() for token in text.split(",")):
        return text
    return f"{text}, {tag}" if text else tag


def _with_adult_image_safeguards(
    payload: _ImagePayload, *, is_novelai: bool
) -> _ImagePayload:
    """成人向けの場面の画像を成人に寄せる（成人のタグと、子どもを示す語のネガティブ）。"""
    api_characters = payload.api_characters
    if is_novelai:
        api_prompt = _append_tag(payload.api_prompt, ADULT_IMAGE_TAG)
        if api_characters:
            api_characters = [
                {**char, "prompt": _append_tag(char["prompt"], ADULT_IMAGE_TAG)}
                if isinstance(char.get("prompt"), str)
                else char
                for char in api_characters
            ]
    else:
        api_prompt = f"{payload.api_prompt.rstrip()} {ADULT_IMAGE_SENTENCE}".strip()
    return replace(
        payload,
        api_prompt=api_prompt,
        api_characters=api_characters,
        negative_prompt=merge_negative_prompt(
            payload.negative_prompt, MINOR_NEGATIVE_TAGS
        ),
    )


def _pending_cost_event(
    tracker: CostTracker, emitted_usd: float
) -> tuple[StreamEvent | None, float]:
    """前回通知した以降に記録された API 料金があれば cost イベントにして返す。"""
    delta = tracker.total_usd - emitted_usd
    if delta > 0:
        return StreamEvent(type="cost", data={"cost_usd": delta}), tracker.total_usd
    return None, emitted_usd


class GameServiceError(RuntimeError):
    """ゲームサービスエラー。`code` はルーターが HTTP の detail.error に写す。"""

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class StreamEvent:
    """ストリーミングイベント"""

    type: str  # "text", "image", "stats", "tags", "critical", "ending", "complete", "error"
    data: dict


# =============================================================================
# パラメータ計算 (T015)
# =============================================================================

# 露出度別の基本開花度増加値
BASE_CORRUPTION_EXPOSURE = {
    "high": 8,
    "medium": 4,
    "low": 2,
}

# 衣装カテゴリ別の追加開花度
BASE_CORRUPTION_CATEGORY = {
    "underwear": 5,  # 下着系は高い
    "swimsuit": 4,  # 水着系
    "cosplay": 3,  # コスプレ系
    "maid": 2,  # メイド系
    "gothic_lolita": 2,  # ゴスロリ
    "sports": 1,  # スポーツ系
    "uniform": 1,  # 制服系
    "dress": 1,  # ドレス系
    "other": 1,  # その他
}

# 順応度変化の衣装カテゴリマッピング
ADAPTATION_BY_CATEGORY = {
    "maid": 3,
    "gothic_lolita": 3,
    "dress": 2,
    "cosplay": 2,
    "uniform": 1,
    "sports": 1,
    "swimsuit": -1,
    "underwear": -2,
    "other": 0,
}

# 新計算方式(new)の開花度倍率（難易度別）。
# 従来方式(legacy)より小さくし、変身を重ねても開花度が緩やかに増える。
# これにより resistance_limit (変身15回かつ開花度50未満) が到達可能になる。
BLOOM_MULTIPLIER_NEW = {
    "easy": 0.35,
    "normal": 0.6,
    "hard": 0.9,
}

# 立ち絵再生成の構図基準。変身後は女性想定のため女性立ち絵を固定で使う
STANDING_PORTRAIT_REFERENCE_CHARACTER_ID = "char2"

# 立ち絵構図を固定するDanbooru系タグ。プロバイダ共通で付与する
STANDING_PORTRAIT_COMPOSITION_TAGS = (
    "solo, full body, standing, looking at viewer, arms at sides, "
    "straight-on, feet visible, simple background, white background"
)

# 立ち絵では避けたい構図・トリミング
STANDING_PORTRAIT_NEGATIVE_PROMPT = (
    "cropped, close-up, upper body, portrait, bust shot, cowboy shot, "
    "out of frame, cut off, multiple views, sitting, from behind, "
    "complex background, scenery"
)


def clamp(value: int, min_val: int, max_val: int) -> int:
    """値を範囲内にクランプ"""
    return max(min_val, min(max_val, value))


def calculate_parameter_change(
    tags: TransformationTags,
    stats: SessionStats,
    bloom_calc_method: str = "legacy",
    gender_discomfort: bool = True,
) -> tuple[int, int, int]:
    """パラメータ変化量を計算する

    Args:
        tags: 変身タグ
        stats: 現在のセッション統計
        bloom_calc_method: 開花度増分の計算方式 ("legacy" | "new")
        gender_discomfort: False のとき性別適合服装として開花増分を 0 にする

    Returns:
        (bloom_delta, shame_delta, adaptation_delta) のタプル
    """
    # 難易度設定を取得
    preset = DIFFICULTY_PRESETS.get(stats.difficulty, DIFFICULTY_PRESETS["normal"])

    # 開花度計算
    base_bloom = BASE_CORRUPTION_EXPOSURE.get(tags.exposure_level, 4)
    category_bloom = BASE_CORRUPTION_CATEGORY.get(tags.costume_category, 1)
    bloom_base = base_bloom + category_bloom

    # 羞恥心が高いほど堕落しやすい（50を基準）
    shame_factor = stats.shame / 50.0

    if bloom_calc_method == "new":
        # 新計算方式: 羞恥による増幅を上限1.0に抑え、専用の緩やかな倍率を適用する。
        # 変身回数を重ねても開花度が過度に上がらず、抵抗ルートが成立し得る。
        shame_factor = min(shame_factor, 1.0)
        bloom_multiplier = BLOOM_MULTIPLIER_NEW.get(
            stats.difficulty, BLOOM_MULTIPLIER_NEW["normal"]
        )
    else:
        # 従来方式(legacy): 難易度倍率をそのまま適用する。
        bloom_multiplier = preset.bloom_multiplier

    bloom_raw = int(bloom_base * shame_factor)
    bloom_delta = int(bloom_raw * bloom_multiplier)

    # 羞恥心変化（ランダム要素あり）
    shame_delta = random.randint(-5, 10)

    # 順応度計算
    adaptation_raw = ADAPTATION_BY_CATEGORY.get(tags.costume_category, 0)
    adaptation_delta = int(adaptation_raw * preset.adaptation_multiplier)

    # 元性別と違和感のない服装: 開花は増やさない。羞恥の大幅増も抑える
    if not gender_discomfort:
        bloom_delta = 0
        shame_delta = min(shame_delta, 0)

    return bloom_delta, shame_delta, adaptation_delta


def apply_parameter_change(
    stats: SessionStats,
    bloom_delta: int,
    shame_delta: int,
    adaptation_delta: int,
) -> SessionStats:
    """パラメータ変化を適用する

    Args:
        stats: 現在のセッション統計
        bloom_delta: 開花度変化量
        shame_delta: 羞恥心変化量
        adaptation_delta: 順応度変化量

    Returns:
        更新されたセッション統計（新しいインスタンス）
    """
    new_bloom = clamp(stats.bloom + bloom_delta, 0, 100)
    new_shame = clamp(stats.shame + shame_delta, 0, 100)
    new_adaptation = clamp(stats.adaptation + adaptation_delta, -50, 50)

    return SessionStats(
        session_id=stats.session_id,
        bloom=new_bloom,
        shame=new_shame,
        adaptation=new_adaptation,
        passed_critical_points=stats.passed_critical_points.copy(),
        difficulty=stats.difficulty,
        nsfw_mode=stats.nsfw_mode,
        enable_prompt_preview=stats.enable_prompt_preview,
    )


def reality_parameter_boost() -> tuple[int, int, int]:
    """現実改変の追加変化量 (bloom, shame, adaptation)。開花を大きく上げ、羞恥と順応を揺さぶる。"""
    return random.randint(5, 15), 5 + random.randint(-2, 2), random.randint(-3, 3)


def check_critical_point(
    old_bloom: int,
    new_bloom: int,
    passed_critical_points: list[int],
) -> CriticalPointEvent | None:
    """臨界点イベントをチェックする

    Args:
        old_bloom: 変化前の開花度
        new_bloom: 変化後の開花度
        passed_critical_points: 既に通過した臨界点リスト

    Returns:
        発火した臨界点イベント、なければNone
    """
    for cp in CRITICAL_POINTS:
        threshold = cp.threshold
        # 閾値を新たに超えた場合のみ発火
        if (
            old_bloom < threshold <= new_bloom
            and threshold not in passed_critical_points
        ):
            return cp
    return None


# =============================================================================
# 手番の入力と解決済みコンテキスト
# =============================================================================


@dataclass(frozen=True)
class PlayTurnRequest:
    """play_with_stream の引数をまとめたもの（routes の PlayStreamRequest と同じ項目）。"""

    session_id: str | None
    character_id: str | None
    character_image: str | None
    instruction: str
    base_history_id: str | None = None
    costume_image: str | None = None
    transformation_type: str = "costume"
    mask_image: str | None = None
    mask_id: str | None = None
    inpaint_strength: float | None = None
    inpaint_noise: float | None = None
    negative_prompt: str | None = None
    prompt_override: str | None = None
    nsfw_mode_override: bool | None = None
    difficulty_override: str | None = None
    language_override: str | None = None
    character_references: list[dict] | None = None
    instruction_type: str | None = None
    seed: int | None = None
    enable_surroundings_image: bool = False
    surroundings_include_people: bool = False
    clothing_color_consistency: bool = False
    enable_multiple_people: bool = False
    use_character_panel: bool = True
    use_memory: bool = False
    respect_clothing_layers: bool = False
    use_play_memory: bool = False
    use_history_lookback: bool | None = None
    image_only_text_to_image: bool = False

    @property
    def prompt_override_text(self) -> str:
        return (self.prompt_override or "").strip()

    @property
    def is_reality(self) -> bool:
        return self.transformation_type == "reality"

    @property
    def multi_character_panel(self) -> bool:
        """人物パネル（session_character）をプロンプトへ反映するか。"""
        return self.enable_multiple_people and self.use_character_panel


@dataclass
class TurnContext:
    """1 手番の実行に必要な解決済みの状態（セッション・設定・入力のデコード結果）。"""

    request: PlayTurnRequest
    session: PersistedSession
    character: Character | None
    before_image: bytes
    custom_metadata: dict
    pronoun: str
    gender: str
    self_profile: dict | None
    user_settings: dict
    nsfw_mode: bool
    difficulty: str
    bloom_calc_method: str
    language: str
    novelai_text_model: str | None
    novelai_image_model: str
    character_references: list[dict] | None
    # プレイメモ文脈を足した指示（心境用）と、画像プロンプト用の指示
    instruction: str
    image_instruction: str
    costume_image_bytes: bytes | None
    mask_bytes: bytes | None
    history_lookback_enabled: bool
    history_lookback_count: int
    provider: str

    @property
    def original_instruction(self) -> str:
        return self.request.instruction

    @property
    def character_personality(self) -> str:
        """テンプレートキャラクターの性格。カスタム画像のキャラクターはメタデータから読む。"""
        if self.character is not None:
            return self.character.personality
        return str(self.custom_metadata.get("personality") or "")

    @property
    def character_description(self) -> str:
        """テンプレートキャラクターの説明。カスタム画像のキャラクターはメタデータから読む。"""
        if self.character is not None:
            return self.character.description
        return str(self.custom_metadata.get("description") or "")

    @property
    def is_novelai(self) -> bool:
        return self.provider == "novelai"

    @property
    def is_novelai_opus(self) -> bool:
        return settings.is_novelai_opus_mode

    @property
    def prompt_chain(self) -> bool:
        """絵のプロンプトを手番の状態として引き継ぐ構成か。

        NovelAI の Opus と、NanoGPT の描き変えのできない画像モデル。前回のプロンプトと
        指示から完全なタグのプロンプトを作り直し、それを次の手番の「いまの姿」にする。
        """
        return image_prompt_chain_enabled()

    @property
    def chain_source_image(self) -> bytes | None:
        """プロンプトづくりに添える、いまの絵(絵を読ませるのは NanoGPT の連鎖だけ)。"""
        return self.before_image if nanogpt_prompt_chain_enabled() else None

    @property
    def image_seed(self) -> int | None:
        """画像の seed。指定が無ければ、NanoGPT の連鎖ではセッションごとに固定する。

        絵を文章だけから描くので、seed をそろえて手番をまたいだ顔立ちと構図の
        ぶれを抑える(seed を受け付けないモデルでは送られない)。
        """
        if self.request.seed is not None:
            return self.request.seed
        if nanogpt_prompt_chain_enabled():
            return zlib.crc32(str(self.session.id).encode())
        return None

    @property
    def stage_limit(self) -> int:
        """1 枚の画像に載せられる人物数（キャラクタープロンプト上限）。"""
        if self.is_novelai:
            return max_character_prompts(self.novelai_image_model)
        return MAX_CHARACTER_PROMPTS_V45

    @property
    def respect_clothing_layers_for_image(self) -> bool:
        """プロンプト直接指定時は画像側のレイヤー処理を行わない。"""
        return (
            self.request.respect_clothing_layers
            and not self.request.prompt_override_text
        )


@dataclass(frozen=True)
class _MultiCharacterSections:
    """人物パネルから作ったプロンプト断片と、画像に載せる登場順の人物。"""

    text: str | None = None
    # 画像編集プロンプト（非 Opus）用。性格行を含まない日本語の人物一覧
    text_for_image: str | None = None
    image: str | None = None
    stage: tuple[StageCharacter, ...] = ()
    # 直前に描いた各人物の姿（履歴の character_states）と、登録中の人物 ID
    previous_states: tuple[dict, ...] = ()
    registered_ids: frozenset[str] = frozenset()

    def protagonist_spec_look(self) -> str | None:
        """主人公を設定の姿で描くべきときの姿（タグ、無ければ自然文）。

        姿を固定しているとき、またはユーザーが手番の後に主人公の設定を変えた
        （連番が 1 以上で、履歴の姿より設定が新しい）ときだけ返す。
        それ以外は None で、直前の履歴の姿をそのまま引き継ぐ。
        """
        protagonist = next((c for c in self.stage if c.is_protagonist), None)
        if protagonist is None or protagonist.record_id is None:
            return None
        if protagonist.look_source == "fixed" or (
            protagonist.look_source == "spec" and protagonist.spec_rev > 0
        ):
            return protagonist.look_tags or protagonist.appearance_natural or None
        return None


@dataclass
class _TurnCostState:
    """手番中の API 料金と、SSE `cost` で通知済みの額。"""

    tracker: CostTracker
    emitted_usd: float = 0.0

    def pending_event(self) -> StreamEvent | None:
        event, self.emitted_usd = _pending_cost_event(self.tracker, self.emitted_usd)
        return event


@dataclass
class _ImagePayload:
    """画像生成へ渡すプロンプト一式（履歴用と API 用を分けて持つ）。"""

    final_prompt: str
    api_prompt: str
    characters: list[dict] | None
    api_characters: list[dict] | None
    negative_prompt: str | None


@dataclass
class _ParallelTurnResult:
    """テキストと画像を並列生成した結果。"""

    text_chunks: list[str] = field(default_factory=list)
    image_data: bytes | None = None
    image_cost: float | None = None
    image_seed: int | None = None
    image_error: str | None = None

    @property
    def text(self) -> str:
        return "".join(self.text_chunks)


@dataclass
class _TransformationOutcome:
    """着せ替え / 現実改変で履歴を保存した後、後続イベントに必要な値。"""

    history: Any
    before_desc: str
    after_desc: str
    full_text: str
    image_data: bytes
    image_seed: int | None
    dress_up_characters: list[dict] | None
    congruence: GenderCongruenceResult | None
    tags: TransformationTags
    # この手番の指示で姿が変わった人物（主人公が対象でなければ主人公の値を動かさない）
    targets: TurnTargets = field(default_factory=TurnTargets)
    # 依頼モード: 手番開始時点の依頼と、この手番の評価(評価しなかった・失敗は None)
    session_request: dict | None = None
    request_evaluation: dict | None = None
    # 本文を次の操作で書く手番なら、待っている本文の種類(feeling / request)
    text_pending: str | None = None


@dataclass
class _RequestTurnState:
    """心境ストリームの前に行った依頼評価の結果を、履歴保存まで運ぶ入れ物。"""

    evaluation: dict | None = None
    # 評価を済ませたか(失敗も含む)。心境を作り直すときに評価をやり直さない
    evaluated: bool = False


@dataclass(frozen=True)
class _RequestFeeling:
    """依頼モードの心境に渡す値。block は願いと評価の節、tsf_attitude は主人公の設定。"""

    block: str
    tsf_attitude: str = ""


@dataclass
class _FeelingPrompt:
    """心境の生成に渡すプロンプトの受け皿。

    心境のストリームにこれを渡すと、生成せずに組み立てたプロンプトだけを入れて終わる。
    本文を別の操作で書く手番と、採点と反応を 1 回で作る生成で使う。
    """

    system_prompt: str = ""
    user_prompt: str = ""
    novelai_text_model: str | None = None
    ready: bool = False


# 心境の本文の長さの上限(本文を別の操作で書くときも同じ値にする)
_FEELING_MAX_TOKENS = 1024
# 提供元の内容フィルターに途中で止められた本文を書く回数(最初の 1 回を含む)。
# 画面に出した文章を消して書き直すので、作り直しは 1 回だけにする
_FILTERED_TEXT_ATTEMPTS = 2


async def _no_text() -> AsyncGenerator[str, None]:
    """本文を別の操作で書く手番の、何も流さない本文のストリーム。"""
    return
    yield  # pragma: no cover


class GameService:
    """ゲームサービス

    着せ替えゲームの全パイプラインを統合。
    1. セッション管理
    2. 画像生成 (ComfyUI)
    3. 画像説明 (LLaVA via LiteLLM)
    4. 心境生成 (LLM via LiteLLM)
    """

    def __init__(self) -> None:
        """初期化"""
        self._comfy_client: ComfyUIClient | None = None
        self._image_service: ImageGenerationService = image_service

    def _get_comfy_client(self) -> ComfyUIClient:
        """ComfyUIクライアントを取得 (遅延初期化)"""
        if self._comfy_client is None:
            # ゲーム用ワークフローを使用
            workflow_path = settings.get_workflow_path("instruct_game")
            self._comfy_client = ComfyUIClient(
                base_url=settings.comfyui_base_url,
                workflow_path=workflow_path,
                client_id=settings.comfyui_client_id,
                request_timeout=settings.comfyui_request_timeout,
                poll_interval=settings.comfyui_poll_interval,
            )
        return self._comfy_client

    def _load_custom_session_metadata(self, session_id: str) -> dict:
        return load_custom_session_metadata(session_id)

    async def start_session(
        self,
        *,
        character_id: str | None,
        difficulty: str,
        nsfw_mode: bool,
        self_mode: bool,
    ) -> tuple[PersistedSession, SessionStats, str]:
        """テンプレートキャラクターでセッションを開始する。

        既存セッションをリセットし、初期状態の履歴 1 件を作る。
        Returns: (セッション, 初期統計, 採用した難易度)
        Raises: GameServiceError(code=invalid_character / no_characters)
        """
        await session_store.reset_session()
        if character_id:
            character = character_manager.get_by_id(character_id)
            if character is None:
                raise GameServiceError(
                    f"キャラクター '{character_id}' が見つかりません",
                    code="invalid_character",
                )
        else:
            all_characters = character_manager.get_all()
            character = all_characters[0] if all_characters else None
            if character is None:
                raise GameServiceError(
                    "利用可能なキャラクターがありません", code="no_characters"
                )
            character_id = character.id

        effective_difficulty = (
            difficulty if difficulty in DIFFICULTY_PRESETS else "normal"
        )
        session = await session_store.create_session(
            image_path=character.image_path,
            character_id=character_id,
            self_mode=self_mode,
        )
        stats = await session_store.create_session_stats(
            session.id, effective_difficulty, nsfw_mode
        )
        initial_desc = self._build_initial_prompt(
            gender=character.gender, character=character
        )
        await session_store.add_history(
            session_id=session.id,
            instruction="初期状態",
            image_data=character_manager.get_image_bytes(character),
            feeling_text="(初期状態)",
            before_description=initial_desc,
            after_description=initial_desc,
        )
        return session, stats, effective_difficulty

    async def start_preset_session(
        self,
        *,
        preset_id: str,
        difficulty: str,
        nsfw_mode: bool,
        self_mode: bool,
    ) -> tuple[PersistedSession, SessionStats, str]:
        """キャラクター(CharacterPreset)の立ち絵と人物設定でセッションを開始する。

        立ち絵は開始時点のものを写して元画像にする(後で立ち絵を差し替えても壊れない)。
        キャラクターや立ち絵が無ければ、進行中のセッションをリセットする前に失敗する。

        Raises: GameServiceError(code=character_preset_not_found / image_not_found)
        """
        try:
            source = await load_preset_play_source(preset_id)
            image_bytes = portrait_png_bytes(source.image_path)
        except PresetSessionError as error:
            raise GameServiceError(str(error), code=error.code) from error
        except OSError as error:
            raise GameServiceError(
                f"キャラクターの立ち絵を読めませんでした: {error}",
                code="image_not_found",
            ) from error
        await session_store.reset_session()

        base_image = f"{uuid.uuid4().hex}.png"
        image_file = preset_session_images_dir() / base_image
        image_file.write_bytes(image_bytes)
        return await self._start_profiled_session(
            image_bytes=image_bytes,
            image_path=str(image_file.relative_to(settings.history_images_dir.parent)),
            profile=source.profile,
            metadata={
                "character_preset_id": preset_id,
                "base_image": base_image,
                **source.profile,
            },
            difficulty=difficulty,
            nsfw_mode=nsfw_mode,
            self_mode=self_mode,
        )

    async def _start_profiled_session(
        self,
        *,
        image_bytes: bytes,
        image_path: str,
        profile: dict[str, str],
        metadata: dict[str, Any],
        difficulty: str,
        nsfw_mode: bool,
        self_mode: bool,
    ) -> tuple[PersistedSession, SessionStats, str]:
        """テンプレート以外の人物(カスタム画像・キャラクター)でセッションを作る。

        人物像はセッションごとのメタデータ(session_{id}.json)に書き、初期状態の履歴を置く。
        """
        session = await session_store.create_session(
            image_path=image_path,
            character_id=None,  # テンプレートキャラクターではないので ID なし
            self_mode=self_mode,
        )
        save_custom_session_metadata(session.id, metadata)

        effective_difficulty = (
            difficulty if difficulty in DIFFICULTY_PRESETS else "normal"
        )
        stats = await session_store.create_session_stats(
            session.id, effective_difficulty, nsfw_mode
        )
        initial_desc = self._build_initial_prompt(
            gender=profile["gender"], base_tags=profile["base_tags"]
        )
        await session_store.add_history(
            session_id=session.id,
            instruction="初期状態",
            image_data=image_bytes,
            feeling_text="(初期状態)",
            before_description=initial_desc,
            after_description=initial_desc,
        )
        return session, stats, effective_difficulty

    @staticmethod
    def _build_initial_prompt(
        gender: str,
        character: Character | None = None,
        self_profile: dict | None = None,
        base_tags: str = "",
        enable_multiple_people: bool = False,
    ) -> str:
        """NovelAI Opusモードの初回用初期プロンプトを構築

        履歴がない初回ターンで、LLMへの性別・外見情報を提供する。
        self_modeではプレイヤー名はNovelAIタグのノイズとなるため含めない。
        base_tagsがあればDanbooruタグ形式の英語タグを優先的に使用する。

        Args:
            gender: 性別 ("man" or "woman")
            character: キャラクターオブジェクト
            self_profile: 自分自身モードのプロフィール
            base_tags: Danbooru形式の外見タグ (直接指定)
            enable_multiple_people: 複数人表示モード（soloタグを付与しない）

        Returns:
            NovelAIタグ形式の初期プロンプト
        """
        gender_tag = "1boy" if gender == "man" else "1girl"
        # 直接指定のbase_tagsを最優先
        if base_tags:
            char_tags = base_tags
        elif character and not self_profile:
            char_tags = character.base_tags or character.description
        else:
            char_tags = ""
        # 複数人表示モードではsoloタグを付与しない
        solo_tag = "" if enable_multiple_people else ", solo"
        return (
            f"masterpiece, best quality, very aesthetic, anime, moe, "
            f"{gender_tag}{solo_tag}, {char_tags}"
        ).rstrip(", ")

    @staticmethod
    async def _get_anlas_event() -> StreamEvent | None:
        """Get Anlas balance as an SSE event (NovelAI provider only)."""
        if resolve_image_provider() != "novelai":
            return None
        try:
            balance = await get_anlas_balance()
            return StreamEvent(
                type="anlas",
                data={
                    "fixed_anlas": balance.fixed_anlas,
                    "purchased_anlas": balance.purchased_anlas,
                    "total_anlas": balance.total_anlas,
                    "usage": {
                        "percent": balance.usage.percent,
                        "is_negative": balance.usage.is_negative,
                        "time_until_next_percent": (
                            balance.usage.time_until_next_percent
                        ),
                    }
                    if balance.usage
                    else None,
                },
            )
        except Exception as e:
            logger.warning("Failed to get Anlas balance: %s", e)
            return None

    def _prepare_clothing_layer_image_payload(
        self,
        prompt: str,
        characters: list[dict] | None,
        *,
        previous_prompt: str | None,
        instruction: str,
        respect_clothing_layers: bool,
        negative_prompt: str | None,
    ) -> tuple[str, str, list[dict] | None, list[dict] | None, str | None]:
        """衣装レイヤーON時に visual / inventory を分離し、送信用と履歴用を返す。

        Returns:
            (state_prompt, image_prompt, state_characters, image_characters, negative)
        """
        state_prompt = prompt or ""
        state_characters = characters
        if respect_clothing_layers:
            state_prompt = ensure_worn_under_layers(
                state_prompt,
                previous_prompt,
                respect_clothing_layers=True,
                instruction=instruction,
            )
            state_characters = ensure_characters_worn_under_layers(
                characters,
                previous_prompt,
                respect_clothing_layers=True,
                instruction=instruction,
            )

        # negative 判定は visual 有無を見るため、state 全文（characters 含む）を渡す
        negative_source_parts: list[str] = []
        if state_characters:
            for char in state_characters:
                prompt_text = char.get("prompt")
                if isinstance(prompt_text, str) and prompt_text.strip():
                    negative_source_parts.append(prompt_text)
        if state_prompt.strip():
            negative_source_parts.append(state_prompt)
        negative_source = (
            "\n".join(negative_source_parts) if negative_source_parts else ""
        )

        layer_negative = clothing_layer_negative_suffix(
            negative_source,
            respect_clothing_layers=respect_clothing_layers,
            instruction=instruction,
        )
        merged_negative = merge_negative_prompt(negative_prompt, layer_negative)

        image_prompt = strip_worn_under_layers_for_image(state_prompt)
        image_characters = strip_characters_worn_under_layers(state_characters)
        return (
            state_prompt,
            image_prompt,
            state_characters,
            image_characters,
            merged_negative,
        )

    async def _generate_image(
        self,
        image_bytes: bytes | None,
        instruction: str,
        costume_image_bytes: bytes | None = None,
        nsfw_mode: bool = False,
        mask_bytes: bytes | None = None,
        inpaint_strength: float | None = None,
        inpaint_noise: float | None = None,
        negative_prompt: str | None = None,
        character_references: list[dict] | None = None,
        seed: int | None = None,
        characters: list[dict] | None = None,
        novelai_image_model_override: str | None = None,
    ) -> tuple[bytes, float | None, int | None]:
        """画像を生成 (ImageGenerationService経由)

        プロバイダーはIMAGE_PROVIDER環境変数で切り替え:
        - selfhost: ComfyUI (デフォルト)
        - openrouter: OpenRouter API

        Args:
            image_bytes: 入力画像。None の場合はベース画像なしの text-to-image で
                生成する（selfhost/ComfyUI は非対応で画像サービス側がエラーにする）
            instruction: 着せ替え指示（画像APIへ渡す最終プロンプト）
            costume_image_bytes: 参照衣装画像（オプション）
            nsfw_mode: NSFWモード (Trueの場合NSFWワークフローを使用)
            character_references: 精密参照画像パラメータのリスト（NovelAI専用）
            seed: 画像生成seed値（未指定時はNovelAIプロバイダーでランダム生成）
            characters: V4キャラクタープロンプト分離用（NovelAI専用）

        Returns:
            (生成された画像, API料金USD, seed値)

        Raises:
            GameServiceError: 画像生成に失敗した場合
        """
        try:
            # NSFWモードに応じてワークフローを選択
            workflow_name = "instruct_game_nsfw" if nsfw_mode else "instruct_game"
            workflow_path = settings.get_workflow_path(workflow_name)
            logger.info(f"Using workflow: {workflow_name} ({workflow_path})")

            # 保険: 呼び出し側で strip 漏れがあっても inventory 行は画像へ送らない
            image_prompt = strip_worn_under_layers_for_image(instruction)
            image_characters = strip_characters_worn_under_layers(characters)
            if (
                costume_image_bytes is not None
                and image_bytes is not None
                and resolve_image_provider() is Provider.NANOGPT
            ):
                # 2 枚目が衣装の絵だと書かないと、参照として使われない
                image_prompt = (
                    f"{image_prompt.rstrip().rstrip('.')}. "
                    f"{NANOGPT_EDIT_REFERENCE_NOTE}"
                )

            if image_bytes is None:
                # ベース画像なし: text-to-image で新規生成する
                result = await self._image_service.generate_image(
                    image_prompt,
                    image_bytes=None,
                    reference_image_bytes=costume_image_bytes,
                    mask_bytes=mask_bytes,
                    workflow_path=workflow_path,
                    negative_prompt=negative_prompt,
                    i2i_strength_override=inpaint_strength,
                    i2i_noise_override=inpaint_noise,
                    nsfw_mode=nsfw_mode,
                    character_references=character_references,
                    seed=seed,
                    characters=image_characters,
                    novelai_model_override=novelai_image_model_override,
                )
            else:
                result = await self._image_service.edit_image(
                    image_bytes=image_bytes,
                    prompt=image_prompt,
                    reference_image_bytes=costume_image_bytes,
                    mask_bytes=mask_bytes,
                    workflow_path=workflow_path,
                    negative_prompt=negative_prompt,
                    inpaint_strength=inpaint_strength,
                    inpaint_noise=inpaint_noise,
                    nsfw_mode=nsfw_mode,
                    character_references=character_references,
                    seed=seed,
                    characters=image_characters,
                    novelai_model_override=novelai_image_model_override,
                )
            if not result.images:
                raise GameServiceError("画像が生成されませんでした")
            logger.info(
                f"画像生成完了: provider={result.provider}, cost={result.cost_usd}, seed={result.seed}"
            )
            return result.images[0], result.cost_usd, result.seed
        except Exception as e:
            raise GameServiceError(f"画像生成エラー: {e}") from e

    async def _generate_surroundings_image(
        self,
        instruction: str,
        before_description: str,
        after_description: str,
        nsfw_mode: bool = False,
        include_people: bool = False,
        is_reality_change: bool = False,
        reality_alter_descriptions: list[str] | None = None,
        novelai_model_override: str | None = None,
        novelai_image_model_override: str | None = None,
    ) -> tuple[bytes | None, float | None, int | None]:
        """Generate surroundings image (NovelAI txt2img, US2)

        Args:
            instruction: Action instruction
            before_description: Description before the action
            after_description: Description after the action
            nsfw_mode: NSFW mode
            include_people: Include reactive bystanders in the image
            is_reality_change: Reality-change mode (bystanders are indifferent)
            reality_alter_descriptions: Active reality alteration texts
            novelai_model_override: NovelAI テキストモデルのオーバーライド
            novelai_image_model_override: NovelAI 画像モデルのオーバーライド

        Returns:
            (image bytes, API cost USD, seed) or (None, None, None) on failure
        """
        if resolve_image_provider() != "novelai":
            logger.info("Surroundings image generation is only supported with NovelAI")
            return None, None, None

        try:
            # LLM でプロンプト生成
            from .action_prompts import (
                build_surroundings_image_user_prompt,
                get_surroundings_image_prompt_system,
            )

            system_prompt = get_surroundings_image_prompt_system(
                nsfw_mode=nsfw_mode,
                include_people=include_people,
                is_reality_change=is_reality_change,
                reality_alter_descriptions=reality_alter_descriptions,
            )
            user_prompt = build_surroundings_image_user_prompt(
                instruction=instruction,
                before_description=before_description,
                after_description=after_description,
                include_people=include_people,
                is_reality_change=is_reality_change,
                reality_alter_descriptions=reality_alter_descriptions,
            )

            # 周囲の絵のタグ作りは補助の生成
            with aux_text_scope():
                scenery_prompt_result = await llm_service.generate_text(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    novelai_model_override=novelai_model_override,
                )
            record_cost(getattr(scenery_prompt_result, "cost_usd", None))
            scenery_prompt = scenery_prompt_result.content.strip()
            logger.info(
                "Surroundings prompt generated: %d chars",
                len(scenery_prompt),
            )

            # Image generation: portrait for bystanders, landscape for bg-only
            scenery_size = "portrait" if include_people else "landscape"
            result = await self._image_service.generate_scenery(
                prompt=scenery_prompt,
                size=scenery_size,
                nsfw_mode=nsfw_mode,
                include_people=include_people,
                novelai_model_override=novelai_image_model_override,
            )

            if not result.images:
                logger.warning("Surroundings image generation returned no images")
                return None, None, None

            logger.info(
                "Surroundings image generated: %d bytes, seed=%s",
                len(result.images[0]),
                result.seed,
            )
            return result.images[0], result.cost_usd, result.seed

        except Exception as e:
            logger.warning("Surroundings image generation failed: %s", e)
            return None, None, None

    async def _get_memory_priority_suffix(self, language: str = "ja") -> str:
        """保存済みメモリテキストから最優先指示ブロックを取得する。

        メモリテキストが未設定の場合は空文字を返す。
        着せ替え/現実改変/行動の画像編集プロンプトおよび心境モノローグ生成の
        システムプロンプトに付与するために使用する。

        Args:
            language: 出力言語 ("ja" or "en")

        Returns:
            システムプロンプトに付与する追加指示ブロック（空文字の場合あり）
        """
        memory_text = await settings_service.get_memory_text()
        return build_memory_priority_instruction(memory_text or "", language)

    async def _generate_image_edit_prompt(
        self,
        instruction: str,
        current_description: str,
        nsfw_mode: bool = False,
        novelai_model_override: str | None = None,
        use_memory: bool = True,
        respect_clothing_layers: bool = False,
        suppress_gender_discomfort_cues: bool = False,
        history_context: str = "",
    ) -> tuple[str, float | None]:
        """画像編集プロンプトを生成 (LLMService経由)

        プロバイダーはFEELING_PROVIDER環境変数で切り替え:
        - selfhost: LiteLLM Proxy (デフォルト)
        - openrouter: OpenRouter API

        Args:
            instruction: ユーザーの着せ替え指示（日本語）
            current_description: 現在の画像の説明
            nsfw_mode: NSFWモードかどうか
            suppress_gender_discomfort_cues: 性別適合時に恥ずかしさ・官能キューを抑止

        Returns:
            (生成された英語プロンプト, コスト(USD))

        Raises:
            GameServiceError: プロンプト生成に失敗した場合
        """
        try:
            memory_priority_suffix = (
                await self._get_memory_priority_suffix() if use_memory else ""
            )
            memory_priority_suffix = append_clothing_layer_image_rule(
                memory_priority_suffix, respect_clothing_layers
            )

            result = await llm_service.generate_image_edit_prompt(
                instruction=instruction + history_context,
                current_description=current_description,
                provider_override=resolve_image_provider(),
                nsfw_mode=nsfw_mode,
                extra_system_suffix=memory_priority_suffix,
                suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
            )
            logger.info(
                f"画像編集プロンプト生成完了: provider={result.provider}, cost={result.cost_usd}"
            )
            return result.content, result.cost_usd
        except Exception as e:
            # プロンプト生成に失敗した場合は、元の指示をそのまま使用
            logger.warning(
                "Prompt generation failed, using original instruction: %s", e
            )
            return instruction + history_context, None

    @aux_text_generation
    async def _generate_image_only_edit_prompt(
        self,
        instruction: str,
        current_description: str,
        nsfw_mode: bool = False,
        novelai_model_override: str | None = None,
        use_memory: bool = False,
        respect_clothing_layers: bool = False,
        session_characters_section: str = "",
        language: str = "ja",
        text_to_image: bool = False,
    ) -> tuple[str, float | None]:
        """自由な自然言語指示から画像編集プロンプトを生成する。

        text_to_image が True の場合は前画像の説明を使わず、新規生成
        （text-to-image）用のシステム/ユーザープロンプトに切り替える。
        """
        if text_to_image:
            system_prompt = get_image_only_generate_system_prompt(
                resolve_image_provider(),
                nsfw_mode,
            )
        else:
            system_prompt = get_image_only_edit_system_prompt(
                resolve_image_provider(),
                nsfw_mode,
            )
        memory_priority_suffix = (
            await self._get_memory_priority_suffix(language) if use_memory else ""
        )
        system_prompt += append_clothing_layer_image_rule(
            memory_priority_suffix,
            respect_clothing_layers,
        )
        if text_to_image:
            user_prompt = build_image_only_generate_prompt(instruction)
        else:
            user_prompt = build_image_only_edit_prompt(
                instruction=instruction,
                current_description=current_description,
            )
        if session_characters_section:
            user_prompt = f"{user_prompt}\n\n{session_characters_section}"

        try:
            with lmstudio_adult_note_scope():
                result = await llm_service.generate_text(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    novelai_model_override=novelai_model_override,
                )
            logger.info(
                "画像のみプロンプト生成完了: provider=%s, cost=%s",
                result.provider,
                result.cost_usd,
            )
            return result.content.strip(), result.cost_usd
        except Exception as e:
            logger.warning(
                "Image-only prompt generation failed, using original instruction: %s",
                e,
            )
            return instruction, None

    def _merge_prompts(self, base_prompt: str, override_prompt: str) -> str:
        """ベースプロンプトとオーバーライドプロンプトをマージする (T009)

        NovelAI用タグプロンプトを結合する。
        オーバーライドプロンプトのタグをベースプロンプトに追加する。

        Args:
            base_prompt: LLMで生成されたベースプロンプト
            override_prompt: ユーザー指定のオーバーライドプロンプト

        Returns:
            マージされたプロンプト
        """
        if not override_prompt:
            return base_prompt
        if not base_prompt:
            return override_prompt

        # カンマ区切りのタグとして結合
        # オーバーライドプロンプトを先頭に追加（優先度高い）
        merged = f"{override_prompt.strip()}, {base_prompt.strip()}"
        return merged

    async def _describe_image(
        self, image_bytes: bytes, nsfw_mode: bool = False
    ) -> tuple[str, float | None]:
        """画像を説明 (LLMService経由)

        プロバイダーはIMAGE_DESCRIPTION_PROVIDER環境変数で切り替え:
        - selfhost: LiteLLM Proxy (デフォルト)
        - openrouter: OpenRouter API

        Args:
            image_bytes: 画像
            nsfw_mode: NSFWモードかどうか

        Returns:
            (画像の説明, コスト(USD))

        Raises:
            GameServiceError: 画像説明に失敗した場合
        """
        from .prompts import get_image_description_prompt

        prompt = get_image_description_prompt(nsfw_mode)
        try:
            result = await llm_service.describe_image(
                image_bytes=image_bytes,
                prompt=prompt,
            )
            logger.info(
                f"画像説明完了: provider={result.provider}, cost={result.cost_usd}"
            )
            return result.content, result.cost_usd
        except (LLMServiceError, LiteLLMClientError) as e:
            raise GameServiceError(f"画像説明エラー: {e}") from e

    async def _generate_feeling(
        self,
        before_desc: str,
        after_desc: str,
        instruction: str,
        pronoun: str,
        novelai_model_override: str | None = None,
        respect_clothing_layers: bool = False,
        history_context: str = "",
    ) -> tuple[str, float | None]:
        """心境を生成 (LLMService経由)

        プロバイダーはFEELING_PROVIDER環境変数で切り替え:
        - selfhost: LiteLLM Proxy (デフォルト)
        - openrouter: OpenRouter API

        Args:
            before_desc: 着せ替え前の説明
            after_desc: 着せ替え後の説明
            instruction: 着せ替え指示
            pronoun: 一人称

        Returns:
            (心境テキスト, コスト(USD))

        Raises:
            GameServiceError: 心境生成に失敗した場合
        """
        user_prompt = build_feeling_prompt(
            before_desc=before_desc,
            after_desc=after_desc,
            instruction=instruction,
            pronoun=pronoun,
        )
        user_prompt += history_context

        try:
            result = await llm_service.generate_feeling(
                system_prompt=append_clothing_layer_feeling_rule(
                    FEELING_SYSTEM_PROMPT, respect_clothing_layers
                ),
                user_prompt=user_prompt,
                novelai_model_override=novelai_model_override,
                max_tokens=1024,
            )
            logger.info(
                f"心境生成完了: provider={result.provider}, cost={result.cost_usd}"
            )
            return result.content, result.cost_usd
        except (LLMServiceError, LiteLLMClientError) as e:
            raise GameServiceError(f"心境生成エラー: {e}") from e

    async def _generate_feeling_stream(
        self,
        before_desc: str,
        after_desc: str,
        instruction: str,
        pronoun: str,
        bloom: int = 0,
        attributes: list[str] | None = None,
        nsfw_mode: bool = False,
        transformation_count: int = 0,
        language: str = "ja",
        personality: str = "",
        description: str = "",
        used_openings: list[str] | None = None,
        enable_multiple_people: bool = False,
        novelai_model_override: str | None = None,
        use_memory: bool = True,
        respect_clothing_layers: bool = False,
        gender_congruence: GenderCongruenceResult | None = None,
        history_context: str = "",
        session_characters_section: str | None = None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """LLM経由で心境テキストをストリーミング生成する。

        開花度に応じた心理段階プロンプト (T059) を使用し、
        性格が指定されている場合は注入する (US2)。

        Args:
            before_desc: 着せ替え前の説明
            after_desc: 着せ替え後の説明
            instruction: 着せ替え指示
            pronoun: 一人称
            bloom: 開花度 (0-100)
            attributes: キャラクター属性リスト
            nsfw_mode: NSFWモードの有無
            transformation_count: 現在の変身回数（初回判定用）
            language: 出力言語
            personality: キャラクターの性格テキスト
            description: キャラクターの説明テキスト
            used_openings: 最近使用した書き出し（重複排除用）
            gender_congruence: 性別適合判定結果

        Yields:
            テキストチャンク
        """
        # 開花度に応じた強化版プロンプトを使用
        system_prompt, user_prompt = build_enhanced_feeling_prompt(
            before_desc=before_desc,
            after_desc=after_desc,
            instruction=instruction,
            bloom=bloom,
            pronoun=pronoun,
            attributes=attributes,
            nsfw_mode=nsfw_mode,
            transformation_count=transformation_count,
            personality=personality,
            description=description,
            used_openings=used_openings,
            enable_multiple_people=enable_multiple_people,
            gender_congruence=gender_congruence,
            session_characters_section=session_characters_section,
        )
        user_prompt += history_context
        from .conversation import get_language_rules

        system_prompt = f"{system_prompt}\n\n{get_language_rules(language)}"
        if use_memory:
            system_prompt += await self._get_memory_priority_suffix(language)

        system_prompt = append_clothing_layer_feeling_rule(
            system_prompt, respect_clothing_layers
        )
        async for chunk in self._stream_feeling(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            language=language,
            error_context="心境ストリーミングエラー",
            novelai_model_override=novelai_model_override,
            capture=capture,
        ):
            yield chunk

    async def _generate_observer_feeling_stream(
        self,
        *,
        instruction: str,
        pronoun: str,
        changes: tuple[tuple[str, str, str], ...],
        protagonist_look: str,
        is_reality: bool,
        personality: str,
        description: str,
        attributes: list[str] | None,
        language: str,
        enable_multiple_people: bool,
        novelai_model_override: str | None,
        use_memory: bool,
        history_context: str,
        session_characters_section: str | None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """主人公以外の人物だけが対象の手番の心境（主人公が見た反応）をストリーミング生成する。"""
        system_prompt, user_prompt = build_observer_feeling_prompt(
            instruction=instruction,
            pronoun=pronoun,
            changes=changes,
            protagonist_look=protagonist_look,
            is_reality=is_reality,
            personality=personality,
            description=description,
            attributes=attributes,
            enable_multiple_people=enable_multiple_people,
            session_characters_section=session_characters_section,
        )
        user_prompt += history_context
        from .conversation import get_language_rules

        system_prompt = f"{system_prompt}\n\n{get_language_rules(language)}"
        if use_memory:
            system_prompt += await self._get_memory_priority_suffix(language)
        async for chunk in self._stream_feeling(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            language=language,
            error_context="観察者心境ストリーミングエラー",
            novelai_model_override=novelai_model_override,
            capture=capture,
        ):
            yield chunk

    async def _stream_feeling(
        self,
        system_prompt: str,
        user_prompt: str,
        language: str,
        error_context: str = "Feeling stream error",
        novelai_model_override: str | None = None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """Common helper: stream feeling text from LLM with error handling.

        Args:
            system_prompt: system prompt (language rules already appended by caller)
            user_prompt: user prompt
            language: output language for fallback message
            error_context: log message prefix on error
            capture: 渡されたら生成せず、組み立てたプロンプトだけを入れて終わる

        Yields:
            text chunks
        """
        if capture is not None:
            capture.system_prompt = system_prompt
            capture.user_prompt = user_prompt
            capture.novelai_text_model = novelai_model_override
            capture.ready = True
            return
        try:
            async for chunk in llm_service.generate_feeling_stream(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                novelai_model_override=novelai_model_override,
                max_tokens=_FEELING_MAX_TOKENS,
                usage_callback=record_cost,
            ):
                yield chunk
        except LLMTextFilteredError:
            # 内容フィルターによる中断は、作り直す受け側(_stream_parallel_turn)へ伝える
            raise
        except (LLMServiceError, LiteLLMClientError) as e:
            logger.error(f"{error_context}: {e}")
            note_text_failure(e)
            if language == "en":
                yield "(Failed to generate inner monologue)"
            else:
                yield "(心境生成に失敗しました)"

    async def _generate_self_mode_feeling_stream(
        self,
        before_desc: str,
        after_desc: str,
        instruction: str,
        self_profile: dict,
        nsfw_mode: bool = False,
        language: str = "ja",
        enable_multiple_people: bool = False,
        novelai_model_override: str | None = None,
        use_memory: bool = True,
        respect_clothing_layers: bool = False,
        history_context: str = "",
        session_characters_section: str | None = None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """自分自身モードの心境テキストをユーザーの性格プロフィールでストリーミング生成する。

        心理段階やパラメータ依存なし (R-007)。

        Args:
            before_desc: 着せ替え前の説明
            after_desc: 着せ替え後の説明
            instruction: 着せ替え指示
            self_profile: パース済みの自分自身プロフィール辞書
            nsfw_mode: NSFWモードの有無
            language: 出力言語
            enable_multiple_people: 複数人表示モード

        Yields:
            テキストチャンク
        """
        system_prompt, user_prompt = build_self_mode_feeling_prompt(
            before_desc=before_desc,
            after_desc=after_desc,
            instruction=instruction,
            self_profile=self_profile,
            nsfw_mode=nsfw_mode,
            enable_multiple_people=enable_multiple_people,
            session_characters_section=session_characters_section,
        )
        user_prompt += history_context
        from .conversation import get_language_rules

        system_prompt = f"{system_prompt}\n\n{get_language_rules(language)}"
        if use_memory:
            system_prompt += await self._get_memory_priority_suffix(language)

        system_prompt = append_clothing_layer_feeling_rule(
            system_prompt, respect_clothing_layers
        )
        async for chunk in self._stream_feeling(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            language=language,
            error_context="自分自身モード心境ストリーミングエラー",
            novelai_model_override=novelai_model_override,
            capture=capture,
        ):
            yield chunk

    @aux_text_generation
    async def _generate_reality_edit_prompt(
        self,
        instruction: str,
        current_description: str,
        nsfw_mode: bool = False,
        image_provider: str = "qwen",
        novelai_model_override: str | None = None,
        use_memory: bool = True,
        respect_clothing_layers: bool = False,
        history_context: str = "",
    ) -> tuple[str, float | None]:
        """現実改変用画像編集プロンプトを生成 (LLMService経由)

        Args:
            instruction: ユーザーの現実改変指示（日本語）
            current_description: 現在の画像の説明
            nsfw_mode: NSFWモードかどうか
            image_provider: 画像生成プロバイダー ("qwen" or "novelai")

        Returns:
            (生成された英語プロンプト, コスト(USD))

        Raises:
            GameServiceError: プロンプト生成に失敗した場合
        """
        try:
            system_prompt = get_reality_edit_system_prompt(nsfw_mode, image_provider)
            if use_memory:
                system_prompt += await self._get_memory_priority_suffix()
            system_prompt = append_clothing_layer_image_rule(
                system_prompt, respect_clothing_layers
            )
            user_prompt = build_reality_edit_prompt(
                instruction=instruction + history_context,
                current_description=current_description,
                nsfw_mode=nsfw_mode,
            )
            with lmstudio_adult_note_scope():
                result = await llm_service.generate_text(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    novelai_model_override=novelai_model_override,
                )
            logger.info(
                f"現実改変編集プロンプト生成完了: provider={result.provider}, cost={result.cost_usd}"
            )
            return result.content, result.cost_usd
        except (LLMServiceError, LiteLLMClientError) as e:
            raise GameServiceError(f"現実改変プロンプト生成エラー: {e}") from e

    async def _generate_reality_feeling_stream(
        self,
        before_desc: str,
        after_desc: str,
        instruction: str,
        pronoun: str,
        bloom: int = 0,
        attributes: list[str] | None = None,
        nsfw_mode: bool = False,
        language: str = "ja",
        enable_multiple_people: bool = False,
        novelai_model_override: str | None = None,
        use_memory: bool = True,
        respect_clothing_layers: bool = False,
        history_context: str = "",
        session_characters_section: str | None = None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """現実改変用心境をストリーミング生成 (LLM)

        開花度に応じて心理段階が変化する現実改変専用プロンプトを使用。

        Args:
            before_desc: 現実改変前の説明
            after_desc: 現実改変後の説明
            instruction: 現実改変指示
            pronoun: 一人称
            bloom: 開花度 (0-100)
            attributes: キャラクターに付与された属性リスト
            nsfw_mode: NSFWモードかどうか

        Yields:
            テキストチャンク
        """
        # 現実改変用プロンプトを使用
        system_prompt, user_prompt = build_reality_feeling_prompt(
            before_desc=before_desc,
            after_desc=after_desc,
            instruction=instruction,
            bloom=bloom,
            pronoun=pronoun,
            attributes=attributes,
            nsfw_mode=nsfw_mode,
            enable_multiple_people=enable_multiple_people,
            session_characters_section=session_characters_section,
        )
        user_prompt += history_context
        from .conversation import get_language_rules

        system_prompt = f"{system_prompt}\n\n{get_language_rules(language)}"
        if use_memory:
            system_prompt += await self._get_memory_priority_suffix(language)

        system_prompt = append_clothing_layer_feeling_rule(
            system_prompt, respect_clothing_layers
        )
        async for chunk in self._stream_feeling(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            language=language,
            error_context="現実改変心境ストリーミングエラー",
            novelai_model_override=novelai_model_override,
            capture=capture,
        ):
            yield chunk

    async def play_with_stream(
        self,
        session_id: str | None,
        character_id: str | None,
        character_image: str | None,
        instruction: str,
        base_history_id: str | None = None,
        costume_image: str | None = None,
        transformation_type: str = "costume",
        mask_image: str | None = None,
        mask_id: str | None = None,
        inpaint_strength: float | None = None,
        inpaint_noise: float | None = None,
        negative_prompt: str | None = None,
        prompt_override: str | None = None,
        nsfw_mode_override: bool | None = None,
        difficulty_override: str | None = None,
        language_override: str | None = None,
        character_references: list[dict] | None = None,
        instruction_type: str | None = None,
        seed: int | None = None,
        enable_surroundings_image: bool = False,
        surroundings_include_people: bool = False,
        clothing_color_consistency: bool = False,
        enable_multiple_people: bool = False,
        use_character_panel: bool = True,
        use_memory: bool = False,
        respect_clothing_layers: bool = False,
        use_play_memory: bool = False,
        use_history_lookback: bool | None = None,
        image_only_text_to_image: bool = False,
    ) -> AsyncGenerator[StreamEvent, None]:
        """ストリーミング対応の着せ替えを実行

        テキストと画像を **真に並列** で生成し、完了した順にイベントを送信。
        - テキストチャンクは到着次第ストリーミング
        - 画像は完了次第送信（テキスト完了前でも）

        指示タイプごとの流れは 3 つの戦略に分かれる:
        - image_only: `_stream_image_only_turn`（心境・パラメータなし）
        - action: `_stream_action_turn`（場面転換画像 + モノローグ。パラメータなし）
        - それ以外: `_stream_transformation_turn`（着せ替え / 現実改変。タグ・
          パラメータ・エンディング・実績まで）

        Args:
            session_id: 既存セッションID
            character_id: キャラクターID
            character_image: Base64画像
            instruction: 着せ替え/現実改変指示
            base_history_id: 履歴からのベース画像ID
            costume_image: 衣装参照画像（Base64）
            transformation_type: 変身タイプ (costume=衣装変更, reality=現実改変)
            nsfw_mode_override: ユーザー設定からのNSFWモード（Noneの場合はセッション設定を使用）
            difficulty_override: ユーザー設定からの難易度（Noneの場合はセッション設定を使用）
            seed: 画像生成seed値（未指定時はランダム生成）
            enable_surroundings_image: 周囲状況画像を生成するか（行動モード専用）
            surroundings_include_people: 周囲画像にリアクションする通行人を含めるか
            image_only_text_to_image: 画像のみモードで前画像を使わず text-to-image で
                生成する（image_only 以外の指示タイプでは無視）

        Yields:
            StreamEvent: text/image/complete/error イベント
        """
        request = PlayTurnRequest(
            session_id=session_id,
            character_id=character_id,
            character_image=character_image,
            instruction=instruction,
            base_history_id=base_history_id,
            costume_image=costume_image,
            transformation_type=transformation_type,
            mask_image=mask_image,
            mask_id=mask_id,
            inpaint_strength=inpaint_strength,
            inpaint_noise=inpaint_noise,
            negative_prompt=negative_prompt,
            prompt_override=prompt_override,
            nsfw_mode_override=nsfw_mode_override,
            difficulty_override=difficulty_override,
            language_override=language_override,
            character_references=character_references,
            instruction_type=instruction_type,
            seed=seed,
            enable_surroundings_image=enable_surroundings_image,
            surroundings_include_people=surroundings_include_people,
            clothing_color_consistency=clothing_color_consistency,
            enable_multiple_people=enable_multiple_people,
            use_character_panel=use_character_panel,
            use_memory=use_memory,
            respect_clothing_layers=respect_clothing_layers,
            use_play_memory=use_play_memory,
            use_history_lookback=use_history_lookback,
            image_only_text_to_image=image_only_text_to_image,
        )
        cost = _TurnCostState(begin_cost_tracking())
        logger.info(
            "Stream play: session=%s, char=%s, instruction=%s, base_history=%s, nsfw_override=%s",
            session_id,
            character_id,
            instruction[:50] if instruction else "",
            base_history_id,
            nsfw_mode_override,
        )
        try:
            ctx = await self._resolve_turn_context(request)
            if request.instruction_type == "image_only":
                stream = self._stream_image_only_turn(ctx, cost)
            elif request.instruction_type == "action":
                stream = self._stream_action_turn(ctx, cost)
            else:
                stream = self._stream_transformation_turn(ctx, cost)
            async for event in stream:
                if event.type == "complete" and request.use_play_memory:
                    if novelai_aux_text_limited():
                        # メモの更新は補助の生成。同じ操作で NovelAI へ 2 回目を
                        # 送らないよう、自動では更新しない(設定画面から作り直せる)
                        event.data["play_memory_update"] = "skipped"
                    else:
                        await self._update_play_memory_after_turn(request, event)
                yield event
        except Exception as e:
            logger.exception("Stream play error: %s", e)
            yield StreamEvent(type="error", data={"message": str(e)})

    @staticmethod
    async def _update_play_memory_after_turn(
        request: PlayTurnRequest, event: StreamEvent
    ) -> None:
        """完了イベントの内容でセッションのプレイメモを更新し、結果を同イベントに載せる。"""
        from .play_memory_service import play_memory_service

        result_text = "\n".join(
            part
            for part in (
                str(event.data.get("after_desc", "")),
                str(event.data.get("feeling_text", "")),
            )
            if part
        )
        updated = await play_memory_service.update_rolling(
            event.data.get("session_id") or request.session_id or "",
            interaction_type=request.instruction_type or "dress_up",
            user_input=request.instruction,
            result_text=result_text,
            language=normalize_language(request.language_override),
        )
        event.data["play_memory_update"] = "updated" if updated else "failed"

    # ------------------------------------------------------------------
    # 手番の前処理（全戦略共通）
    # ------------------------------------------------------------------

    async def _resolve_turn_context(self, request: PlayTurnRequest) -> TurnContext:
        """セッション・ユーザー設定・入力画像を解決して TurnContext を作る。"""
        (
            session,
            character,
            before_image,
        ) = await self._get_or_create_session_for_stream(
            session_id=request.session_id,
            character_id=request.character_id,
            character_image=request.character_image,
        )
        logger.debug("Session: %s", session.id if session else "new")
        history_lookback_enabled = resolve_history_lookback_enabled(
            request.use_history_lookback,
            instruction_type=request.instruction_type,
            transformation_type=request.transformation_type,
        )

        # 履歴からのベース画像選択
        if request.base_history_id:
            image_path = await session_store.select_history_as_base(
                request.base_history_id
            )
            if image_path:
                full_path = settings.history_images_dir.parent / image_path
                if full_path.exists():
                    before_image = full_path.read_bytes()
                    logger.info(
                        "Using history image as base: %s", request.base_history_id
                    )

        custom_metadata = self._load_custom_session_metadata(session.id)
        pronoun = (
            character.pronoun if character else custom_metadata.get("pronoun", "僕")
        )
        # キャラクター、自分自身プロフィール、カスタムメタデータから性別を解決
        gender = character.gender if character else custom_metadata.get("gender", "man")

        costume_image_bytes = self._decode_costume_image(request.costume_image)
        provider = resolve_image_provider()
        mask_bytes = (
            self._load_mask_bytes(request.mask_image, request.mask_id)
            if provider == "novelai"
            else None
        )

        # ユーザー設定を取得（DB永続化されたnsfw_mode, difficulty）。
        # リクエストでオーバーライドされた場合はそちらを優先
        user_settings = await session_store.get_user_settings()
        history_lookback_count = clamp_history_lookback_count(
            user_settings.get("history_lookback_count")
        )
        nsfw_mode = (
            request.nsfw_mode_override
            if request.nsfw_mode_override is not None
            else user_settings["nsfw_mode"]
        )
        difficulty = (
            request.difficulty_override
            if request.difficulty_override is not None
            else user_settings["difficulty"]
        )
        bloom_calc_method = user_settings.get("bloom_calc_method", "legacy")
        language = normalize_language(
            request.language_override or user_settings.get("language")
        )

        instruction = request.instruction
        play_memory_context = ""
        if request.use_play_memory:
            from .play_memory_service import play_memory_service

            play_memory_context = await play_memory_service.build_context(
                session.id,
                enabled=True,
                language=language,
            )
            instruction += play_memory_context
        image_instruction = request.instruction
        if request.use_memory:
            image_instruction += play_memory_context
        logger.info(
            f"Effective settings from user: nsfw_mode={nsfw_mode}, "
            f"difficulty={difficulty}, language={language}"
        )

        # NovelAI のテキスト / 画像モデル（ユーザー設定 + nsfw_mode から解決）
        novelai_text_model: str | None = user_settings.get("novelai_text_model")
        novelai_image_model = resolve_user_image_model(user_settings, nsfw_mode)
        character_references = request.character_references
        if character_references and not supports_character_references(
            novelai_image_model
        ):
            logger.info(
                "Dropping %d character references (model %s does not support them)",
                len(character_references),
                novelai_image_model,
            )
            character_references = None

        self_profile: dict | None = None
        if session.self_mode:
            self_profile = await session_store.get_self_profile()
            logger.info(
                "Self mode active: self_profile=%s",
                "loaded" if self_profile else "not set",
            )
            # 自分自身プロフィールから性別・一人称を上書き
            if self_profile:
                gender = self_profile.get("gender", gender)
                pronoun = self_profile.get("pronoun", pronoun)

        return TurnContext(
            request=request,
            session=session,
            character=character,
            before_image=before_image,
            custom_metadata=custom_metadata,
            pronoun=pronoun,
            gender=gender,
            self_profile=self_profile,
            user_settings=user_settings,
            nsfw_mode=nsfw_mode,
            difficulty=difficulty,
            bloom_calc_method=bloom_calc_method,
            language=language,
            novelai_text_model=novelai_text_model,
            novelai_image_model=novelai_image_model,
            character_references=character_references,
            instruction=instruction,
            image_instruction=image_instruction,
            costume_image_bytes=costume_image_bytes,
            mask_bytes=mask_bytes,
            history_lookback_enabled=history_lookback_enabled,
            history_lookback_count=history_lookback_count,
            provider=provider,
        )

    @staticmethod
    def _decode_costume_image(costume_image: str | None) -> bytes | None:
        """衣装参照画像（Base64 / data URL）をデコードする。失敗時は None。"""
        if not costume_image:
            return None
        try:
            if costume_image.startswith("data:"):
                _, encoded = costume_image.split(",", 1)
            else:
                encoded = costume_image
            decoded = base64.b64decode(encoded)
            logger.info(f"Costume reference image: {len(decoded)} bytes")
            return decoded
        except Exception as e:
            logger.warning(f"Failed to decode costume image: {e}")
            return None

    @staticmethod
    def _load_mask_bytes(mask_image: str | None, mask_id: str | None) -> bytes | None:
        """インペイント用マスク（NovelAI 専用）を Base64 かファイルから読む。"""
        logger.info(
            f"[Inpaint Debug] mask_image provided: {mask_image is not None and len(mask_image) > 0 if mask_image else False}, mask_id: {mask_id}"
        )
        mask_bytes: bytes | None = None
        try:
            if mask_image:
                raw = mask_image
                if raw.startswith("data:"):
                    _, raw = raw.split(",", 1)
                mask_bytes = base64.b64decode(raw)
                logger.info(
                    f"[Inpaint Debug] Decoded mask_image: {len(mask_bytes)} bytes"
                )
            elif mask_id:
                if mask_id.startswith("system:"):
                    name = mask_id.split(":", 1)[1]
                    path = BASE_DIR / "images" / "masks" / name
                else:
                    safe_id = mask_id.split(":", 1)[-1]
                    path = settings.history_masks_dir / f"{safe_id}.png"
                if path and path.exists():  # type: ignore
                    mask_bytes = path.read_bytes()
                    logger.info(
                        f"[Inpaint Debug] Loaded mask from file: {path}, {len(mask_bytes)} bytes"
                    )
                else:
                    logger.warning(f"[Inpaint Debug] Mask file not found: {path}")
        except Exception as e:
            logger.warning(f"Failed to decode/load mask: {e}")

        logger.info(
            f"[Inpaint Debug] Final mask_bytes: {len(mask_bytes) if mask_bytes else 0} bytes"
        )
        return mask_bytes

    def _initial_prompt_for(self, ctx: TurnContext) -> str:
        """履歴が無い初回ターン用の初期プロンプト（性別・外見から組み立てる）。"""
        return self._build_initial_prompt(
            ctx.gender,
            ctx.character,
            ctx.self_profile,
            base_tags=ctx.custom_metadata.get("base_tags", ""),
            enable_multiple_people=ctx.request.enable_multiple_people,
        )

    async def _emit_cost_and_anlas(
        self, cost: _TurnCostState
    ) -> AsyncGenerator[StreamEvent, None]:
        """未通知の API 料金と、NovelAI なら Anlas 残高を送る。"""
        cost_event = cost.pending_event()
        if cost_event is not None:
            yield cost_event
        anlas_event = await self._get_anlas_event()
        if anlas_event:
            yield anlas_event

    @staticmethod
    def _parse_or_fallback_novelai_prompt(
        generated_prompt: str, label: str
    ) -> tuple[str, list[dict] | None]:
        """NovelAI 用 JSON を (scene, characters) に分ける。失敗時は平文として扱う。"""
        try:
            parsed = _parse_novelai_prompt_json(generated_prompt)
            if parsed:
                scene_prompt, characters = parsed
                logger.info(
                    "%s prompt split OK: %d characters, scene_len=%d",
                    label,
                    len(characters),
                    len(scene_prompt),
                )
                return scene_prompt, characters
            raise ValueError("Missing character or scene key")
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            logger.warning("%s prompt split failed, using flat prompt: %s", label, exc)
            return generated_prompt, None

    def _build_image_payload(
        self,
        ctx: TurnContext,
        prompt: str,
        characters: list[dict] | None,
        *,
        previous_prompt: str | None,
        apply_override: bool,
        stage: tuple[StageCharacter, ...] = (),
    ) -> _ImagePayload:
        """直接指定プロンプトの反映・NovelAI 品質タグ・衣装レイヤー分離をまとめて行う。

        ``characters`` には登場人物ごとのネガティブを付け、画像モデルの
        キャラクタープロンプト上限で切り詰める（人物パネルが OFF でも上限は効く）。
        一覧の人物は登録した立ち位置に置き、左の人物から順に並べる。
        """
        if characters:
            characters = attach_stage_negatives(characters, stage, ctx.stage_limit)
            characters = apply_stage_positions(characters, stage)
        final_prompt = prompt
        override = ctx.request.prompt_override_text
        if apply_override and override:
            if ctx.is_novelai or ctx.prompt_chain:
                # プロンプトオーバーライドを結合（ユーザー指定タグを追加）
                final_prompt = self._merge_prompts(prompt, override)
                logger.info(f"Merged prompt with override: {len(final_prompt)} chars")
            else:
                final_prompt = override
        if ctx.is_novelai and final_prompt:
            final_prompt = enhance_prompt_for_novelai(
                final_prompt, nsfw_mode=ctx.nsfw_mode
            )

        # 衣装レイヤー: visual と着用インベントリを分離（履歴は inventory 付きを保持）
        (
            final_prompt,
            api_prompt,
            characters,
            api_characters,
            negative_prompt,
        ) = self._prepare_clothing_layer_image_payload(
            final_prompt,
            characters,
            previous_prompt=previous_prompt,
            instruction=ctx.original_instruction,
            respect_clothing_layers=ctx.respect_clothing_layers_for_image,
            negative_prompt=ctx.request.negative_prompt,
        )
        return _ImagePayload(
            final_prompt=final_prompt,
            api_prompt=api_prompt,
            characters=characters,
            api_characters=api_characters,
            negative_prompt=negative_prompt,
        )

    async def _load_multi_character_sections(
        self,
        ctx: TurnContext,
        last_after_description: str | None,
        *,
        upsert_protagonist: bool,
        log_label: str,
    ) -> _MultiCharacterSections:
        """人物パネルの登録人物をプロンプト断片にする（FR-010）。

        テキスト用・画像用のセクションと、画像に載せる登場順の人物を返す。
        どれも同じ登場順（主人公→slot 順、画像モデルの上限で切り詰め）で作る。
        パネル OFF や取得失敗時は空の結果を返す。
        """
        if not ctx.request.multi_character_panel:
            return _MultiCharacterSections()
        try:
            async with async_session_factory() as db:
                records = await load_session_characters_for_prompt(db, ctx.session.id)
                previous_states = parse_character_states(
                    await fetch_latest_character_states(db, ctx.session.id)
                )
                latest_has_states = await latest_history_has_character_states(
                    db, ctx.session.id
                )
            looks = looks_by_id(previous_states)
            if not latest_has_states:
                # 直前の手番を一人で描いた: 主人公はその手番の姿から描く
                # (例: サロンで一人で施術した後の、複数人表示の体験の手番)
                looks = with_protagonist_look(
                    records,
                    looks,
                    extract_protagonist_tags_from_history(last_after_description),
                )
            protagonist_name, protagonist_tags = _resolve_protagonist_image_identity(
                last_after_description=last_after_description,
                character=ctx.character,
                self_profile=ctx.self_profile,
                custom_metadata=ctx.custom_metadata,
            )
            if upsert_protagonist:
                # FR-010: 初期 upsert — DB に主人公レコードが未存在で解決された
                # タグがある場合、主人公の行を作る（このタグが主人公の設定の初期値になる）。
                has_protagonist = any(r.is_protagonist for r in records)
                if not has_protagonist and protagonist_name and protagonist_tags:
                    try:
                        async with async_session_factory() as init_db:
                            await upsert_protagonist_session_character(
                                init_db,
                                ctx.session.id,
                                name=protagonist_name,
                                appearance_tags=protagonist_tags,
                            )
                            await init_db.commit()
                        # 主人公追加後のレコードをリロード
                        async with async_session_factory() as reload_db:
                            records = await load_session_characters_for_prompt(
                                reload_db, ctx.session.id
                            )
                        logger.info(
                            "[FR-010 %s] initial protagonist upsert ok", log_label
                        )
                    except Exception as init_exc:
                        logger.warning(
                            "[FR-010 %s] initial upsert failed: %s", log_label, init_exc
                        )
                logger.info(
                    "[FR-010 %s] records=%d, last_hist=%s, protagonist_name=%r, "
                    "protagonist_tags=%r",
                    log_label,
                    len(records),
                    "yes" if last_after_description is not None else "no",
                    protagonist_name,
                    (protagonist_tags or "")[:80],
                )
            roster_kwargs = {
                "limit": ctx.stage_limit,
                "protagonist_name": protagonist_name,
                "protagonist_tags": protagonist_tags,
                "looks": looks,
            }
            stage = tuple(build_stage_roster(records, **roster_kwargs))
            text_section = (
                build_session_characters_prompt_section(records, **roster_kwargs)
                or None
            )
            text_for_image = (
                build_session_characters_prompt_section(
                    records, include_profile=False, **roster_kwargs
                )
                or None
            )
            image_section = (
                build_novelai_characters_section(records, **roster_kwargs) or None
            )
            logger.info(
                "[FR-010 %s] stage=%d/%d, multi_char_image_section=%r",
                log_label,
                len(stage),
                ctx.stage_limit,
                (image_section or "")[:400],
            )
            return _MultiCharacterSections(
                text=text_section,
                text_for_image=text_for_image,
                image=image_section,
                stage=stage,
                previous_states=tuple(previous_states),
                registered_ids=frozenset(r.id for r in records),
            )
        except Exception as exc:
            logger.warning(
                "session_character fetch (%s) skipped: %s: %s",
                log_label,
                type(exc).__name__,
                exc,
            )
            return _MultiCharacterSections()

    async def _evaluate_turn_congruence(
        self,
        ctx: TurnContext,
        *,
        instruction_type: str,
        appearance_desc: str,
        timeline: list[tuple[str, str]] | None,
        attributes: list[str],
    ) -> GenderCongruenceResult | None:
        """feeling_mode=gender_aware のときだけ性別適合を判定する（self_mode は常に None）。"""
        feeling_mode = normalize_feeling_mode(
            ctx.user_settings.get("feeling_mode", "legacy")
        )
        if ctx.session.self_mode or not is_gender_aware_feeling_mode(feeling_mode):
            logger.info(
                "Feeling mode=%s — skip gender congruence for %s",
                feeling_mode,
                instruction_type,
            )
            return None
        # 判定が制限つきで NovelAI の文章 API へ向かう構成では、LLM を呼ばず規則で決める
        # (絵のタグづくり・本文と同じ操作の中の 2 回目の生成になるため)
        use_llm = (
            should_use_congruence_llm(
                feeling_mode,
                bool(ctx.user_settings.get("gender_congruence_llm_enabled", False)),
            )
            and not novelai_judge_text_limited()
        )
        congruence = await evaluate_gender_congruence(
            instruction=ctx.original_instruction,
            original_gender=ctx.gender,
            appearance_desc=appearance_desc,
            session_timeline=timeline,
            attributes=attributes,
            instruction_type=instruction_type,
            use_llm=use_llm,
            novelai_model_override=ctx.novelai_text_model,
        )
        logger.info(
            "Gender congruence (%s): mode=%s fit=%s discomfort=%s source=%s llm=%s reason=%s",
            instruction_type,
            feeling_mode,
            congruence.fit,
            congruence.should_feel_gender_discomfort,
            congruence.source,
            use_llm,
            congruence.reason,
        )
        return congruence

    @aux_text_generation
    async def _summarize_previous_situation(
        self, last_hist: Any | None, novelai_text_model: str | None
    ) -> str | None:
        """前ターンの行動とモノローグから状況サマリーを作る（行動モード）。

        初期状態レコード（instruction="初期状態"）はプレイ前の仮データなので対象外。
        失敗しても None を返して手番を止めない。補助の生成も制限つきで NovelAI へ
        向かう構成では、要約を作らない(同じ操作の中の 2 回目の生成になるため)。
        """
        if novelai_aux_text_limited():
            return None
        if not (
            last_hist and last_hist.feeling_text and last_hist.instruction != "初期状態"
        ):
            return None
        try:
            from .action_prompts import SITUATION_SUMMARY_SYSTEM_PROMPT

            summary_user = f"行動: 「{last_hist.instruction}」\n\nモノローグ:\n{last_hist.feeling_text}"
            summary_result = await llm_service.generate_text(
                system_prompt=SITUATION_SUMMARY_SYSTEM_PROMPT,
                user_prompt=summary_user,
                novelai_model_override=novelai_text_model,
            )
            record_cost(getattr(summary_result, "cost_usd", None))
            summary = summary_result.content.strip()
            logger.info("Previous situation summary: %s", summary)
            return summary
        except Exception as e:
            logger.warning("Failed to generate situation summary: %s", e)
            return None

    async def _stream_parallel_turn(
        self,
        make_text_stream: Callable[[], AsyncIterator[str]],
        generate_image: Callable[[], Awaitable[tuple[bytes, float | None, int | None]]],
        result: _ParallelTurnResult,
        *,
        text_fallback: str | None,
        log_label: str,
    ) -> AsyncGenerator[StreamEvent, None]:
        """テキストと画像を並列生成し、テキストは到着順に `text` として送る。

        画像の結果（bytes / 料金 / seed / エラー）は `result` に入れる。
        `text_fallback` があれば LLM エラー時にその文言を 1 チャンクとして送る。

        `make_text_stream` は呼ぶたびに新しいストリームを返す。提供元の内容フィルターに
        途中で止められたら、`text_reset` を送って届いた分を捨て、1 回だけ作り直す。
        作り直しも止められたら、届いた分を残して `text_filtered` を送る。

        本文を定型文に置き換えた失敗に利用者向けの理由があれば、`text_error` で知らせる。
        """
        queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()

        async def text_producer() -> None:
            failures: list[str] = []
            try:
                with collect_text_failures() as failures, filtered_text_raises():
                    for attempt in range(1, _FILTERED_TEXT_ATTEMPTS + 1):
                        try:
                            async for chunk in make_text_stream():
                                result.text_chunks.append(chunk)
                                await queue.put(
                                    StreamEvent(type="text", data={"chunk": chunk})
                                )
                            break
                        except LLMTextFilteredError as e:
                            logger.warning(
                                "%s text stopped by a content filter: attempt=%d/%d "
                                "chars=%d",
                                log_label,
                                attempt,
                                _FILTERED_TEXT_ATTEMPTS,
                                len(result.text),
                            )
                            if attempt < _FILTERED_TEXT_ATTEMPTS:
                                result.text_chunks.clear()
                                await queue.put(StreamEvent(type="text_reset", data={}))
                                continue
                            await queue.put(
                                StreamEvent(
                                    type="text_filtered", data={"message": str(e)}
                                )
                            )
            except Exception as e:
                logger.error(f"{log_label} text streaming error: {e}")
                if text_fallback and isinstance(
                    e, (LLMServiceError, LiteLLMClientError)
                ):
                    message = getattr(e, "user_message", None)
                    if message and message not in failures:
                        failures.append(message)
                    result.text_chunks.append(text_fallback)
                    await queue.put(
                        StreamEvent(type="text", data={"chunk": text_fallback})
                    )
            finally:
                if failures:
                    await queue.put(
                        StreamEvent(type="text_error", data={"message": failures[0]})
                    )
                await queue.put(StreamEvent(type="_text_done", data={}))

        async def image_producer() -> None:
            try:
                image_data, image_cost, image_seed = await generate_image()
                logger.info(
                    "%s image generated: %d bytes, cost=%s, seed=%s",
                    log_label,
                    len(image_data),
                    image_cost,
                    image_seed,
                )
                await queue.put(
                    StreamEvent(
                        type="_image_ready",
                        data={
                            "image": image_data,
                            "cost": image_cost,
                            "seed": image_seed,
                        },
                    )
                )
            except Exception as e:
                logger.error(f"{log_label} image generation error: {e}")
                await queue.put(
                    StreamEvent(type="_image_error", data={"error": str(e)})
                )

        text_task = asyncio.create_task(text_producer())
        image_task = asyncio.create_task(image_producer())
        text_done = False
        while True:
            event = await queue.get()
            if event is None:
                break
            if event.type in ("text", "text_reset", "text_filtered", "text_error"):
                yield event
            elif event.type == "_text_done":
                text_done = True
            elif event.type == "_image_ready":
                result.image_data = event.data["image"]
                result.image_cost = event.data.get("cost")
                record_cost(result.image_cost)
                result.image_seed = event.data.get("seed")
            elif event.type == "_image_error":
                result.image_error = event.data["error"]
            if text_done and (
                result.image_data is not None or result.image_error is not None
            ):
                break
        await asyncio.gather(text_task, image_task, return_exceptions=True)

    # ------------------------------------------------------------------
    # 戦略 1: 画像のみ
    # ------------------------------------------------------------------

    async def _stream_image_only_turn(
        self, ctx: TurnContext, cost: _TurnCostState
    ) -> AsyncGenerator[StreamEvent, None]:
        """画像のみモード: 心境・ゲーム状態を生成せず画像履歴だけを更新する。"""
        request = ctx.request
        text_to_image = request.image_only_text_to_image
        logger.info(
            "Image-only mode: generating an image without narrative (text_to_image=%s)",
            text_to_image,
        )
        if text_to_image and ctx.provider == "selfhost":
            # ComfyUI の編集ワークフローは text-to-image を持たないため、
            # LLM 呼び出しの前に拒否する（History は残らない）
            raise GameServiceError(
                "画像のみ（i2iなし）はセルフホスト（ComfyUI）では利用できません"
            )

        last_hist = await session_store.get_latest_history(ctx.session.id)
        previous_description: str | None
        if text_to_image:
            # 前画像の状態を引き継がず、指示・メモリ・属性だけから新規生成する
            previous_description = None
        else:
            previous_description = (
                last_hist.after_description
                if last_hist and last_hist.after_description
                else self._initial_prompt_for(ctx)
            )

        if text_to_image:
            # ベース画像を使わないので Vision による現在画像の説明も行わない
            current_description = ""
        elif ctx.prompt_chain:
            current_description = previous_description or ""
        else:
            current_description, describe_cost = await self._describe_image(
                ctx.before_image, ctx.nsfw_mode
            )
            record_cost(describe_cost)

        attributes = await session_store.get_session_attribute_texts(ctx.session.id)
        attribute_context = self._build_attribute_context(attributes)
        sections = await self._load_multi_character_sections(
            ctx,
            None
            if text_to_image
            else (last_hist.after_description if last_hist else None),
            upsert_protagonist=False,
            log_label="image-only",
        )
        spec_look = sections.protagonist_spec_look()
        if spec_look and ctx.prompt_chain and not text_to_image:
            # 手番の後に主人公の設定が変わった・固定中: 直前の姿ではなく設定の姿から描く
            previous_description = spec_look
            current_description = spec_look

        characters: list[dict] | None = None
        if ctx.prompt_chain:
            image_only_system = get_action_novelai_prompt_generation_system(
                nsfw_mode=ctx.nsfw_mode,
                language=ctx.language,
                clothing_color_consistency=request.clothing_color_consistency,
                enable_multiple_people=request.enable_multiple_people,
            )
            memory_suffix = (
                await self._get_memory_priority_suffix(ctx.language)
                if request.use_memory
                else ""
            )
            memory_suffix = append_clothing_layer_image_rule(
                memory_suffix, ctx.respect_clothing_layers_for_image
            )
            if text_to_image:
                # 前プロンプトからの保持ルールを無効化する（system 末尾に付与）
                memory_suffix += IMAGE_ONLY_TEXT_TO_IMAGE_RULE
            generated_prompt = await llm_service.generate_novelai_image_prompt(
                instruction=ctx.image_instruction + attribute_context,
                previous_prompt=previous_description,
                nsfw_mode=ctx.nsfw_mode,
                language=ctx.language,
                system_prompt_override=image_only_system,
                novelai_model_override=ctx.novelai_text_model,
                enable_multiple_people=request.enable_multiple_people,
                session_characters_section=sections.image,
                extra_system_suffix=memory_suffix,
                image_bytes=None if text_to_image else ctx.chain_source_image,
            )
            image_edit_prompt, characters = self._parse_or_fallback_novelai_prompt(
                generated_prompt, "Image-only"
            )
        else:
            (
                image_edit_prompt,
                prompt_gen_cost,
            ) = await self._generate_image_only_edit_prompt(
                instruction=ctx.image_instruction + attribute_context,
                current_description=current_description,
                nsfw_mode=ctx.nsfw_mode,
                novelai_model_override=ctx.novelai_text_model,
                use_memory=request.use_memory,
                respect_clothing_layers=ctx.respect_clothing_layers_for_image,
                session_characters_section=sections.text_for_image or "",
                language=ctx.language,
                text_to_image=text_to_image,
            )
            record_cost(prompt_gen_cost)

        payload = self._build_image_payload(
            ctx,
            image_edit_prompt,
            characters,
            previous_prompt=previous_description,
            apply_override=True,
            stage=sections.stage,
        )
        after_description = (
            self._protagonist_prompt(payload.characters, sections.stage)
            or payload.final_prompt
        )

        image_data, image_cost, image_seed = await self._generate_image(
            None if text_to_image else ctx.before_image,
            payload.api_prompt,
            nsfw_mode=ctx.nsfw_mode,
            # text-to-image ではマスクも渡さない（渡すとインペイント経路に入る）
            mask_bytes=None if text_to_image else ctx.mask_bytes,
            inpaint_strength=request.inpaint_strength,
            inpaint_noise=request.inpaint_noise,
            negative_prompt=payload.negative_prompt,
            character_references=ctx.character_references,
            seed=ctx.image_seed,
            characters=payload.api_characters,
            novelai_image_model_override=ctx.novelai_image_model,
        )
        record_cost(image_cost)

        history = await session_store.add_history(
            session_id=ctx.session.id,
            instruction=ctx.original_instruction,
            image_data=image_data,
            feeling_text="",
            before_description=current_description,
            after_description=after_description,
            instruction_type="image_only",
            seed=image_seed,
            character_states=await self._character_states_for_history(
                ctx, sections, payload.api_characters
            ),
        )
        await session_store.update_session(
            session_id=ctx.session.id,
            current_image_path=history.image_path,
        )

        yield StreamEvent(
            type="image",
            data={
                "image": base64.b64encode(image_data).decode("utf-8"),
                "history_id": history.id,
                "seed": image_seed,
            },
        )
        async for event in self._emit_cost_and_anlas(cost):
            yield event
        yield StreamEvent(
            type="complete",
            data={
                "session_id": ctx.session.id,
                "transformation_count": ctx.session.transformation_count,
                "before_desc": current_description,
                "after_desc": after_description,
                "feeling_text": "",
                "history_id": history.id,
            },
        )

    # ------------------------------------------------------------------
    # 戦略 2: 行動（場面転換画像 + モノローグ。パラメータ・タグは動かさない）
    # ------------------------------------------------------------------

    async def _stream_action_turn(
        self, ctx: TurnContext, cost: _TurnCostState
    ) -> AsyncGenerator[StreamEvent, None]:
        request = ctx.request
        logger.info("Action mode: generating scene-change image + text in parallel")

        # 開花度ベースの段階説明用に現在のstatsを取得
        action_stats = await session_store.get_or_create_session_stats(ctx.session.id)

        # セッション属性を取得（テキスト・画像プロンプトの両方に反映）
        attributes = await session_store.get_session_attribute_texts(ctx.session.id)
        attribute_context = self._build_attribute_context(attributes)
        if attributes:
            logger.info(f"Session attributes (action): {attributes}")

        # コンテキスト用に現在の画像を説明（最新履歴のafter_descriptionを再利用）
        last_hist = await session_store.get_latest_history(ctx.session.id)
        current_desc = (
            last_hist.after_description
            if last_hist and last_hist.after_description
            else None
        )
        if not current_desc:
            # 初回: 性別・外見情報から初期コンテキストを構築
            current_desc = self._initial_prompt_for(ctx)
        logger.info("current_desc:%s", current_desc)

        # サロンの過激施術: 接客画面が送る行動の手番は体験の場面だけ。
        # 未成年を思わせる姿・指示なら、LLM を呼ぶ前に止める
        session_request = (
            None
            if ctx.session.self_mode
            else await session_store.get_session_request(ctx.session.id)
        )
        experience_request = (
            session_request
            if session_request is not None and session_request.get("sensitive")
            else None
        )
        if experience_request is not None:
            _raise_if_minor_markers(
                current_desc,
                ctx.instruction,
                str(experience_request.get("wish") or ""),
                str(experience_request.get("experience") or ""),
            )

        previous_situation_summary = await self._summarize_previous_situation(
            last_hist, ctx.novelai_text_model
        )

        # 履歴+会話をマージしたタイムラインから最近の指示を取得
        recent_actions: list[tuple[str, str]] = []
        if ctx.history_lookback_enabled:
            try:
                recent_actions = await session_store.get_recent_instructions(
                    ctx.session.id,
                    limit=ctx.history_lookback_count,
                    exclude_placeholders=True,
                )
            except Exception:
                logger.debug("セッションタイムラインの取得に失敗")

        # アクションテキストプロンプトを構築
        #   - self_mode: 自分自身プロフィールの性格を使用
        #   - それ以外: テンプレート / カスタム画像のキャラクターの性格を使用
        #   - 変身前 (transformation_count==0): 日常生活プロンプト
        action_personality = ""
        action_description = ""
        if ctx.self_profile:
            action_personality = ctx.self_profile.get("personality", "")
        else:
            action_personality = ctx.character_personality
            action_description = ctx.character_description
        logger.info("action_gender=%s", ctx.gender)

        # 005: マルチキャラクター在席時のプロンプト追加
        sections = await self._load_multi_character_sections(
            ctx,
            last_hist.after_description if last_hist else None,
            upsert_protagonist=True,
            log_label="action",
        )
        spec_look = sections.protagonist_spec_look()
        if spec_look and ctx.prompt_chain:
            # 手番の後に主人公の設定が変わった・固定中: 直前の姿ではなく設定の姿から描く
            current_desc = spec_look
            if experience_request is not None:
                _raise_if_minor_markers(current_desc)

        # 行動時の性別適合。feeling_mode=gender_aware かつ self_mode 以外
        congruence = await self._evaluate_turn_congruence(
            ctx,
            instruction_type="action",
            appearance_desc=current_desc or "",
            timeline=recent_actions or None,
            attributes=attributes,
        )
        gender_discomfort = (
            congruence.should_feel_gender_discomfort if congruence else True
        )

        act_system, act_user = build_action_prompt(
            instruction=ctx.instruction,
            current_description=current_desc,
            pronoun=ctx.pronoun,
            bloom=action_stats.bloom,
            nsfw_mode=ctx.nsfw_mode,
            personality=action_personality,
            description=action_description,
            recent_actions=recent_actions or None,
            transformation_count=ctx.session.transformation_count,
            gender=ctx.gender,
            previous_situation_summary=previous_situation_summary,
            enable_multiple_people=request.enable_multiple_people,
            lookback_count=ctx.history_lookback_count,
            session_characters_section=sections.text,
            attributes=attributes,
            gender_discomfort=gender_discomfort,
        )
        # 体験の場面は、サロンが仕上げの姿のまま見せる夢として書かせ、
        # 画像でも仕上げた服を残す
        experience_image_rule = ""
        if session_request is not None:
            act_user += experience_feeling_context(session_request, ctx.language)
            experience_image_rule = experience_image_context(session_request)

        from .conversation import get_language_rules

        act_system = f"{act_system}\n\n{get_language_rules(ctx.language)}"
        if request.use_memory:
            act_system += await self._get_memory_priority_suffix(ctx.language)
        act_system = append_clothing_layer_feeling_rule(
            act_system, request.respect_clothing_layers
        )

        # 場面転換画像のプロンプト
        image_prompt, characters = await self._generate_action_image_prompt(
            ctx,
            current_desc=current_desc,
            attribute_context=attribute_context + experience_image_rule,
            multi_char_image_section=sections.image,
        )
        if experience_request is not None:
            _raise_if_minor_markers(
                image_prompt, *(str(c.get("prompt") or "") for c in characters or [])
            )
        payload = self._build_image_payload(
            ctx,
            image_prompt,
            characters,
            previous_prompt=current_desc,
            apply_override=False,
            stage=sections.stage,
        )
        if experience_request is not None:
            payload = _with_adult_image_safeguards(payload, is_novelai=ctx.is_novelai)
        # 履歴用: inventory 付き状態を保持
        prompt_desc = (
            self._protagonist_prompt(payload.characters, sections.stage)
            or payload.final_prompt
        )

        # T010: Action-specific default i2i_strength (0.85)
        inpaint_strength = (
            request.inpaint_strength if request.inpaint_strength is not None else 0.85
        )

        async def generate_scene_image() -> tuple[bytes, float | None, int | None]:
            return await self._generate_image(
                ctx.before_image,
                payload.api_prompt,
                nsfw_mode=ctx.nsfw_mode,
                mask_bytes=ctx.mask_bytes,
                inpaint_strength=inpaint_strength,
                inpaint_noise=request.inpaint_noise,
                negative_prompt=payload.negative_prompt,
                character_references=ctx.character_references,
                seed=ctx.image_seed,
                characters=payload.api_characters,
                novelai_image_model_override=ctx.novelai_image_model,
            )

        # 絵のプロンプトづくりと本文がどちらも NovelAI の文章生成になる構成では、
        # ここでは本文を作らず、プロンプトだけを履歴に残す(本文は次の操作で書く)
        pending_text: dict[str, Any] | None = None
        if self._splits_text_from_image(ctx, dress_up=False):
            pending_text = self._pending_text(
                ctx,
                _FeelingPrompt(
                    system_prompt=act_system,
                    user_prompt=act_user,
                    novelai_text_model=ctx.novelai_text_model,
                    ready=True,
                ),
            )

        # テキストと画像を並列生成
        result = _ParallelTurnResult()

        def make_text_stream() -> AsyncIterator[str]:
            if pending_text is not None:
                return _no_text()
            return llm_service.generate_feeling_stream(
                system_prompt=act_system,
                user_prompt=act_user,
                novelai_model_override=ctx.novelai_text_model,
            )

        async for event in self._stream_parallel_turn(
            make_text_stream,
            generate_scene_image,
            result,
            text_fallback="(行動テキスト生成に失敗しました)",
            log_label="Action",
        ):
            yield event

        # 画像が失敗したらテキストのみ: 前回の画像を維持し、未確定の生成タグも捨てる
        final_image = ctx.before_image
        if result.image_error:
            logger.warning(
                "Action image generation failed, falling back to text-only: %s",
                result.image_error,
            )
            prompt_desc = current_desc
        elif result.image_data is not None:
            final_image = result.image_data

        history = await session_store.add_history(
            session_id=ctx.session.id,
            instruction=ctx.original_instruction,
            image_data=final_image,
            feeling_text=result.text,
            before_description=current_desc,
            after_description=prompt_desc,
            instruction_type="action",
            seed=result.image_seed,
            character_states=(
                None
                if result.image_error
                else await self._character_states_for_history(
                    ctx, sections, payload.api_characters
                )
            ),
            pending_text=pending_text,
        )
        if history.image_path:
            await session_store.update_session(
                session_id=ctx.session.id,
                current_image_path=history.image_path,
            )

        # FR-010: 主人公の行が無ければ作り、名前を合わせる（姿は履歴に残した）
        if request.multi_character_panel:
            await _ensure_protagonist_after_turn(
                session_id=ctx.session.id,
                after_description=prompt_desc,
                character=ctx.character,
                self_profile=ctx.self_profile,
                custom_metadata=ctx.custom_metadata,
                log_label="action",
            )

        if result.image_data is not None:
            yield StreamEvent(
                type="image",
                data={
                    "image": base64.b64encode(result.image_data).decode("utf-8"),
                    "history_id": history.id,
                    "seed": result.image_seed,
                },
            )
        async for event in self._emit_cost_and_anlas(cost):
            yield event

        # US2: 周囲状況画像（NovelAI のみ）。NovelAI は生成ごとに人の操作が要るため、
        # 行動の画像に続けて 2 枚目を自動で描かない(1 回の操作で 1 枚)。NovelAI への
        # 問い合わせの回答しだいで、別の操作で描く形にする
        if (
            request.enable_surroundings_image
            and ctx.is_novelai
            and not image_generation_needs_click(ctx.provider)
        ):
            async for event in self._stream_surroundings_image(
                ctx,
                cost,
                history_id=history.id,
                before_description=current_desc,
                after_description=prompt_desc,
                attributes=attributes,
            ):
                yield event

        # 完了イベント — transformation_count は変えない
        yield StreamEvent(
            type="complete",
            data={
                "session_id": ctx.session.id,
                "transformation_count": ctx.session.transformation_count,
                "before_desc": current_desc,
                "after_desc": prompt_desc,
                "feeling_text": result.text,
                "history_id": history.id,
                **({"text_pending": pending_text["kind"]} if pending_text else {}),
            },
        )

    @aux_text_generation
    async def _generate_action_image_prompt(
        self,
        ctx: TurnContext,
        *,
        current_desc: str,
        attribute_context: str,
        multi_char_image_section: str | None,
    ) -> tuple[str, list[dict] | None]:
        """場面転換画像のプロンプトを作る。NovelAI Opus はタグ JSON、他は Vision + 編集指示。"""
        request = ctx.request
        if ctx.prompt_chain:
            tag_system = get_action_novelai_prompt_generation_system(
                nsfw_mode=ctx.nsfw_mode,
                language=ctx.language,
                clothing_color_consistency=request.clothing_color_consistency,
                enable_multiple_people=request.enable_multiple_people,
            )
            memory_suffix = (
                await self._get_memory_priority_suffix(ctx.language)
                if request.use_memory
                else ""
            )
            memory_suffix = append_clothing_layer_image_rule(
                memory_suffix, ctx.respect_clothing_layers_for_image
            )
            generated = await llm_service.generate_novelai_image_prompt(
                instruction=ctx.image_instruction + attribute_context,
                previous_prompt=current_desc,
                nsfw_mode=ctx.nsfw_mode,
                language=ctx.language,
                system_prompt_override=tag_system,
                novelai_model_override=ctx.novelai_text_model,
                enable_multiple_people=request.enable_multiple_people,
                session_characters_section=multi_char_image_section,
                extra_system_suffix=memory_suffix,
                image_bytes=ctx.chain_source_image,
            )
            prompt, characters = self._parse_or_fallback_novelai_prompt(
                generated, "Action"
            )
            logger.info("Action NovelAI Opus: generated prompt len=%d", len(prompt))
            return prompt, characters

        # 非 NovelAI: Vision LLM で現在画像を説明し、場面転換の編集指示を生成
        vision_desc, _ = await self._describe_image(ctx.before_image, ctx.nsfw_mode)
        edit_system = get_action_image_edit_system_prompt(
            image_provider=ctx.provider,
            nsfw_mode=ctx.nsfw_mode,
        )
        if request.use_memory:
            edit_system += await self._get_memory_priority_suffix(ctx.language)
        edit_system = append_clothing_layer_image_rule(
            edit_system, ctx.respect_clothing_layers_for_image
        )
        edit_user = build_action_image_edit_prompt(
            instruction=ctx.image_instruction + attribute_context,
            current_description=vision_desc,
        )
        result = await llm_service.generate_text(
            system_prompt=edit_system,
            user_prompt=edit_user,
            novelai_model_override=ctx.novelai_text_model,
        )
        record_cost(getattr(result, "cost_usd", None))
        prompt = result.content.strip()
        logger.info("Action non-NovelAI: generated edit prompt len=%d", len(prompt))
        return prompt, None

    async def _stream_surroundings_image(
        self,
        ctx: TurnContext,
        cost: _TurnCostState,
        *,
        history_id: str,
        before_description: str,
        after_description: str,
        attributes: list[str],
    ) -> AsyncGenerator[StreamEvent, None]:
        """周囲状況画像を生成して保存し、`surroundings_image` と料金・Anlas を送る。"""
        logger.info("Generating surroundings image for action...")
        reality_alter_texts = [a for a in attributes if a.startswith("[現実改変]")]
        has_reality_attrs = len(reality_alter_texts) > 0
        (
            surroundings_data,
            surroundings_cost,
            surroundings_seed,
        ) = await self._generate_surroundings_image(
            instruction=ctx.image_instruction,
            before_description=before_description,
            after_description=after_description,
            nsfw_mode=ctx.nsfw_mode,
            include_people=ctx.request.surroundings_include_people,
            is_reality_change=has_reality_attrs,
            reality_alter_descriptions=reality_alter_texts
            if has_reality_attrs
            else None,
            novelai_model_override=ctx.novelai_text_model,
            novelai_image_model_override=ctx.novelai_image_model,
        )
        record_cost(surroundings_cost)
        if surroundings_data is None:
            logger.info("Surroundings image generation skipped or failed")
            return

        surroundings_dir = settings.history_images_dir
        surroundings_dir.mkdir(parents=True, exist_ok=True)
        surroundings_path = surroundings_dir / f"surroundings_{uuid.uuid4().hex}.png"
        surroundings_path.write_bytes(surroundings_data)
        # 相対パスで保存する（例: history_images/surroundings_xxx.png）
        surroundings_image_path = str(
            surroundings_path.relative_to(settings.history_images_dir.parent)
        )
        await session_store.update_history_surroundings(
            history_id=history_id,
            surroundings_image_path=surroundings_image_path,
        )
        yield StreamEvent(
            type="surroundings_image",
            data={
                "image": base64.b64encode(surroundings_data).decode("utf-8"),
                "history_id": history_id,
                "seed": surroundings_seed,
            },
        )
        async for event in self._emit_cost_and_anlas(cost):
            yield event
        logger.info("Surroundings image saved: %s", surroundings_image_path)

    # ------------------------------------------------------------------
    # 戦略 3: 着せ替え / 現実改変（タグ・パラメータ・エンディング・実績まで）
    # ------------------------------------------------------------------

    async def _stream_transformation_turn(
        self, ctx: TurnContext, cost: _TurnCostState
    ) -> AsyncGenerator[StreamEvent, None]:
        request = ctx.request
        is_reality = request.is_reality

        # 依頼モード: 施術の手数を使い切っていたら、画像生成や LLM を呼ぶ前に止める
        # (自分自身モードは対象外)
        session_request = (
            None
            if ctx.session.self_mode
            else await session_store.get_session_request(ctx.session.id)
        )
        if session_request is not None:
            remaining = turns_remaining(
                session_request,
                await session_store.get_request_evaluations(ctx.session.id),
            )
            if remaining is not None and remaining <= 0:
                raise GameServiceError(
                    "施術の手数を使い切りました", code="request_turn_limit"
                )

        # 現在のstatsを取得 (T059: 開花度ベースの心理段階)
        current_stats = await session_store.get_or_create_session_stats(ctx.session.id)
        current_bloom = current_stats.bloom

        # 前回のプロンプト（NovelAI Opus では Vision の代わりに使う）
        last_history = await session_store.get_latest_history(ctx.session.id)
        previous_prompt: str | None = None
        if ctx.prompt_chain:
            if last_history and last_history.after_description:
                previous_prompt = last_history.after_description
            else:
                # 初回: 性別・外見情報から初期プロンプトを構築
                previous_prompt = self._initial_prompt_for(ctx)
            logger.info(
                f"NovelAI Opus mode: previous_prompt={'yes' if previous_prompt else 'no'}"
            )

        # 2. 現在の画像を説明 (NovelAI Opusモードではスキップ)
        if ctx.prompt_chain:
            before_desc = previous_prompt or ""
            logger.info("NovelAI Opus mode: Skipping Vision LLM (describe_image)")
        else:
            logger.info("Describing current image via LLaVA...")
            before_desc, describe_cost = await self._describe_image(
                ctx.before_image, ctx.nsfw_mode
            )
            record_cost(describe_cost)
        logger.debug("Before: %s...", before_desc[:100] if before_desc else "empty")

        # 2.1 セッション属性を取得（プロンプトに反映）
        attributes = await session_store.get_session_attribute_texts(ctx.session.id)
        attribute_context = self._build_attribute_context(attributes)
        if attributes:
            logger.info(f"Session attributes: {attributes}")

        # 3. 履歴文脈（プロンプト直接指定時は画像側へ載せない）
        logger.info(
            f"Generating image edit prompt... (type={request.transformation_type})"
        )
        history_context = ""
        if ctx.history_lookback_enabled:
            try:
                recent_history = await session_store.get_recent_instructions(
                    ctx.session.id,
                    limit=ctx.history_lookback_count,
                    exclude_placeholders=True,
                )
                history_context = build_history_context(recent_history)
            except Exception:
                logger.debug("変身用セッションタイムラインの取得に失敗")
        image_history_context = "" if request.prompt_override_text else history_context

        # 005: マルチキャラクター在席時は登録済みキャラのタグを画像プロンプトに注入 (FR-010)
        logger.info(
            "[FR-010 dress-up] enable_multiple_people=%s",
            request.enable_multiple_people,
        )
        sections = await self._load_multi_character_sections(
            ctx,
            last_history.after_description if last_history else None,
            upsert_protagonist=True,
            log_label="dress-up",
        )
        spec_look = sections.protagonist_spec_look()
        if spec_look and ctx.prompt_chain:
            # 手番の後に主人公の設定が変わった・固定中: 直前の姿ではなく設定の姿から描く
            previous_prompt = spec_look
            before_desc = spec_look

        # 性別適合判定（gender_aware かつ通常着せ替えのみ。現実改変は対象外）
        congruence: GenderCongruenceResult | None = None
        if not is_reality:
            timeline: list[tuple[str, str]] = []
            try:
                # 直近 30 件を古い順で受け取る(判定側は末尾の 12 件を直近として読む)
                timeline = await session_store.get_recent_instructions(
                    ctx.session.id, limit=30, exclude_placeholders=True
                )
            except Exception:
                logger.debug("congruence timeline fetch skipped")
            congruence = await self._evaluate_turn_congruence(
                ctx,
                instruction_type="dress_up",
                appearance_desc=before_desc,
                timeline=timeline,
                attributes=attributes,
            )
        suppress_gender_image_cues = (
            congruence is not None and not congruence.should_feel_gender_discomfort
        )

        # 画像編集プロンプト（Opus はタグ JSON、現実改変 / 衣装変更は各生成器）
        (
            image_edit_prompt,
            characters,
            generated_novelai_prompt,
        ) = await self._generate_transformation_prompt(
            ctx,
            before_desc=before_desc,
            previous_prompt=previous_prompt,
            attribute_context=attribute_context,
            image_history_context=image_history_context,
            multi_char_image_section=sections.image,
            suppress_gender_image_cues=suppress_gender_image_cues,
        )
        if characters and sections.stage:
            # 指示対象外・姿を固定した人物は、LLM の出力に関わらず今の姿で描く
            characters = keep_bystander_looks(characters, sections.stage)
        targets = self._resolve_turn_targets(ctx, sections, generated_novelai_prompt)
        payload = self._build_image_payload(
            ctx,
            image_edit_prompt,
            characters,
            previous_prompt=previous_prompt,
            apply_override=True,
            stage=sections.stage,
        )
        after_desc = self._infer_after_description(
            ctx,
            payload,
            generated_novelai_prompt=generated_novelai_prompt,
            stage=sections.stage,
        )
        used_openings = await self._collect_used_openings(ctx.session.id)
        observed_changes = (
            None
            if targets.protagonist
            else self._observed_changes(targets, payload.characters)
        )

        async def generate_after_image() -> tuple[bytes, float | None, int | None]:
            return await self._generate_image(
                ctx.before_image,
                payload.api_prompt,
                ctx.costume_image_bytes,
                nsfw_mode=ctx.nsfw_mode,
                mask_bytes=ctx.mask_bytes,
                inpaint_strength=request.inpaint_strength,
                inpaint_noise=request.inpaint_noise,
                negative_prompt=payload.negative_prompt,
                character_references=ctx.character_references,
                seed=ctx.image_seed,
                characters=payload.api_characters,
                novelai_image_model_override=ctx.novelai_image_model,
            )

        feeling_kwargs: dict[str, Any] = {
            "before_desc": before_desc,
            "after_desc": after_desc,
            "current_bloom": current_bloom,
            "attributes": attributes,
            "used_openings": used_openings,
            "congruence": congruence,
            "history_context": history_context,
            "session_characters_section": sections.text,
            "observed_changes": observed_changes,
        }
        # 依頼モード: 主人公の姿が変わる手番だけ評価する(自分自身モードは対象外)
        if not targets.protagonist:
            session_request = None
        request_turn = _RequestTurnState()
        # 絵のプロンプトづくりと本文がどちらも NovelAI の文章生成になる構成では、
        # ここでは本文を作らず、プロンプトだけを履歴に残す(本文は次の操作で書く)
        pending_text: dict[str, Any] | None = None
        if self._splits_text_from_image(ctx, dress_up=not is_reality):
            prompt = await self._capture_feeling_prompt(
                ctx, feeling_kwargs, for_request=session_request is not None
            )
            pending_text = self._pending_text(
                ctx, prompt, max_tokens=_FEELING_MAX_TOKENS
            )
            if session_request is not None:
                pending_text["kind"] = PENDING_TEXT_REQUEST
                pending_text["request"] = {
                    "current_look": after_desc,
                    "instruction": ctx.original_instruction,
                    **self._request_look_args(ctx, feeling_kwargs),
                }

        def make_text_stream() -> AsyncIterator[str]:
            if pending_text is not None:
                return _no_text()
            if session_request is not None:
                return self._request_feeling_stream(
                    ctx,
                    session_request,
                    request_turn,
                    current_look=after_desc,
                    feeling_kwargs=feeling_kwargs,
                )
            return self._transformation_feeling_stream(ctx, **feeling_kwargs)

        # 4. 真の並列処理: テキストは到着順に送り、画像は完了を待つ
        result = _ParallelTurnResult()
        async for event in self._stream_parallel_turn(
            make_text_stream,
            generate_after_image,
            result,
            text_fallback=None,
            log_label="Transformation",
        ):
            yield event

        if result.image_error:
            raise GameServiceError(f"画像生成エラー: {result.image_error}")
        if result.image_data is None:
            raise GameServiceError("画像が生成されませんでした")

        # 4.5 タグ分類 (T023)。Jev が有効なときは判定を突き合わせる。
        # 主人公以外の対象人物のパラメータは履歴の人物ごとの状態に残すため、保存前に計算する
        tags = await resolve_tags(ctx.original_instruction)
        stats_updates = self._advance_character_stats(ctx, targets, sections, tags)

        # 依頼モード: 評価に失敗した手番も手数に数えるため、失敗の印を残す。
        # 本文を次の操作で書く手番は、採点待ちの印を残す
        stored_evaluation = request_turn.evaluation
        if session_request is not None and stored_evaluation is None:
            stored_evaluation = dict(
                REQUEST_EVALUATION_PENDING
                if pending_text is not None
                else REQUEST_EVALUATION_FAILED
            )

        # 5. 履歴に追加
        history = await session_store.add_history(
            session_id=ctx.session.id,
            instruction=ctx.original_instruction,
            image_data=result.image_data,
            feeling_text=result.text,
            before_description=before_desc,
            after_description=after_desc,
            instruction_type=request.instruction_type or "dress_up",
            seed=result.image_seed,
            character_states=await self._character_states_for_history(
                ctx, sections, payload.api_characters, stats_updates=stats_updates
            ),
            request_evaluation=stored_evaluation,
            pending_text=pending_text,
        )

        # FR-010: 主人公の行が無ければ作り、名前を合わせる（姿は履歴に残した）
        if request.multi_character_panel:
            await _ensure_protagonist_after_turn(
                session_id=ctx.session.id,
                after_description=after_desc,
                character=ctx.character,
                self_profile=ctx.self_profile,
                custom_metadata=ctx.custom_metadata,
                log_label="dress-up",
            )

        outcome = _TransformationOutcome(
            history=history,
            before_desc=before_desc,
            after_desc=after_desc,
            full_text=result.text,
            image_data=result.image_data,
            image_seed=result.image_seed,
            dress_up_characters=payload.characters,
            congruence=congruence,
            tags=tags,
            targets=targets,
            session_request=session_request,
            request_evaluation=stored_evaluation,
            text_pending=pending_text.get("kind") if pending_text else None,
        )
        async for event in self._stream_post_turn_events(ctx, cost, outcome):
            yield event

    @staticmethod
    def _pending_text(
        ctx: TurnContext, prompt: _FeelingPrompt, *, max_tokens: int | None = None
    ) -> dict[str, Any]:
        """履歴に残す、まだ書いていない本文のプロンプト(pending_text_json の中身)。"""
        return {
            "kind": PENDING_TEXT_FEELING,
            "system_prompt": prompt.system_prompt,
            "user_prompt": prompt.user_prompt,
            "language": ctx.language,
            "novelai_text_model": prompt.novelai_text_model,
            "max_tokens": max_tokens,
        }

    async def _generate_transformation_prompt(
        self,
        ctx: TurnContext,
        *,
        before_desc: str,
        previous_prompt: str | None,
        attribute_context: str,
        image_history_context: str,
        multi_char_image_section: str | None,
        suppress_gender_image_cues: bool,
    ) -> tuple[str, list[dict] | None, str | None]:
        """画像編集プロンプトを生成する。

        Returns:
            (プロンプト, character/scene 分離結果, Opus の生 JSON 応答)
        """
        request = ctx.request
        if ctx.prompt_chain:
            memory_suffix = (
                await self._get_memory_priority_suffix(ctx.language)
                if request.use_memory
                else ""
            )
            memory_suffix = append_clothing_layer_image_rule(
                memory_suffix, ctx.respect_clothing_layers_for_image
            )
            generated = await llm_service.generate_novelai_image_prompt(
                instruction=(
                    ctx.image_instruction + attribute_context + image_history_context
                ),
                previous_prompt=previous_prompt,
                nsfw_mode=ctx.nsfw_mode,
                language=ctx.language,
                clothing_color_consistency=request.clothing_color_consistency,
                enable_multiple_people=request.enable_multiple_people,
                novelai_model_override=ctx.novelai_text_model,
                session_characters_section=multi_char_image_section,
                extra_system_suffix=memory_suffix,
                suppress_gender_discomfort_cues=suppress_gender_image_cues,
                image_bytes=ctx.chain_source_image,
            )
            prompt, characters = self._parse_or_fallback_novelai_prompt(
                generated, "Dress-up"
            )
            logger.info(
                "NovelAI Opus: Generated prompt len=%d, split=%s",
                len(prompt),
                characters is not None,
            )
            return prompt, characters, generated
        if request.is_reality:
            # 現実改変用プロンプト生成（T016: image_provider対応）
            prompt, prompt_gen_cost = await self._generate_reality_edit_prompt(
                instruction=ctx.image_instruction + attribute_context,
                current_description=before_desc,
                nsfw_mode=ctx.nsfw_mode,
                image_provider=ctx.provider,
                novelai_model_override=ctx.novelai_text_model,
                use_memory=request.use_memory,
                respect_clothing_layers=ctx.respect_clothing_layers_for_image,
                history_context=image_history_context,
            )
        else:
            # 衣装変更用プロンプト生成
            prompt, prompt_gen_cost = await self._generate_image_edit_prompt(
                instruction=ctx.image_instruction + attribute_context,
                current_description=before_desc,
                nsfw_mode=ctx.nsfw_mode,
                novelai_model_override=ctx.novelai_text_model,
                use_memory=request.use_memory,
                suppress_gender_discomfort_cues=suppress_gender_image_cues,
                respect_clothing_layers=ctx.respect_clothing_layers_for_image,
                history_context=image_history_context,
            )
        record_cost(prompt_gen_cost)
        return prompt, None, None

    @staticmethod
    def _resolve_turn_targets(
        ctx: TurnContext,
        sections: _MultiCharacterSections,
        generated_novelai_prompt: str | None,
    ) -> TurnTargets:
        """この手番の指示で姿が変わる人物を決める。

        人物パネルを使わない手番は従来どおり主人公だけ。使う手番は、画像プロンプトの
        LLM が宣言した ``targets``（無ければ主語のない指示の既定の向き先）から、
        指示対象外・姿の固定を除いた人物にする。
        """
        if not ctx.request.multi_character_panel or not sections.stage:
            return TurnTargets()
        declared = parse_declared_targets(generated_novelai_prompt, sections.stage)
        targets = resolve_turn_targets(sections.stage, declared)
        logger.info(
            "Turn targets: declared=%s -> %s (protagonist=%s)",
            declared,
            [m.ref for m in targets.members],
            targets.protagonist,
        )
        return targets

    @staticmethod
    def _observed_changes(
        targets: TurnTargets, characters: list[dict] | None
    ) -> tuple[tuple[str, str, str], ...]:
        """主人公以外の対象人物ごとの (名前, 変化前の姿, 変化後の姿)。心境の入力に使う。"""
        after_by_index = {
            entry.get("stage_index"): entry.get("prompt")
            for entry in characters or []
            if isinstance(entry.get("stage_index"), int)
        }
        changes: list[tuple[str, str, str]] = []
        for member in targets.others:
            after = after_by_index.get(ref_to_stage_index(member.ref))
            changes.append(
                (
                    member.name,
                    member.look_tags or member.appearance_natural,
                    after.strip() if isinstance(after, str) else "",
                )
            )
        return tuple(changes)

    @staticmethod
    def _advance_character_stats(
        ctx: TurnContext,
        targets: TurnTargets,
        sections: _MultiCharacterSections,
        tags: TransformationTags,
    ) -> dict[str, dict[str, int]]:
        """主人公以外で指示の対象になった人物のパラメータを進める（人物 ID ごと）。

        計算は主人公と同じ（衣装タグ・難易度・計算方式・現実改変の追加変化）。
        性別適合の判定は主人公の元の性別に基づくため、他の人物には使わない。
        自分自身モードはパラメータを追跡しないため何もしない。
        """
        if ctx.session.self_mode or not targets.others:
            return {}
        previous = {
            entry["character_id"]: entry.get("stats")
            for entry in sections.previous_states
        }
        updates: dict[str, dict[str, int]] = {}
        for member in targets.others:
            if member.record_id is None:
                continue
            current = {
                **CHARACTER_STATS_DEFAULTS,
                **(previous.get(member.record_id) or {}),
            }
            stats = SessionStats(
                session_id=ctx.session.id,
                bloom=current["bloom"],
                shame=current["shame"],
                adaptation=current["adaptation"],
                difficulty=ctx.difficulty,
            )
            bloom_delta, shame_delta, adaptation_delta = calculate_parameter_change(
                tags, stats, bloom_calc_method=ctx.bloom_calc_method
            )
            if ctx.request.is_reality:
                bloom_boost, shame_boost, adaptation_boost = reality_parameter_boost()
                bloom_delta += bloom_boost
                shame_delta += shame_boost
                adaptation_delta += adaptation_boost
            new_stats = apply_parameter_change(
                stats, bloom_delta, shame_delta, adaptation_delta
            )
            updates[member.record_id] = {
                "bloom": new_stats.bloom,
                "shame": new_stats.shame,
                "adaptation": new_stats.adaptation,
                "transformation_count": current["transformation_count"] + 1,
            }
            logger.info(
                "Character stats advanced: %s %s -> %s",
                member.ref,
                current,
                updates[member.record_id],
            )
        return updates

    @staticmethod
    async def _character_states_for_history(
        ctx: TurnContext,
        sections: _MultiCharacterSections,
        characters: list[dict] | None,
        *,
        stats_updates: dict[str, dict[str, int]] | None = None,
    ) -> list[dict] | None:
        """この手番で描いた各人物の姿（履歴に残す値）。記録しない手番は None。

        人物パネルが OFF のとき・人物ごとのタグもパラメータの更新も無いとき
        （非 Opus、分割失敗）は None を返し、直前に記録した姿がそのまま続く。
        """
        if not ctx.request.multi_character_panel or not sections.stage:
            return None
        if not characters and not stats_updates:
            return None
        protagonist_id: str | None = None
        if any(m.is_protagonist and m.record_id is None for m in sections.stage):
            # 初回ターンなどで主人公の行が後から作られた場合、その ID で記録する
            try:
                async with async_session_factory() as db:
                    row = await fetch_protagonist_session_character(db, ctx.session.id)
                protagonist_id = row.id if row else None
            except Exception as exc:  # noqa: BLE001 - 主人公の記録だけを諦める
                logger.warning(
                    "protagonist lookup for character states failed: %s: %s",
                    type(exc).__name__,
                    exc,
                )
        return build_character_states(
            sections.previous_states,
            sections.stage,
            characters,
            sections.registered_ids,
            protagonist_id=protagonist_id,
            stats_updates=stats_updates,
        )

    @staticmethod
    def _protagonist_prompt(
        characters: list[dict] | None, stage: Sequence[StageCharacter] = ()
    ) -> str | None:
        """人物ごとの出力から主人公のタグを取り出す（空なら None）。

        登場人物一覧があれば主人公の登場順（ref）で探す。LLM が並べ替えても
        別の人物のタグを主人公の姿として履歴に残さないため。見つからなければ先頭。
        """
        if not characters:
            return None
        entry = characters[0]
        protagonist_index = next(
            (i for i, member in enumerate(stage) if member.is_protagonist), None
        )
        if protagonist_index is not None:
            entry = next(
                (c for c in characters if c.get("stage_index") == protagonist_index),
                entry,
            )
        prompt = entry.get("prompt")
        return prompt if isinstance(prompt, str) and prompt.strip() else None

    @staticmethod
    def _infer_after_description(
        ctx: TurnContext,
        payload: _ImagePayload,
        *,
        generated_novelai_prompt: str | None,
        stage: Sequence[StageCharacter] = (),
    ) -> str:
        """履歴と心境入力に使う「変身後の姿」の説明を決める。

        Opus では生成プロンプトそのもの（レイヤーON時は inventory 付きの
        character プロンプトを優先）、それ以外は指示文から組み立てる。
        """
        if ctx.prompt_chain:
            protagonist_prompt = GameService._protagonist_prompt(
                payload.characters, stage
            )
            if protagonist_prompt:
                return protagonist_prompt
            if payload.final_prompt.strip():
                return payload.final_prompt
            if generated_novelai_prompt:
                return generated_novelai_prompt
            return f"{ctx.instruction}に変身した姿"
        if ctx.request.is_reality:
            return f"「{ctx.instruction}」という現実改変により変化した姿"
        after_desc = f"{ctx.instruction}に変身した姿"
        if (
            ctx.respect_clothing_layers_for_image
            and payload.final_prompt.strip()
            and "WORN_UNDER_LAYERS:" in payload.final_prompt
        ):
            # 非Opusでも inventory 行があれば心境入力へ載せる
            after_desc = f"{after_desc}\n\n{payload.final_prompt}"
        return after_desc

    @staticmethod
    async def _collect_used_openings(session_id: str) -> list[str]:
        """最近の心境の書き出し（先頭30文字）を集める（US3 重複排除）。"""
        used_openings: list[str] = []
        try:
            recent_history = await session_store.get_history(session_id)
            for h in recent_history[-10:]:
                if h.feeling_text:
                    opening_sig = h.feeling_text[:30].split("\n")[0]
                    if opening_sig:
                        used_openings.append(opening_sig)
        except Exception:
            logger.debug("Could not extract used_openings from history")
        return used_openings

    def _transformation_feeling_stream(
        self,
        ctx: TurnContext,
        *,
        before_desc: str,
        after_desc: str,
        current_bloom: int,
        attributes: list[str],
        used_openings: list[str],
        congruence: GenderCongruenceResult | None,
        history_context: str,
        session_characters_section: str | None = None,
        observed_changes: tuple[tuple[str, str, str], ...] | None = None,
        request_feeling: _RequestFeeling | None = None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """自分自身モード / 依頼モード / 現実改変 / 衣装変更のどれかの心境ストリームを返す。

        ``observed_changes`` がある手番（主人公以外だけが対象）は、どのモードでも
        主人公が他の人物の変化を見た反応として書く。``request_feeling`` があれば、
        現実改変と衣装変更のどちらも依頼モードの心境で書く。``capture`` を渡すと
        生成せず、組み立てたプロンプトだけをそこへ入れる。
        """
        request = ctx.request
        if observed_changes is not None:
            return self._generate_observer_feeling_stream(
                instruction=ctx.instruction,
                pronoun=ctx.pronoun,
                changes=observed_changes,
                protagonist_look=after_desc,
                is_reality=request.is_reality,
                personality=ctx.character_personality,
                description=ctx.character_description,
                attributes=attributes,
                language=ctx.language,
                enable_multiple_people=request.enable_multiple_people,
                novelai_model_override=ctx.novelai_text_model,
                use_memory=request.use_memory,
                history_context=history_context,
                session_characters_section=session_characters_section,
                capture=capture,
            )
        common = {
            "before_desc": before_desc,
            "after_desc": after_desc,
            "instruction": ctx.instruction,
            "nsfw_mode": ctx.nsfw_mode,
            "language": ctx.language,
            "enable_multiple_people": request.enable_multiple_people,
            "novelai_model_override": ctx.novelai_text_model,
            "use_memory": request.use_memory,
            "respect_clothing_layers": request.respect_clothing_layers,
            "history_context": history_context,
            "session_characters_section": session_characters_section,
            "capture": capture,
        }
        if ctx.session.self_mode and ctx.self_profile:
            # 自分自身モード: プロフィールベースのテキスト、心理段階なし (US5)
            return self._generate_self_mode_feeling_stream(
                self_profile=ctx.self_profile, **common
            )
        if request_feeling is not None:
            # 依頼モード: 本人が頼んだ姿なので、強制された変身として書く心理段階を使わない
            return self._generate_request_feeling_stream(
                request_feeling=request_feeling,
                is_reality=request.is_reality,
                pronoun=ctx.pronoun,
                bloom=current_bloom,
                attributes=attributes,
                transformation_count=ctx.session.transformation_count,
                personality=ctx.character_personality,
                description=ctx.character_description,
                used_openings=used_openings,
                **common,
            )
        if request.is_reality:
            return self._generate_reality_feeling_stream(
                pronoun=ctx.pronoun,
                bloom=current_bloom,
                attributes=attributes,
                **common,
            )
        return self._generate_feeling_stream(
            pronoun=ctx.pronoun,
            bloom=current_bloom,
            attributes=attributes,
            transformation_count=ctx.session.transformation_count,
            personality=ctx.character_personality,
            description=ctx.character_description,
            used_openings=used_openings,
            gender_congruence=congruence,
            **common,
        )

    async def _generate_request_feeling_stream(
        self,
        *,
        request_feeling: _RequestFeeling,
        is_reality: bool,
        before_desc: str,
        after_desc: str,
        instruction: str,
        pronoun: str,
        bloom: int,
        attributes: list[str] | None,
        transformation_count: int,
        personality: str,
        description: str,
        used_openings: list[str] | None,
        nsfw_mode: bool,
        language: str,
        enable_multiple_people: bool,
        novelai_model_override: str | None,
        use_memory: bool,
        respect_clothing_layers: bool,
        history_context: str,
        session_characters_section: str | None,
        capture: _FeelingPrompt | None = None,
    ) -> AsyncGenerator[str, None]:
        """依頼モードの心境をストリーミング生成する(着せ替え・現実改変の共通)。"""
        system_prompt, user_prompt = build_request_feeling_prompt(
            before_desc=before_desc,
            after_desc=after_desc,
            instruction=instruction,
            is_reality=is_reality,
            bloom=bloom,
            pronoun=pronoun,
            attributes=attributes,
            nsfw_mode=nsfw_mode,
            transformation_count=transformation_count,
            personality=personality,
            description=description,
            tsf_attitude=request_feeling.tsf_attitude,
            used_openings=used_openings,
            enable_multiple_people=enable_multiple_people,
            session_characters_section=session_characters_section,
        )
        user_prompt += history_context + request_feeling.block
        from .conversation import get_language_rules

        system_prompt = f"{system_prompt}\n\n{get_language_rules(language)}"
        if use_memory:
            system_prompt += await self._get_memory_priority_suffix(language)

        system_prompt = append_clothing_layer_feeling_rule(
            system_prompt, respect_clothing_layers
        )
        async for chunk in self._stream_feeling(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            language=language,
            error_context="依頼モード心境ストリーミングエラー",
            novelai_model_override=novelai_model_override,
            capture=capture,
        ):
            yield chunk

    async def _request_feeling_stream(
        self,
        ctx: TurnContext,
        session_request: dict,
        state: _RequestTurnState,
        *,
        current_look: str,
        feeling_kwargs: dict[str, Any],
    ) -> AsyncGenerator[str, None]:
        """依頼モード: この手番の姿を評価してから、評価を織り込んだ心境を流す。

        評価は画像生成と並列のテキスト側で行う。失敗しても依頼の願いだけを添えて続ける。
        補助の生成も制限つきで NovelAI へ向かう構成では、評価と心境を別々に呼ぶと
        1 回の操作で NovelAI の文章生成が 2 回になるので、1 回の生成にまとめる。
        """
        if novelai_aux_text_limited():
            async for chunk in self._request_reaction_stream(
                ctx,
                session_request,
                state,
                current_look=current_look,
                feeling_kwargs=feeling_kwargs,
            ):
                yield chunk
            return
        # 前の手番の満足度(この手番の評価はまだ履歴に無い)。反応の明暗を上下に合わせる
        try:
            previous = previous_satisfaction(
                await session_store.get_request_evaluations(ctx.session.id)
            )
        except Exception as error:
            logger.warning(
                "Previous request evaluation lookup failed: %s: %s",
                type(error).__name__,
                error,
            )
            previous = None
        if not state.evaluated:
            state.evaluation = await session_request_service.evaluate_turn(
                session_request,
                current_look=current_look,
                instruction=ctx.original_instruction,
                language=ctx.language,
                novelai_model=ctx.novelai_text_model,
                **self._request_look_args(ctx, feeling_kwargs),
            )
            state.evaluated = True
        async for chunk in self._transformation_feeling_stream(
            ctx,
            **feeling_kwargs,
            request_feeling=_RequestFeeling(
                block=feeling_context(
                    session_request,
                    state.evaluation,
                    ctx.language,
                    previous=previous,
                ),
                tsf_attitude=await self._request_tsf_attitude(ctx),
            ),
        ):
            yield chunk

    @staticmethod
    def _request_look_args(
        ctx: TurnContext, feeling_kwargs: dict[str, Any]
    ) -> dict[str, Any]:
        """依頼の評価に渡す、姿の読み方(手番前の姿・タグ列かどうか)。"""
        return {
            # Opus 以外では変身後の説明がこの手番の指示しか書いていないため、
            # 画像から読んだ手番前の姿を一緒に渡し、前の手番までの装いも判定に含める
            "previous_look": None
            if ctx.prompt_chain
            else str(feeling_kwargs.get("before_desc") or ""),
            # Opus の姿はタグ列。根拠をタグ単位で照合する
            "look_is_tags": ctx.prompt_chain,
        }

    @staticmethod
    async def _request_tsf_attitude(ctx: TurnContext) -> str:
        """頼んでいない体の変化への反応を決める「TSFへの態度」。

        人物パネルの主人公の設定を優先し、無ければテンプレート / カスタム画像の
        キャラクターの設定を使う。どちらも無ければ空(性格から想像させる)。
        """
        try:
            profile = await session_store.get_protagonist_profile(ctx.session.id)
        except Exception as error:
            logger.warning(
                "Protagonist profile lookup failed: %s: %s",
                type(error).__name__,
                error,
            )
            profile = None
        return (
            str((profile or {}).get("tsf_attitude") or "").strip()
            or str(getattr(ctx.character, "tsf_attitude", "") or "")
            or str(ctx.custom_metadata.get("tsf_attitude") or "")
        )

    async def _capture_feeling_prompt(
        self,
        ctx: TurnContext,
        feeling_kwargs: dict[str, Any],
        *,
        for_request: bool,
    ) -> _FeelingPrompt:
        """心境を生成せずに、そのプロンプトだけを組み立てる。

        for_request なら依頼モードの心境(依頼のブロックは足さない。採点と反応を
        1 回で作る側が足す)。
        """
        capture = _FeelingPrompt()
        request_feeling = (
            _RequestFeeling(
                block="", tsf_attitude=await self._request_tsf_attitude(ctx)
            )
            if for_request
            else None
        )
        async for _ in self._transformation_feeling_stream(
            ctx, **feeling_kwargs, request_feeling=request_feeling, capture=capture
        ):
            pass
        if not capture.ready:
            raise GameServiceError("心境のプロンプトを組み立てられませんでした")
        return capture

    @staticmethod
    async def _previous_scored_evaluation(session_id: str) -> dict | None:
        """直近の採点済みの手番の評価(採点待ち・失敗の印は除く)。無ければ None。"""
        try:
            scored = scored_evaluations(
                await session_store.get_request_evaluations(session_id)
            )
        except Exception as error:
            logger.warning(
                "Previous request evaluation lookup failed: %s: %s",
                type(error).__name__,
                error,
            )
            return None
        return scored[-1] if scored else None

    async def _request_reaction_stream(
        self,
        ctx: TurnContext,
        session_request: dict,
        state: _RequestTurnState,
        *,
        current_look: str,
        feeling_kwargs: dict[str, Any],
    ) -> AsyncGenerator[str, None]:
        """依頼モード: 採点と反応を 1 回の生成で作り、反応の本文だけを流す。"""
        prompt = await self._capture_feeling_prompt(
            ctx, feeling_kwargs, for_request=True
        )
        reaction = RequestReaction()
        try:
            async for chunk in session_request_service.stream_reaction_with_evaluation(
                session_request,
                reaction,
                feeling_system=prompt.system_prompt,
                feeling_user=prompt.user_prompt,
                current_look=current_look,
                instruction=ctx.original_instruction,
                language=ctx.language,
                novelai_model=ctx.novelai_text_model,
                previous_evaluation=await self._previous_scored_evaluation(
                    ctx.session.id
                ),
                **self._request_look_args(ctx, feeling_kwargs),
            ):
                yield chunk
        except (LLMServiceError, LiteLLMClientError) as error:
            logger.error("依頼モードの採点と反応の生成エラー: %s", error)
            note_text_failure(error)
            if ctx.language == "en":
                yield "(Failed to generate inner monologue)"
            else:
                yield "(心境生成に失敗しました)"
            return
        state.evaluation = reaction.evaluation

    def _splits_text_from_image(self, ctx: TurnContext, *, dress_up: bool) -> bool:
        """絵のプロンプトづくりと本文の両方が、制限つきで NovelAI の文章生成へ向かう手番か。

        そのときは 1 回目の操作で絵まで作り、本文は別の操作(心境を聞く)で書く。
        dress_up は着せ替え(現実改変・行動ではない)の手番かどうか。
        """
        if not novelai_main_text_limited():
            return False
        if ctx.is_novelai_opus:
            return novelai_tag_text_limited()
        # Opus 以外: 着せ替えの編集指示は NovelAI の文章 API を使わない。
        # 現実改変と行動の編集指示は補助の生成で、送り先しだいで NovelAI へ向かう
        return not dress_up and novelai_aux_text_limited()

    async def _stream_post_turn_events(
        self,
        ctx: TurnContext,
        cost: _TurnCostState,
        outcome: _TransformationOutcome,
    ) -> AsyncGenerator[StreamEvent, None]:
        """履歴保存後の後続処理: タグ → 属性 → パラメータ → 変身回数 → エンディング →
        実績 → 画像・料金・完了イベント。

        主人公が指示の対象でない手番（他の登場人物だけが変わった）は、主人公の
        タグ記録・パラメータ・変身回数・エンディング・実績を動かさない。
        """
        request = ctx.request
        session = ctx.session
        history = outcome.history
        is_reality = request.is_reality
        tags = outcome.tags
        protagonist_targeted = outcome.targets.protagonist

        # 5.1. タグ分類の記録（エンディング判定の集計に使うため主人公が対象の手番だけ）
        if protagonist_targeted:
            await session_store.save_transformation_tag(
                history_id=history.id,
                costume_category=tags.costume_category,
                exposure_level=tags.exposure_level,
                age_impression=tags.age_impression,
            )
            yield StreamEvent(
                type="tags",
                data={
                    "costume_category": tags.costume_category,
                    "exposure_level": tags.exposure_level,
                    "age_impression": tags.age_impression,
                },
            )
        else:
            logger.info(
                "Protagonist not targeted (targets=%s): keep protagonist stats",
                [m.ref for m in outcome.targets.members],
            )

        # 5.1.5 現実改変時: 指示文をセッション属性に自動追加
        if is_reality:
            reality_attr_text = f"{REALITY_ATTRIBUTE_PREFIX}{ctx.original_instruction}"
            existing_attrs = await session_store.get_session_attribute_texts(session.id)
            if reality_attr_text not in existing_attrs:
                new_attr = await session_store.add_session_attribute(
                    session.id, reality_attr_text
                )
                logger.info(f"Auto-added reality attribute: {reality_attr_text}")
                yield StreamEvent(
                    type="reality_attribute_added",
                    data={
                        "attribute_id": new_attr["id"],
                        "attribute_text": reality_attr_text,
                    },
                )

        # 5.2. パラメータ計算と更新（self_mode はスキップ, US5 T026）
        new_stats: SessionStats | None = None
        if not session.self_mode and protagonist_targeted:
            stats = await session_store.get_or_create_session_stats(session.id)
            old_bloom = stats.bloom

            # 現実改変は服装適合で開花を止めない。通常着せ替えのみ discomfort を反映
            gender_discomfort_for_params = True
            if not is_reality and outcome.congruence is not None:
                gender_discomfort_for_params = (
                    outcome.congruence.should_feel_gender_discomfort
                )
            bloom_delta, shame_delta, adaptation_delta = calculate_parameter_change(
                tags,
                stats,
                bloom_calc_method=ctx.bloom_calc_method,
                gender_discomfort=gender_discomfort_for_params,
            )
            if is_reality:
                (
                    bloom_reality_boost,
                    shame_reality_boost,
                    adaptation_reality_boost,
                ) = reality_parameter_boost()
                bloom_delta += bloom_reality_boost
                shame_delta += shame_reality_boost
                adaptation_delta += adaptation_reality_boost
                logger.info(
                    f"Reality alteration boost: bloom+{bloom_reality_boost}, "
                    f"shame+{shame_reality_boost}, adapt+{adaptation_reality_boost}"
                )

            new_stats = apply_parameter_change(
                stats, bloom_delta, shame_delta, adaptation_delta
            )
            critical_event = check_critical_point(
                old_bloom, new_stats.bloom, new_stats.passed_critical_points
            )
            if critical_event:
                new_stats.passed_critical_points.append(critical_event.threshold)
            await session_store.update_session_stats(new_stats)

            # spec 004 (T010): stat 変動ログを (session_id, history_id) 単位で記録。
            # delta は clamp 後の実適用差分 (new_value - prev_value)。0 はヘルパ側でスキップ
            await session_store.record_parameter_change_log(
                session_id=session.id,
                history_id=history.id,
                stat_changes=[
                    (
                        "bloom",
                        new_stats.bloom - stats.bloom,
                        stats.bloom,
                        new_stats.bloom,
                    ),
                    (
                        "shame",
                        new_stats.shame - stats.shame,
                        stats.shame,
                        new_stats.shame,
                    ),
                    (
                        "adaptation",
                        new_stats.adaptation - stats.adaptation,
                        stats.adaptation,
                        new_stats.adaptation,
                    ),
                ],
                reason=request.instruction_type or "dress_up",
            )
            yield StreamEvent(
                type="stats",
                data={
                    "bloom": new_stats.bloom,
                    "shame": new_stats.shame,
                    "adaptation": new_stats.adaptation,
                    "bloom_delta": bloom_delta,
                    "shame_delta": shame_delta,
                    "adaptation_delta": adaptation_delta,
                    "passedCriticalPoints": new_stats.passed_critical_points,
                    "difficulty": new_stats.difficulty,
                    "nsfwMode": new_stats.nsfw_mode,
                    # statsの取得方法によっては欠落する可能性があるため settings から取る
                    "enablePromptPreview": settings.enable_prompt_preview,
                },
            )
            if critical_event:
                speech = get_critical_speech(
                    critical_event.threshold, pronoun=ctx.pronoun
                )
                yield StreamEvent(
                    type="critical",
                    data={
                        "threshold": critical_event.threshold,
                        "name": critical_event.name,
                        "effect_type": critical_event.effect_type,
                        "speech": speech,
                    },
                )

        # 6. 変身回数をインクリメント（主人公が対象の手番だけ）
        transformation_count = session.transformation_count
        if protagonist_targeted:
            transformation_count = await session_store.increment_transformation_count(
                session.id
            )

        # 6.0.5 依頼モード: 満足度が初めて閾値に達した手番で依頼を達成にする。
        # 実績判定(6.2)より前に記録し、同じ手番で「依頼達成」の実績を開放する
        if (
            outcome.session_request is not None
            and outcome.request_evaluation is not None
        ):
            async for event in self._request_evaluation_events(
                session.id,
                history.id,
                outcome.session_request,
                outcome.request_evaluation,
            ):
                yield event

        if not session.self_mode and new_stats is not None:
            # 6.1 エンディング判定 (T048)
            has_session_ending = await session_store.has_achieved_ending_for_session(
                session.id
            )
            if not has_session_ending:
                tag_counts = await session_store.get_session_tag_counts(session.id)
                achieved_ending_ids = await session_store.get_achieved_ending_ids()
                ending_result = judge_ending(
                    new_stats, transformation_count, tag_counts, achieved_ending_ids
                )
                if ending_result.triggered and ending_result.ending:
                    if ending_result.is_new:
                        await session_store.save_achieved_ending(
                            ending_result.ending_id, session.id
                        )
                    yield StreamEvent(
                        type="ending",
                        data={
                            "ending_id": ending_result.ending_id,
                            "title": ending_result.ending.title,
                            "description": ending_result.ending.description,
                            "final_speech": ending_result.ending.final_speech,
                            "summary": ending_result.ending.summary,
                            "badge": ending_result.ending.badge,
                            "is_new": ending_result.is_new,
                        },
                    )

            # 6.1.5 実績分類 - 変身指示を分類して累積カウントを更新（失敗しても続行）。
            # 分類が制限つきで NovelAI の文章 API へ向かう構成では、LLM を呼ばず
            # 規則で分ける(絵のタグづくり・本文と同じ操作の中の 2 回目の生成になるため)
            try:
                if novelai_judge_text_limited():
                    categories = classify_for_achievement_by_rule(
                        ctx.original_instruction, ctx.gender
                    )
                else:
                    classification_result = await classify_for_achievement(
                        query=ctx.instruction, gender=ctx.gender
                    )
                    categories = list(classification_result.categories)
                if is_reality and "REALITY_ALTER" not in categories:
                    categories.append("REALITY_ALTER")
                if categories:
                    update_achievement_counts(categories)
                    logger.info(f"Achievement classification: categories={categories}")
            except Exception as e:
                logger.warning(f"Achievement classification failed: {e}")

            # 6.2 実績判定 (T066)
            for event in self._unlock_achievement_events(
                session.id, transformation_count, new_stats
            ):
                yield event

        # self_mode: self系実績のみ判定
        if session.self_mode:
            try:
                already_unlocked = {
                    ua.achievement_id for ua in get_user_achievements() if ua.unlocked
                }
                self_stats = get_global_stats()
                for achievement in ACHIEVEMENTS.values():
                    if achievement.category != "self":
                        continue
                    if achievement.id in already_unlocked:
                        continue
                    if check_achievement(achievement, self_stats):
                        save_user_achievement(session.id, achievement.id)
                        yield self._achievement_event(achievement)
                        logger.info(
                            f"Self-mode achievement unlocked: {achievement.name}"
                        )
            except Exception as e:
                logger.warning(f"Self-mode achievement check failed: {e}")

        # 7. 現在の画像パスを更新し、画像・料金・完了イベントを送る
        await session_store.update_session(
            session_id=session.id,
            current_image_path=history.image_path,
        )
        yield StreamEvent(
            type="image",
            data={
                "image": base64.b64encode(outcome.image_data).decode("utf-8"),
                "history_id": history.id,
                "seed": outcome.image_seed,
            },
        )
        async for event in self._emit_cost_and_anlas(cost):
            yield event
        yield StreamEvent(
            type="complete",
            data={
                "session_id": session.id,
                "transformation_count": transformation_count,
                "before_desc": outcome.before_desc,
                "after_desc": outcome.after_desc,
                "feeling_text": outcome.full_text,
                "history_id": history.id,
                # 本文を次の操作で書く手番だけ、待っている本文の種類を添える
                **(
                    {"text_pending": outcome.text_pending}
                    if outcome.text_pending
                    else {}
                ),
            },
        )

    @staticmethod
    async def _request_evaluation_events(
        session_id: str,
        history_id: str,
        session_request: dict,
        evaluation: dict,
    ) -> AsyncGenerator[StreamEvent, None]:
        """依頼モード: 満足度が初めて閾値に達した手番で依頼を達成にし、依頼の表示を送る。"""
        newly_fulfilled = session_request.get("status") != "fulfilled" and is_fulfilled(
            evaluation
        )
        if newly_fulfilled:
            await session_store.mark_session_request_fulfilled(session_id, history_id)
        request_view = await session_request_service.get_request_view(session_id)
        if request_view is not None:
            yield StreamEvent(
                type="request_evaluation",
                data={"request": request_view, "newly_fulfilled": newly_fulfilled},
            )

    def _unlock_achievement_events(
        self, session_id: str, transformation_count: int, stats: SessionStats
    ) -> list[StreamEvent]:
        """いまの値で実績を判定し、新しく開放した分のイベントを返す(失敗しても続行)。"""
        events: list[StreamEvent] = []
        try:
            already_unlocked = {
                ua.achievement_id for ua in get_user_achievements() if ua.unlocked
            }
            # 累積統計を今ターンの最新値で上書きして判定する
            achievement_stats = get_global_stats()
            achievement_stats.transform_count = transformation_count
            achievement_stats.bloom = stats.bloom
            achievement_stats.shame = stats.shame
            achievement_stats.adaptation = stats.adaptation
            newly_unlocked = check_achievements(
                session_id, achievement_stats, already_unlocked
            )
            for achievement in newly_unlocked:
                save_user_achievement(session_id, achievement.id)
                events.append(self._achievement_event(achievement))
                logger.info(
                    f"Achievement unlocked: {achievement.name} for session {session_id}"
                )
        except Exception as e:
            logger.warning(f"Achievement check failed: {e}")
        return events

    async def stream_turn_text(
        self, history_id: str
    ) -> AsyncGenerator[StreamEvent, None]:
        """本文を待っている手番の本文を書く(絵を作った操作とは別の操作)。

        1 回目の操作で履歴に残したプロンプトで本文を流し、履歴に書いて待ちを消す。
        依頼モードの手番は、採点と反応を 1 回の生成で作り、依頼の達成もここで決める。
        生成に失敗した・本文が空だったときは履歴を変えず、待ちを残す(押し直せる)。
        """
        cost = _TurnCostState(begin_cost_tracking())
        try:
            history = await session_store.get_history_by_id(history_id)
            if history is None:
                raise GameServiceError("履歴が見つかりません", code="history_not_found")
            pending = history.pending_text
            if pending is None:
                raise GameServiceError(
                    "この手番の本文はもう書かれています", code="text_not_pending"
                )
            session = await session_store.get_session_by_id(history.session_id)
            if session is None:
                raise GameServiceError(
                    "セッションが見つかりません", code="session_not_found"
                )
            language = normalize_language(pending.get("language"))
            novelai_text_model = pending.get("novelai_text_model") or None
            session_request = (
                await session_store.get_session_request(session.id)
                if pending.get("kind") == PENDING_TEXT_REQUEST
                else None
            )

            evaluation: dict | None = None
            if session_request is not None:
                look = pending.get("request") or {}
                reaction = RequestReaction()
                async for (
                    chunk
                ) in session_request_service.stream_reaction_with_evaluation(
                    session_request,
                    reaction,
                    feeling_system=str(pending["system_prompt"]),
                    feeling_user=str(pending.get("user_prompt") or ""),
                    current_look=str(look.get("current_look") or ""),
                    instruction=str(look.get("instruction") or history.instruction),
                    language=language,
                    novelai_model=novelai_text_model,
                    previous_look=look.get("previous_look") or None,
                    look_is_tags=bool(look.get("look_is_tags")),
                    previous_evaluation=await self._previous_scored_evaluation(
                        session.id
                    ),
                ):
                    yield StreamEvent(type="text", data={"chunk": chunk})
                text = reaction.text
                # 採点が読めなかった手番も手数に数えるため、失敗の印に置き換える
                evaluation = reaction.evaluation or dict(REQUEST_EVALUATION_FAILED)
            else:
                chunks: list[str] = []
                async for chunk in llm_service.generate_feeling_stream(
                    system_prompt=str(pending["system_prompt"]),
                    user_prompt=str(pending.get("user_prompt") or ""),
                    novelai_model_override=novelai_text_model,
                    max_tokens=pending.get("max_tokens") or None,
                    usage_callback=record_cost,
                ):
                    chunks.append(chunk)
                    yield StreamEvent(type="text", data={"chunk": chunk})
                text = "".join(chunks)
            if not text.strip():
                raise GameServiceError("本文を受け取れませんでした", code="text_empty")

            await session_store.complete_history_text(
                history_id, feeling_text=text, request_evaluation=evaluation
            )
            if session_request is not None and evaluation is not None:
                async for event in self._request_evaluation_events(
                    session.id, history_id, session_request, evaluation
                ):
                    yield event
                # 依頼の達成で開く実績を、同じ操作の中で開放する
                if not session.self_mode:
                    stats = await session_store.get_or_create_session_stats(session.id)
                    for event in self._unlock_achievement_events(
                        session.id, session.transformation_count, stats
                    ):
                        yield event
            async for event in self._emit_cost_and_anlas(cost):
                yield event
            yield StreamEvent(
                type="complete",
                data={
                    "session_id": session.id,
                    "transformation_count": session.transformation_count,
                    "feeling_text": text,
                    "history_id": history_id,
                },
            )
        except Exception as e:
            logger.exception("Turn text stream error: %s", e)
            yield StreamEvent(
                type="error",
                data={"message": str(e), "code": getattr(e, "code", None)},
            )

    @staticmethod
    def _achievement_event(achievement: Any) -> StreamEvent:
        return StreamEvent(
            type="achievement",
            data={
                "achievement_id": achievement.id,
                "name": achievement.name,
                "description": achievement.description,
                "icon": achievement.icon,
                "category": achievement.category,
            },
        )

    async def _get_or_create_session_for_stream(
        self,
        session_id: str | None,
        character_id: str | None,
        character_image: str | None,
    ) -> tuple[PersistedSession, Character | None, bytes]:
        """ストリーミング用にセッションを取得または作成

        Args:
            session_id: 既存セッションID
            character_id: キャラクターID
            character_image: Base64画像

        Returns:
            (セッション, キャラクター, 現在の画像バイナリ)
        """
        character: Character | None = None
        image_bytes: bytes

        # 継続プレイの場合
        if session_id:
            session = await session_store.get_session_by_id(session_id)
            if session is None:
                raise ValueError("指定されたセッションが存在しません")

            # キャラクター情報を取得
            if session.character_id:
                character = character_manager.get_by_id(session.character_id)

            # 現在の画像を読み込み
            # current_image_path は2種類のパターンがある:
            # 1. キャラクター初期画像: images/characters/... (BASE_DIR からの相対パス)
            # 2. 履歴画像: history_images/... (data/ からの相対パス)
            logger.info(
                f"[DEBUG] Session current_image_path: {session.current_image_path}"
            )
            if session.current_image_path:
                resolved = resolve_stored_image_path(session.current_image_path)
                if resolved:
                    image_bytes = resolved.read_bytes()
                    logger.info(
                        f"[DEBUG] Loaded image from: {resolved} ({len(image_bytes)} bytes)"
                    )
                else:
                    logger.warning(
                        "[DEBUG] Image file not found, falling back to character image!"
                    )
                    if character:
                        image_bytes = character_manager.get_image_bytes(character)
                    else:
                        raise ValueError("セッションの画像が見つかりません")
            else:
                # current_image_pathがない場合
                logger.warning(
                    "[DEBUG] current_image_path is empty, falling back to character image!"
                )
                if character:
                    image_bytes = character_manager.get_image_bytes(character)
                else:
                    raise ValueError("セッションに画像がありません")

            return session, character, image_bytes

        # 新規セッションの場合
        if character_id:
            character = character_manager.get_by_id(character_id)
            if character is None:
                raise ValueError(f"キャラクターが見つかりません: {character_id}")
            try:
                image_bytes = character_manager.get_image_bytes(character)
            except FileNotFoundError as e:
                raise ValueError(str(e)) from e
            # 初期画像のパスを保存
            initial_image_path = character.image_path

        elif character_image:
            try:
                if character_image.startswith("data:"):
                    _, encoded = character_image.split(",", 1)
                else:
                    encoded = character_image
                image_bytes = base64.b64decode(encoded)
            except Exception as e:
                raise ValueError(f"画像のデコードに失敗しました: {e}") from e
            # カスタム画像の場合、パスは後で設定
            initial_image_path = ""
        else:
            # アクティブなセッションを探す
            session = await session_store.get_active_session()
            if session:
                if session.character_id:
                    character = character_manager.get_by_id(session.character_id)
                if session.current_image_path:
                    resolved = resolve_stored_image_path(session.current_image_path)
                    if resolved:
                        return session, character, resolved.read_bytes()
                if character:
                    return (
                        session,
                        character,
                        character_manager.get_image_bytes(character),
                    )
            raise ValueError(
                "character_id, character_image, session_id のいずれかが必要です"
            )

        # セッション作成
        session = await session_store.create_session(
            image_path=initial_image_path,
            character_id=character_id,
        )
        return session, character, image_bytes

    async def improve_quality_with_stream(
        self,
        session_id: str,
    ) -> AsyncGenerator[StreamEvent, None]:
        """画質改善をストリーミングで実行

        劣化した画像を、初期画像+現在の状態説明で再生成することで
        画質をリセットする。

        処理フロー:
        1. 現在の画像の説明を生成
        2. キャラクターの初期画像を取得
        3. 初期画像 + 説明に基づく指示で再生成
        4. 履歴に追加（instruction: "画質改善"）

        Args:
            session_id: セッションID

        Yields:
            StreamEvent: ストリーミングイベント
        """
        tracker = begin_cost_tracking()
        cost_emitted = 0.0
        try:
            # 0. 処理開始を通知
            yield StreamEvent(type="status", data={"message": "画質改善を開始..."})

            # 1. セッション取得
            session = await session_store.get_session_by_id(session_id)
            if session is None:
                raise GameServiceError(f"セッションが見つかりません: {session_id}")

            # 2. 現在の画像を取得
            current_image_bytes: bytes | None = None
            if session.current_image_path:
                resolved = resolve_stored_image_path(session.current_image_path)
                if resolved:
                    current_image_bytes = resolved.read_bytes()

            if current_image_bytes is None:
                raise GameServiceError("現在の画像が見つかりません")

            # 3. キャラクター情報取得
            character: Character | None = None
            if session.character_id:
                character = character_manager.get_by_id(session.character_id)

            # 4. 現在の画像を説明
            yield StreamEvent(type="status", data={"message": "画像を分析中..."})

            current_description, describe_cost = await self._describe_image(
                current_image_bytes
            )
            record_cost(describe_cost)
            logger.info(f"Current description: {current_description[:100]}...")

            # 5. 初期画像を取得
            initial_image_bytes: bytes | None = None
            if character:
                with contextlib.suppress(FileNotFoundError):
                    initial_image_bytes = character_manager.get_image_bytes(character)

            if initial_image_bytes is None:
                raise GameServiceError("初期画像が見つかりません")

            # 6. 画質改善プロンプトを生成（性別維持を明示）
            improve_instruction = (
                f"Recreate this FEMALE character with the exact same outfit, pose, and body type. "
                f"This is a female anime character - DO NOT change the gender. "
                f"Keep the exact same feminine body shape, hairstyle, and face. "
                f"Description of current outfit: {current_description}. "
                f"Make sure colors are vibrant and natural, not brownish or yellowish. "
                f"High quality, detailed anime illustration of a young woman."
            )

            yield StreamEvent(type="status", data={"message": "画質改善中..."})

            # 7. 新しい画像を生成
            # 画像モデルはユーザー設定から解決（この経路のnsfwは従来どおりFalse固定）
            user_settings = await session_store.get_user_settings()
            new_image, image_cost, improve_seed = await self._generate_image(
                initial_image_bytes,
                improve_instruction,
                novelai_image_model_override=resolve_user_image_model(
                    user_settings, False
                ),
            )
            record_cost(image_cost)
            logger.info(f"Quality improvement done: {len(new_image)} bytes")

            # 8. 履歴に追加
            instruction = "🎨 画質改善"
            history = await session_store.add_history(
                session_id=session_id,
                instruction=instruction,
                image_data=new_image,
                feeling_text="(画質改善)",
                before_description="",
                after_description=current_description,
                seed=improve_seed,
            )

            # 9. 現在の画像パスを更新
            await session_store.update_session(
                session_id=session_id,
                current_image_path=history.image_path,
            )

            # 10. 結果を送信
            image_b64 = base64.b64encode(new_image).decode("utf-8")
            yield StreamEvent(
                type="image",
                data={
                    "image": image_b64,
                    "history_id": history.id,
                    "seed": improve_seed,
                },
            )

            # コストイベント
            cost_event, cost_emitted = _pending_cost_event(tracker, cost_emitted)
            if cost_event is not None:
                yield cost_event

            # US5: Anlas balance event (NovelAI only)
            anlas_event = await self._get_anlas_event()
            if anlas_event:
                yield anlas_event

            # 完了イベント
            yield StreamEvent(
                type="complete",
                data={"session_id": session_id, "improved": True},
            )

        except Exception as e:
            logger.exception("Quality improvement error: %s", e)
            yield StreamEvent(type="error", data={"message": str(e)})

    async def generate_standing_portrait(
        self,
        session_id: str,
        nsfw_mode: bool | None = None,
    ) -> tuple[bytes, float | None]:
        """現在の姿を、初期立ち絵と同じ構図の全身立ち絵として再生成する

        履歴には保存せず、生成結果のみを返す（おまけ機能）。

        Args:
            session_id: セッションID

        Returns:
            (生成された画像, API料金USD)

        Raises:
            GameServiceError: セッション・画像が見つからない、または生成に失敗した場合
        """
        session = await session_store.get_session_by_id(session_id)
        if session is None:
            raise GameServiceError(f"セッションが見つかりません: {session_id}")

        current_image_bytes: bytes | None = None
        if session.current_image_path:
            resolved = resolve_stored_image_path(session.current_image_path)
            if resolved:
                current_image_bytes = resolved.read_bytes()

        if current_image_bytes is None:
            raise GameServiceError("現在の画像が見つかりません")

        if nsfw_mode is None:
            stats = await session_store.get_session_stats(session_id)
            effective_nsfw_mode = bool(stats.nsfw_mode) if stats else False
        else:
            effective_nsfw_mode = nsfw_mode

        # 構図の基準となる立ち絵。変身後は女性想定のため常に char2 を参照する
        reference_character = character_manager.get_by_id(
            STANDING_PORTRAIT_REFERENCE_CHARACTER_ID
        )
        if reference_character is None:
            raise GameServiceError("立ち絵の参照キャラクターが見つかりません")
        try:
            reference_image_bytes = character_manager.get_image_bytes(
                reference_character
            )
        except FileNotFoundError as e:
            raise GameServiceError(f"立ち絵の参照画像が見つかりません: {e}") from e

        # NovelAI Opusモードでは Vision LLM が使えないため、
        # 直近履歴に保存された生成プロンプト(after_description)を現在の姿の記述として使う
        tracker = begin_cost_tracking()
        describe_cost: float | None = None
        if image_prompt_chain_enabled():
            latest_history = await session_store.get_latest_history(session_id)
            current_description = (
                latest_history.after_description if latest_history else None
            )
            if not current_description:
                raise GameServiceError(
                    "NovelAIモードでは、変身履歴が1件以上必要です"
                    if settings.is_novelai_opus_mode
                    else "この画像モデルでは、変身履歴が1件以上必要です"
                )
            instruction = f"{current_description}, {STANDING_PORTRAIT_COMPOSITION_TAGS}"
            if settings.is_novelai_opus_mode:
                instruction = enhance_prompt_for_novelai(
                    instruction, nsfw_mode=effective_nsfw_mode
                )
        else:
            current_description, describe_cost = await self._describe_image(
                current_image_bytes, nsfw_mode=effective_nsfw_mode
            )
            record_cost(describe_cost)
            instruction = (
                "Redraw this character as a full body standing reference sheet, "
                "keeping the exact same camera framing, character scale, and centered "
                "composition as the input image. "
                "Replace the appearance and outfit with the following: "
                f"{current_description}. "
                f"Composition tags: {STANDING_PORTRAIT_COMPOSITION_TAGS}. "
                "High quality, detailed anime illustration."
            )

        user_settings = await session_store.get_user_settings()
        new_image, image_cost, _seed = await self._generate_image(
            reference_image_bytes,
            instruction,
            nsfw_mode=effective_nsfw_mode,
            negative_prompt=STANDING_PORTRAIT_NEGATIVE_PROMPT,
            novelai_image_model_override=resolve_user_image_model(
                user_settings, effective_nsfw_mode
            ),
        )
        record_cost(image_cost)

        return new_image, tracker.total_usd or None

    async def preview_prompts(
        self,
        session_id: str | None,
        instruction: str,
        transformation_type: str = "costume",
        instruction_type: str | None = None,
        respect_clothing_layers: bool = False,
        use_history_lookback: bool | None = None,
    ) -> dict:
        """プロンプトのプレビューを生成する

        instruction_type が "action" の場合はアクション専用プロンプトを構築する。
        それ以外は衣装変更/現実改変のプロンプトを構築する。
        """

        current_description = ""
        nsfw_mode = False
        bloom = 0
        transformation_count = 0
        gender = "man"
        pronoun = "僕"
        personality = ""
        description = ""
        session = None
        recent_actions: list[tuple[str, str]] = []
        previous_situation_summary: str | None = None
        reality_alter_texts: list[str] = []
        effective_novelai_text_model: str | None = None
        history_context = ""
        history_lookback_enabled = resolve_history_lookback_enabled(
            use_history_lookback,
            instruction_type=instruction_type,
            transformation_type=transformation_type,
        )
        user_settings = await session_store.get_user_settings()
        history_lookback_count = clamp_history_lookback_count(
            user_settings.get("history_lookback_count")
        )

        if session_id:
            try:
                # セッションと統計情報を個別に取得
                session = await session_store.get_session_by_id(session_id)
                if session:
                    stats = await session_store.get_or_create_session_stats(session_id)

                    nsfw_mode = user_settings.get("nsfw_mode", False)
                    effective_novelai_text_model = user_settings.get(
                        "novelai_text_model"
                    )
                    bloom = stats.bloom
                    transformation_count = session.transformation_count

                    # 履歴から最新の画像説明を取得
                    history_items = await session_store.get_history(session_id)
                    if history_items:
                        current_description = history_items[-1].after_description

                    # セッション属性を取得（プロンプトに反映）
                    attributes = await session_store.get_session_attribute_texts(
                        session_id
                    )
                    # 現実改変属性を抽出（周辺プロンプトプレビュー用）
                    reality_alter_texts = [
                        a for a in (attributes or []) if a.startswith("[現実改変]")
                    ]
                    instruction += self._build_attribute_context(attributes)

                    # self_mode の場合、プロフィールから性別・一人称を取得
                    if session.self_mode:
                        self_profile = await session_store.get_self_profile()
                        if self_profile:
                            gender = self_profile.get("gender", gender)
                            pronoun = self_profile.get("pronoun", pronoun)
                            personality = self_profile.get("personality", "")

                    if history_lookback_enabled:
                        try:
                            recent_history = (
                                await session_store.get_recent_instructions(
                                    session_id,
                                    limit=history_lookback_count,
                                    exclude_placeholders=True,
                                )
                            )
                            if instruction_type == "action":
                                recent_actions = recent_history
                            else:
                                history_context = build_history_context(recent_history)
                        except Exception:
                            pass

                    # action プレビュー用: 前回サマリー（実送信と同じ関数）
                    if instruction_type == "action":
                        last_hist = await session_store.get_latest_history(session_id)
                        previous_situation_summary = (
                            await self._summarize_previous_situation(
                                last_hist, effective_novelai_text_model
                            )
                        )

            except Exception as e:
                logger.warning(f"Preview prompts session fetch error: {e}")

        # -- action モードのプレビュー --
        if instruction_type == "action":
            act_system, act_user = build_action_prompt(
                instruction=instruction,
                current_description=current_description or "不明",
                pronoun=pronoun,
                bloom=bloom,
                nsfw_mode=nsfw_mode,
                personality=personality,
                description=description,
                recent_actions=recent_actions or None,
                transformation_count=transformation_count,
                gender=gender,
                previous_situation_summary=previous_situation_summary,
                lookback_count=history_lookback_count,
            )
            act_system += await self._get_memory_priority_suffix()

            act_system = append_clothing_layer_feeling_rule(
                act_system, respect_clothing_layers
            )
            # 画像プロンプト（NovelAI Opus / その他で分岐）
            image_edit_prompt = ""
            novelai_tag_prompt: str | None = None
            if image_prompt_chain_enabled():
                action_tag_system = get_action_novelai_prompt_generation_system(
                    nsfw_mode=nsfw_mode,
                    language=settings.language
                    if hasattr(settings, "language")
                    else "ja",
                )
                action_tag_system = append_clothing_layer_image_rule(
                    action_tag_system, respect_clothing_layers
                )
                novelai_tag_prompt = action_tag_system
                image_edit_prompt = "(NovelAI Opus: タグはLLMが動的生成)"
            else:
                action_edit_system = get_action_image_edit_system_prompt(
                    image_provider=resolve_image_provider(),
                    nsfw_mode=nsfw_mode,
                )
                action_edit_system += await self._get_memory_priority_suffix()
                action_edit_system = append_clothing_layer_image_rule(
                    action_edit_system, respect_clothing_layers
                )
                image_edit_prompt = action_edit_system

            # 周辺画像プロンプトプレビュー（現実改変属性含む）
            has_reality_attrs = len(reality_alter_texts) > 0
            from .action_prompts import (
                build_surroundings_image_user_prompt,
                get_surroundings_image_prompt_system,
            )

            surroundings_system = get_surroundings_image_prompt_system(
                nsfw_mode=nsfw_mode,
                include_people=True,
                is_reality_change=has_reality_attrs,
                reality_alter_descriptions=reality_alter_texts
                if has_reality_attrs
                else None,
            )
            surroundings_user = build_surroundings_image_user_prompt(
                instruction=instruction,
                before_description=current_description or "不明",
                after_description="(アクション後の状態)",
                include_people=True,
                is_reality_change=has_reality_attrs,
                reality_alter_descriptions=reality_alter_texts
                if has_reality_attrs
                else None,
            )

            return {
                "image_edit_prompt": image_edit_prompt,
                "feeling_system_prompt": act_system,
                "feeling_user_prompt": act_user,
                "instruction_type": "action",
                "novelai_tag_prompt": novelai_tag_prompt,
                "surroundings_system_prompt": surroundings_system,
                "surroundings_user_prompt": surroundings_user,
            }

        # -- 衣装変更 / 現実改変のプレビュー --
        image_edit_prompt = ""
        if transformation_type == "reality":
            image_edit_prompt, _ = await self._generate_reality_edit_prompt(
                instruction=instruction,
                current_description=current_description,
                nsfw_mode=nsfw_mode,
                image_provider=resolve_image_provider(),
                novelai_model_override=effective_novelai_text_model,
                respect_clothing_layers=respect_clothing_layers,
                history_context=history_context,
            )
        else:
            image_edit_prompt, _ = await self._generate_image_edit_prompt(
                instruction=instruction,
                current_description=current_description,
                nsfw_mode=nsfw_mode,
                novelai_model_override=effective_novelai_text_model,
                respect_clothing_layers=respect_clothing_layers,
                history_context=history_context,
            )

        from .prompts import build_feeling_prompt, get_psychological_stage

        stage = get_psychological_stage(bloom, nsfw_mode)
        system_prompt = stage["system_prompt"]

        system_prompt = append_clothing_layer_feeling_rule(
            system_prompt, respect_clothing_layers
        )
        user_prompt = build_feeling_prompt(
            before_desc=current_description or "着せ替え前の状態",
            after_desc=f"{instruction}に変身した姿",
            instruction=instruction,
            pronoun=pronoun,
        )
        user_prompt += history_context

        return {
            "image_edit_prompt": image_edit_prompt,
            "feeling_system_prompt": system_prompt,
            "feeling_user_prompt": user_prompt,
            "instruction_type": instruction_type or transformation_type,
            "novelai_tag_prompt": None,
        }

    def _build_attribute_context(self, attributes: list[str] | None) -> str:
        """属性リストをプロンプト用コンテキスト文字列に整形する。

        "[現実改変]" プレフィックス属性は場面全体に適用される世界設定として、
        それ以外はキャラクター固有の属性として、それぞれ別見出しで整形する。
        """
        if not attributes:
            return ""
        reality_attrs = [a for a in attributes if a.startswith("[現実改変]")]
        normal_attrs = [a for a in attributes if not a.startswith("[現実改変]")]
        parts: list[str] = []
        if normal_attrs:
            parts.append(
                "【対象キャラクターの属性】\n"
                + "\n".join(f"- {attr}" for attr in normal_attrs)
            )
        if reality_attrs:
            parts.append(
                "【現実改変ルール（場面全体に適用 ― 全キャラクターに影響）】\n"
                + "\n".join(f"- {attr}" for attr in reality_attrs)
                + "\n（このルールは主人公だけでなく場面内の全員に適用してください）"
            )
        if not parts:
            return ""
        return "\n\n" + "\n\n".join(parts)


# グローバルサービスインスタンス
game_service = GameService()


async def _ensure_protagonist_after_turn(
    *,
    session_id: str,
    after_description: str | None,
    character: Any | None,
    self_profile: dict | None,
    custom_metadata: dict | None,
    log_label: str,
) -> None:
    """Create the protagonist session_character if missing and sync its name (FR-010).

    The look drawn this turn is kept in the history row (``character_states``),
    so the character rows (the user's settings) are never rewritten here.
    Failures are logged and never raised to the caller.
    """
    try:
        name, tags = _resolve_protagonist_image_identity(
            last_after_description=after_description,
            character=character,
            self_profile=self_profile,
            custom_metadata=custom_metadata,
        )
        if not (name and tags):
            return
        async with async_session_factory() as db:
            await upsert_protagonist_session_character(
                db, session_id, name=name, appearance_tags=tags
            )
            await db.commit()
    except Exception as exc:  # noqa: BLE001 - best-effort panel sync
        logger.warning(
            "[FR-010 %s] protagonist ensure failed: %s: %s",
            log_label,
            type(exc).__name__,
            exc,
        )
