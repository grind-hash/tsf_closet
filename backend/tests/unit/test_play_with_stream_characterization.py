"""play_with_stream の特性テスト（分解前後で SSE の並びと保存内容が変わらないことを固定する）。

LLM / 画像生成 / DB はすべて偽物に差し替え、指示タイプごとに
- 送出される StreamEvent の type の並び
- complete イベントの内容
- add_history / update_session / 属性・パラメータの保存内容
を検証する。数値の乱数は最小値に固定する。
"""

from __future__ import annotations

import copy
import json
import zlib
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from gateway.models import SessionStats
from gateway.services import aux_text_routing, nanogpt_config
from gateway.services import game_service as gs_module
from gateway.services import llm_service as llm_module
from gateway.services import novelai_generation_guard as novelai_guard
from gateway.services.achievements import AchievementStats
from gateway.services.game_service import GameService
from gateway.services.llm_service import LLMServiceError, LLMTextFilteredError
from gateway.settings.config import settings

SESSION_ID = "session-char"


class FakeSessionStore:
    """play_with_stream が触る session_store のメソッドだけを持つ記録付きの偽物。"""

    def __init__(
        self,
        *,
        user_settings: dict[str, Any] | None = None,
        self_profile: dict[str, Any] | None = None,
        latest_history: Any | None = None,
        attributes: list[str] | None = None,
        transformation_count: int = 2,
        session_request: dict[str, Any] | None = None,
        protagonist_profile: dict[str, Any] | None = None,
        request_evaluations: list[dict[str, Any]] | None = None,
    ) -> None:
        self.user_settings = user_settings or {
            "nsfw_mode": False,
            "difficulty": "normal",
            "language": "ja",
            "novelai_text_model": None,
            "bloom_calc_method": "legacy",
        }
        self.self_profile = self_profile
        self.latest_history = latest_history
        self.attributes = list(attributes or [])
        self.stats = SessionStats.create_with_difficulty(SESSION_ID, "normal", False)
        self.transformation_count = transformation_count
        self.session_request = session_request
        self.protagonist_profile = protagonist_profile
        self.request_evaluations = list(request_evaluations or [])
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def _record(self, name: str, **kwargs: Any) -> None:
        self.calls.append((name, kwargs))

    def calls_of(self, name: str) -> list[dict[str, Any]]:
        return [kwargs for called, kwargs in self.calls if called == name]

    async def get_user_settings(self):
        return dict(self.user_settings)

    async def get_self_profile(self):
        return self.self_profile

    async def select_history_as_base(self, history_id):
        return None

    async def get_latest_history(self, session_id):
        return self.latest_history

    async def get_session_attribute_texts(self, session_id):
        return list(self.attributes)

    async def get_or_create_session_stats(self, session_id):
        return copy.deepcopy(self.stats)

    async def get_recent_instructions(self, session_id, limit=20, **_kwargs):
        return []

    async def get_session_timeline(self, session_id, limit=30):
        return []

    async def get_history(self, session_id):
        return []

    async def add_history(self, **kwargs):
        self._record("add_history", **kwargs)
        return SimpleNamespace(
            id="hist-1", image_path="history_images/hist-1.png", **kwargs
        )

    async def update_session(self, **kwargs):
        self._record("update_session", **kwargs)

    async def save_transformation_tag(self, **kwargs):
        self._record("save_transformation_tag", **kwargs)

    async def add_session_attribute(self, session_id, text):
        self._record("add_session_attribute", session_id=session_id, text=text)
        self.attributes.append(text)
        return {"id": "attr-1", "attribute_text": text}

    async def update_session_stats(self, stats):
        self._record("update_session_stats", stats=stats)
        self.stats = stats

    async def record_parameter_change_log(self, **kwargs):
        self._record("record_parameter_change_log", **kwargs)

    async def increment_transformation_count(self, session_id):
        self.transformation_count += 1
        self._record("increment_transformation_count", session_id=session_id)
        return self.transformation_count

    async def has_achieved_ending_for_session(self, session_id):
        return False

    async def get_session_tag_counts(self, session_id):
        return {}

    async def get_achieved_ending_ids(self):
        return []

    async def save_achieved_ending(self, ending_id, session_id):
        self._record("save_achieved_ending", ending_id=ending_id, session_id=session_id)

    async def update_history_surroundings(self, **kwargs):
        self._record("update_history_surroundings", **kwargs)

    async def get_session_request(self, session_id):
        return copy.deepcopy(self.session_request)

    async def get_protagonist_profile(self, session_id):
        return copy.deepcopy(self.protagonist_profile)

    async def get_request_evaluations(self, session_id):
        return copy.deepcopy(self.request_evaluations)

    async def mark_session_request_fulfilled(self, session_id, history_id):
        self._record(
            "mark_session_request_fulfilled",
            session_id=session_id,
            history_id=history_id,
        )


class Harness:
    def __init__(self, service: GameService, store: FakeSessionStore) -> None:
        self.service = service
        self.store = store
        self.image_calls: list[dict[str, Any]] = []
        self.text_calls: list[dict[str, Any]] = []
        self.feeling_calls: list[dict[str, Any]] = []


def _character() -> SimpleNamespace:
    return SimpleNamespace(
        id="char1",
        pronoun="僕",
        gender="man",
        personality="穏やか",
        description="黒髪の青年",
        base_tags="1boy, black hair",
    )


def _session(*, self_mode: bool = False, count: int = 2) -> SimpleNamespace:
    return SimpleNamespace(
        id=SESSION_ID, self_mode=self_mode, transformation_count=count
    )


def _build(
    monkeypatch: pytest.MonkeyPatch,
    *,
    provider: str = "selfhost",
    store: FakeSessionStore | None = None,
    session: SimpleNamespace | None = None,
    character: SimpleNamespace | None = None,
    feeling_chunks: list[str] | tuple[str, ...] = ("心境", "テキスト"),
    feeling_error: Exception | None = None,
    image_result: tuple[bytes, float | None, int | None] = (b"after-image", 0.5, 4242),
    image_error: Exception | None = None,
    novelai_prompt_json: dict[str, Any] | None = None,
    real_llm: bool = False,
    providers: dict[str, str] | None = None,
) -> Harness:
    """手番の実行に要る依存を偽物に差し替える。

    real_llm なら文章生成(本文・補助・タグづくり)は差し替えず、プロバイダーの設定も
    呼び出し側のフィクスチャ(novelai_only など)か providers のまま使う。NovelAI への
    送信の回数を novelai_text_attempts で数えるテスト用。
    """
    service = GameService()
    store = store or FakeSessionStore()
    harness = Harness(service, store)
    session = session or _session()
    character = character if character is not None else _character()

    if not real_llm:
        monkeypatch.setattr(settings, "image_provider", provider)
        monkeypatch.setattr(settings, "image_description_provider", provider)
        monkeypatch.setattr(settings, "feeling_provider", provider)
    for key, value in (providers or {}).items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(settings, "enable_prompt_preview", False)
    if provider == "novelai" and not real_llm:
        # このファイルは、絵と本文を 1 回の操作で作る流れを固定する。NovelAI では
        # 補助の生成を別のプロバイダーへ移した構成がそれに当たる(NovelAI だけの構成の
        # 流れは test_play_turn_single_call.py で確かめる)
        monkeypatch.setattr(settings, "openrouter_api_key", "sk-test")
        monkeypatch.setattr(aux_text_routing, "_aux_text_provider", "openrouter")
    monkeypatch.setattr(gs_module, "session_store", store)
    monkeypatch.setattr(gs_module.random, "randint", lambda low, high: low)

    # 実績まわりは DB を触るので差し替える
    monkeypatch.setattr(
        gs_module,
        "classify_for_achievement",
        AsyncMock(return_value=SimpleNamespace(categories=["CROSS_DRESS"])),
    )
    monkeypatch.setattr(gs_module, "update_achievement_counts", lambda cats: None)
    monkeypatch.setattr(gs_module, "get_user_achievements", lambda: [])
    monkeypatch.setattr(gs_module, "get_global_stats", lambda: AchievementStats())
    monkeypatch.setattr(gs_module, "check_achievements", lambda *a, **k: [])
    monkeypatch.setattr(gs_module, "check_achievement", lambda *a, **k: False)
    monkeypatch.setattr(gs_module, "save_user_achievement", lambda *a, **k: None)

    monkeypatch.setattr(
        service,
        "_get_or_create_session_for_stream",
        AsyncMock(return_value=(session, character, b"before-image")),
    )
    monkeypatch.setattr(service, "_load_custom_session_metadata", lambda _id: {})
    monkeypatch.setattr(service, "_get_anlas_event", AsyncMock(return_value=None))
    monkeypatch.setattr(
        service, "_get_memory_priority_suffix", AsyncMock(return_value="")
    )

    async def fake_generate_image(*args: Any, **kwargs: Any):
        harness.image_calls.append({"args": args, **kwargs})
        if image_error is not None:
            raise image_error
        return image_result

    monkeypatch.setattr(service, "_generate_image", fake_generate_image)

    async def fake_feeling_stream(**kwargs: Any):
        harness.feeling_calls.append(kwargs)
        if feeling_error is not None:
            raise feeling_error
        for chunk in feeling_chunks:
            yield chunk

    async def fake_generate_text(**kwargs: Any):
        harness.text_calls.append(kwargs)
        return SimpleNamespace(content="generated text", cost_usd=0.01, provider="stub")

    async def fake_describe_image(**kwargs: Any):
        return SimpleNamespace(
            content="described image", cost_usd=0.03, provider="stub"
        )

    async def fake_edit_prompt(**kwargs: Any):
        harness.text_calls.append({"edit": kwargs})
        return SimpleNamespace(content="edit prompt", cost_usd=0.02, provider="stub")

    async def fake_novelai_prompt(**kwargs: Any):
        harness.text_calls.append({"novelai": kwargs})
        return json.dumps(
            novelai_prompt_json
            or {"character": "1boy, red dress", "scene": "scene tags"}
        )

    llm = gs_module.llm_service
    # 画像の説明と編集指示は NovelAI の文章 API を使わない経路なので、常に差し替える
    monkeypatch.setattr(llm, "describe_image", fake_describe_image)
    monkeypatch.setattr(llm, "generate_image_edit_prompt", fake_edit_prompt)
    if not real_llm:
        monkeypatch.setattr(llm, "generate_feeling_stream", fake_feeling_stream)
        monkeypatch.setattr(llm, "generate_text", fake_generate_text)
        monkeypatch.setattr(llm, "generate_novelai_image_prompt", fake_novelai_prompt)
    return harness


async def _run(harness: Harness, **overrides: Any) -> list[Any]:
    params: dict[str, Any] = {
        "session_id": SESSION_ID,
        "character_id": "char1",
        "character_image": None,
        "instruction": "赤いドレスに着替える",
    }
    params.update(overrides)
    return [event async for event in harness.service.play_with_stream(**params)]


def _types(events: list[Any]) -> list[str]:
    return [event.type for event in events]


def _one(events: list[Any], event_type: str) -> Any:
    matches = [event for event in events if event.type == event_type]
    assert len(matches) == 1, f"expected one {event_type}, got {len(matches)}"
    return matches[0]


# ---------------------------------------------------------------------------
# dress_up（既定）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dress_up_event_sequence_and_persistence(monkeypatch) -> None:
    harness = _build(monkeypatch)
    events = await _run(harness)

    assert _types(events) == [
        "text",
        "text",
        "tags",
        "stats",
        "image",
        "cost",
        "complete",
    ]
    complete = _one(events, "complete").data
    assert complete == {
        "session_id": SESSION_ID,
        "transformation_count": 3,
        "before_desc": "described image",
        "after_desc": "赤いドレスに着替えるに変身した姿",
        "feeling_text": "心境テキスト",
        "history_id": "hist-1",
    }
    assert _one(events, "image").data == {
        "image": "YWZ0ZXItaW1hZ2U=",
        "history_id": "hist-1",
        "seed": 4242,
    }
    # describe 0.03 + edit prompt 0.02 + image 0.5
    assert _one(events, "cost").data["cost_usd"] == pytest.approx(0.55)
    stats = _one(events, "stats").data
    assert set(stats) == {
        "bloom",
        "shame",
        "adaptation",
        "bloom_delta",
        "shame_delta",
        "adaptation_delta",
        "passedCriticalPoints",
        "difficulty",
        "nsfwMode",
        "enablePromptPreview",
    }
    assert stats["difficulty"] == "normal"

    [history] = harness.store.calls_of("add_history")
    assert history["instruction"] == "赤いドレスに着替える"
    assert history["instruction_type"] == "dress_up"
    assert history["feeling_text"] == "心境テキスト"
    assert history["before_description"] == "described image"
    assert history["after_description"] == "赤いドレスに着替えるに変身した姿"
    assert history["image_data"] == b"after-image"
    assert history["seed"] == 4242
    assert harness.store.calls_of("update_session") == [
        {"session_id": SESSION_ID, "current_image_path": "history_images/hist-1.png"}
    ]
    assert (
        harness.store.calls_of("save_transformation_tag")[0]["history_id"] == "hist-1"
    )
    assert harness.store.calls_of("increment_transformation_count") == [
        {"session_id": SESSION_ID}
    ]
    log = harness.store.calls_of("record_parameter_change_log")[0]
    assert log["reason"] == "dress_up"
    assert [name for name, *_ in log["stat_changes"]] == [
        "bloom",
        "shame",
        "adaptation",
    ]
    # 画像は前画像を元に、編集プロンプトで 1 回だけ生成する
    assert len(harness.image_calls) == 1
    assert harness.image_calls[0]["args"][0] == b"before-image"
    assert harness.image_calls[0]["args"][1] == "edit prompt"
    assert harness.image_calls[0]["nsfw_mode"] is False
    # 心境ストリームは 1 回、feeling プロンプトに現在の説明が入る
    assert len(harness.feeling_calls) == 1
    assert "described image" in harness.feeling_calls[0]["user_prompt"]


@pytest.mark.asyncio
async def test_dress_up_congruence_reads_the_latest_history(monkeypatch) -> None:
    """性別適合の判定には、直近の指示を古い順で渡す(セッションの最初の 12 件ではない)。"""
    store = FakeSessionStore()
    recent = [("dress_up", f"指示{i}") for i in range(30)]
    lookups: list[dict[str, Any]] = []

    async def get_recent_instructions(session_id, limit=20, **kwargs):
        lookups.append({"limit": limit, **kwargs})
        return recent[-limit:]

    store.get_recent_instructions = get_recent_instructions
    harness = _build(monkeypatch, store=store)
    captured: list[Any] = []

    async def capture_congruence(ctx, **kwargs):
        captured.append(kwargs["timeline"])
        return None

    harness.service._evaluate_turn_congruence = capture_congruence
    await _run(harness)

    assert captured == [recent]
    assert {"limit": 30, "exclude_placeholders": True} in lookups


@pytest.mark.asyncio
async def test_dress_up_feeling_error_yields_fallback_text(monkeypatch) -> None:
    harness = _build(monkeypatch, feeling_error=LLMServiceError("down"))
    events = await _run(harness)

    assert _types(events) == ["text", "tags", "stats", "image", "cost", "complete"]
    assert _one(events, "text").data == {"chunk": "(心境生成に失敗しました)"}
    assert _one(events, "complete").data["feeling_text"] == "(心境生成に失敗しました)"


@pytest.mark.asyncio
async def test_dress_up_image_error_emits_error_after_text(monkeypatch) -> None:
    harness = _build(monkeypatch, image_error=RuntimeError("gpu on fire"))
    events = await _run(harness)

    assert _types(events) == ["text", "text", "error"]
    assert "画像生成エラー: gpu on fire" in _one(events, "error").data["message"]
    assert harness.store.calls_of("add_history") == []
    assert harness.store.calls_of("update_session") == []


@pytest.mark.asyncio
async def test_dress_up_prompt_override_replaces_prompt_outside_novelai(
    monkeypatch,
) -> None:
    harness = _build(monkeypatch)
    await _run(harness, prompt_override="  custom prompt  ")

    assert harness.image_calls[0]["args"][1] == "custom prompt"


# ---------------------------------------------------------------------------
# reality
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_reality_adds_attribute_and_boosts_parameters(monkeypatch) -> None:
    harness = _build(monkeypatch)
    events = await _run(
        harness,
        instruction="世界の常識が変わる",
        transformation_type="reality",
        instruction_type="reality_alter",
    )

    assert _types(events) == [
        "text",
        "text",
        "tags",
        "reality_attribute_added",
        "stats",
        "image",
        "cost",
        "complete",
    ]
    assert _one(events, "reality_attribute_added").data == {
        "attribute_id": "attr-1",
        "attribute_text": "[現実改変] 世界の常識が変わる",
    }
    assert harness.store.calls_of("add_session_attribute") == [
        {"session_id": SESSION_ID, "text": "[現実改変] 世界の常識が変わる"}
    ]
    complete = _one(events, "complete").data
    assert (
        complete["after_desc"] == "「世界の常識が変わる」という現実改変により変化した姿"
    )
    [history] = harness.store.calls_of("add_history")
    assert history["instruction_type"] == "reality_alter"
    assert harness.store.calls_of("record_parameter_change_log")[0]["reason"] == (
        "reality_alter"
    )
    # 現実改変は generate_text で編集プロンプトを作る（describe 0.03 + text 0.01 + image 0.5）
    assert _one(events, "cost").data["cost_usd"] == pytest.approx(0.54)
    assert harness.image_calls[0]["args"][1] == "generated text"


@pytest.mark.asyncio
async def test_reality_does_not_duplicate_existing_attribute(monkeypatch) -> None:
    store = FakeSessionStore(attributes=["[現実改変] 世界の常識が変わる"])
    harness = _build(monkeypatch, store=store)
    events = await _run(
        harness, instruction="世界の常識が変わる", transformation_type="reality"
    )

    assert "reality_attribute_added" not in _types(events)
    assert store.calls_of("add_session_attribute") == []


# ---------------------------------------------------------------------------
# self_mode
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_self_mode_skips_parameters_and_uses_profile(monkeypatch) -> None:
    store = FakeSessionStore(
        self_profile={"gender": "woman", "pronoun": "私", "personality": "強気"}
    )
    harness = _build(monkeypatch, store=store, session=_session(self_mode=True))
    events = await _run(harness)

    assert _types(events) == ["text", "text", "tags", "image", "cost", "complete"]
    assert store.calls_of("update_session_stats") == []
    assert store.calls_of("record_parameter_change_log") == []
    assert store.calls_of("increment_transformation_count") == [
        {"session_id": SESSION_ID}
    ]
    assert _one(events, "complete").data["transformation_count"] == 3
    # プロフィールの一人称・性別で心境を生成する
    assert "私" in harness.feeling_calls[0]["user_prompt"] or "強気" in (
        harness.feeling_calls[0]["system_prompt"]
        + harness.feeling_calls[0]["user_prompt"]
    )


# ---------------------------------------------------------------------------
# NovelAI Opus（character/scene の分離）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_novelai_opus_dress_up_splits_characters_and_skips_vision(
    monkeypatch,
) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="1boy, previous prompt",
            feeling_text="前回",
            instruction="前回の指示",
        )
    )
    harness = _build(monkeypatch, provider="novelai", store=store)
    events = await _run(harness)

    assert _types(events) == [
        "text",
        "text",
        "tags",
        "stats",
        "image",
        "cost",
        "complete",
    ]
    call = harness.image_calls[0]
    # scene は品質タグ付きで、characters は JSON から分離される
    assert call["args"][1] == "scene tags, very aesthetic, best quality"
    assert call["characters"] == [
        {"prompt": "1boy, red dress", "position": (0.5, 0.5), "stage_index": 0}
    ]
    assert call["novelai_image_model_override"] == "nai-diffusion-4-5-curated"
    complete = _one(events, "complete").data
    assert complete["before_desc"] == "1boy, previous prompt"
    assert complete["after_desc"] == "1boy, red dress"
    # Vision LLM は呼ばない（describe 0.03 は含まれない）。画像 0.5 のみ
    assert _one(events, "cost").data["cost_usd"] == pytest.approx(0.5)
    novelai_call = next(c["novelai"] for c in harness.text_calls if "novelai" in c)
    assert novelai_call["previous_prompt"] == "1boy, previous prompt"


@pytest.mark.asyncio
async def test_novelai_opus_dress_up_falls_back_to_flat_prompt(monkeypatch) -> None:
    harness = _build(monkeypatch, provider="novelai")

    async def broken_prompt(**kwargs: Any):
        return "not json at all"

    monkeypatch.setattr(
        gs_module.llm_service, "generate_novelai_image_prompt", broken_prompt
    )
    events = await _run(harness)

    call = harness.image_calls[0]
    assert call["args"][1] == "not json at all, very aesthetic, best quality"
    assert call["characters"] is None
    assert _one(events, "complete").data["after_desc"] == (
        "not json at all, very aesthetic, best quality"
    )


# ---------------------------------------------------------------------------
# NanoGPT（描き変えのできない画像モデルはプロンプトを引き継ぎ、いまの絵を読ませる）
# ---------------------------------------------------------------------------


def _nanogpt_store() -> FakeSessionStore:
    return FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="1boy, previous prompt",
            feeling_text="前回",
            instruction="前回の指示",
        )
    )


@pytest.mark.asyncio
async def test_nanogpt_chain_dress_up_reads_the_image_and_keeps_one_seed(
    monkeypatch,
) -> None:
    harness = _build(
        monkeypatch,
        provider="nanogpt",
        store=_nanogpt_store(),
        image_result=(b"after-image", None, None),
    )
    events = await _run(harness)

    # 絵も本文も 1 回の操作で作る(NovelAI の 1 操作 1 生成の分割は掛からない)
    assert _types(events) == ["text", "text", "tags", "stats", "image", "complete"]
    call = harness.image_calls[0]
    # NovelAI の品質タグは足さない。人物のタグは分けたまま画像サービスへ渡す
    assert call["args"][1] == "scene tags"
    assert call["characters"] == [
        {"prompt": "1boy, red dress", "position": (0.5, 0.5), "stage_index": 0}
    ]
    assert call["seed"] == zlib.crc32(SESSION_ID.encode())
    complete = _one(events, "complete").data
    assert complete["before_desc"] == "1boy, previous prompt"
    assert complete["after_desc"] == "1boy, red dress"
    prompt_call = next(c["novelai"] for c in harness.text_calls if "novelai" in c)
    assert prompt_call["previous_prompt"] == "1boy, previous prompt"
    assert prompt_call["image_bytes"] == b"before-image"
    # 絵の説明と編集の指示文は作らない
    assert not any("edit" in c for c in harness.text_calls)


@pytest.mark.asyncio
async def test_nanogpt_chain_keeps_a_seed_the_user_chose(monkeypatch) -> None:
    harness = _build(monkeypatch, provider="nanogpt", store=_nanogpt_store())
    await _run(harness, seed=77)

    assert harness.image_calls[0]["seed"] == 77


@pytest.mark.asyncio
async def test_nanogpt_chain_action_reads_the_image(monkeypatch) -> None:
    harness = _build(
        monkeypatch,
        provider="nanogpt",
        store=_nanogpt_store(),
        image_result=(b"after-image", None, None),
    )
    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _one(events, "image").data["history_id"] == "hist-1"
    prompt_call = next(c["novelai"] for c in harness.text_calls if "novelai" in c)
    assert prompt_call["image_bytes"] == b"before-image"
    assert _one(events, "complete").data["after_desc"] == "1boy, red dress"


@pytest.mark.asyncio
async def test_nanogpt_chain_merges_a_prompt_override(monkeypatch) -> None:
    harness = _build(monkeypatch, provider="nanogpt", store=_nanogpt_store())
    await _run(harness, prompt_override="red ribbon")

    prompt = harness.image_calls[0]["args"][1]
    assert "scene tags" in prompt
    assert "red ribbon" in prompt


@pytest.mark.asyncio
async def test_nanogpt_edit_model_describes_the_image_and_edits_it(
    monkeypatch,
) -> None:
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")
    harness = _build(
        monkeypatch,
        provider="nanogpt",
        store=_nanogpt_store(),
        image_result=(b"after-image", None, None),
    )
    events = await _run(harness)

    call = harness.image_calls[0]
    assert call["args"][0] == b"before-image"
    assert call["args"][1] == "edit prompt"
    assert call["characters"] is None
    # 描き変えは seed を固定しない
    assert call["seed"] is None
    assert _one(events, "complete").data["before_desc"] == "described image"
    assert not any("novelai" in c for c in harness.text_calls)


# ---------------------------------------------------------------------------
# action
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_action_streams_text_and_scene_image(monkeypatch) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look",
            feeling_text="前回のモノローグ",
            instruction="前回の行動",
        )
    )
    harness = _build(monkeypatch, store=store)
    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _types(events) == ["text", "text", "image", "cost", "complete"]
    complete = _one(events, "complete").data
    assert complete == {
        "session_id": SESSION_ID,
        "transformation_count": 2,
        "before_desc": "current look",
        "after_desc": "generated text",
        "feeling_text": "心境テキスト",
        "history_id": "hist-1",
    }
    [history] = harness.store.calls_of("add_history")
    assert history["instruction_type"] == "action"
    assert history["image_data"] == b"after-image"
    assert history["after_description"] == "generated text"
    # 行動は変身回数もパラメータも動かさない
    assert store.calls_of("increment_transformation_count") == []
    assert store.calls_of("update_session_stats") == []
    # 状況サマリー(0.01) + 編集プロンプト(0.01) + 画像(0.5)。describe は cost に入らない
    assert _one(events, "cost").data["cost_usd"] == pytest.approx(0.52)
    # 行動の i2i は既定 0.85 で強めに書き換える
    assert harness.image_calls[0]["inpaint_strength"] == 0.85


@pytest.mark.asyncio
async def test_action_image_error_keeps_previous_image(monkeypatch) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        )
    )
    harness = _build(monkeypatch, store=store, image_error=RuntimeError("no image"))
    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _types(events) == ["text", "text", "cost", "complete"]
    [history] = store.calls_of("add_history")
    assert history["image_data"] == b"before-image"
    assert history["after_description"] == "current look"
    assert history["seed"] is None
    assert _one(events, "complete").data["after_desc"] == "current look"


@pytest.mark.asyncio
async def test_action_text_error_uses_fallback_chunk(monkeypatch) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        )
    )
    harness = _build(monkeypatch, store=store, feeling_error=LLMServiceError("down"))
    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _types(events) == ["text", "image", "cost", "complete"]
    assert _one(events, "text").data == {"chunk": "(行動テキスト生成に失敗しました)"}


@pytest.mark.asyncio
async def test_action_surroundings_image_needs_its_own_action_on_novelai(
    monkeypatch,
) -> None:
    # NovelAI は生成ごとに人の操作が要るため、行動の画像に続けて 2 枚目を描かない
    monkeypatch.setattr(novelai_guard, "_auto_generation", False)
    harness = _build(monkeypatch, provider="novelai", store=FakeSessionStore())
    surroundings = AsyncMock(return_value=(b"surroundings", 0.2, 77))
    monkeypatch.setattr(harness.service, "_generate_surroundings_image", surroundings)
    events = await _run(
        harness,
        instruction="街を歩く",
        instruction_type="action",
        enable_surroundings_image=True,
    )

    assert "surroundings_image" not in _types(events)
    surroundings.assert_not_awaited()


@pytest.mark.asyncio
async def test_action_surroundings_image_with_previous_drawing_setting(
    monkeypatch, tmp_path
) -> None:
    # 設定の「NovelAI でも以前の動きを使う」が ON なら、以前と同じく続けて描く
    # (配布するものでは選べない設定なので、選べる作りにしたうえで ON にする)
    monkeypatch.setattr(novelai_guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", True)
    monkeypatch.setattr(novelai_guard, "_auto_generation", True)
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        )
    )
    harness = _build(monkeypatch, provider="novelai", store=store)
    monkeypatch.setattr(settings, "history_images_dir", tmp_path / "history_images")
    monkeypatch.setattr(
        harness.service,
        "_generate_surroundings_image",
        AsyncMock(return_value=(b"surroundings", 0.2, 77)),
    )
    events = await _run(
        harness,
        instruction="街を歩く",
        instruction_type="action",
        enable_surroundings_image=True,
    )

    assert _types(events) == [
        "text",
        "text",
        "image",
        "cost",
        "surroundings_image",
        "cost",
        "complete",
    ]
    surroundings = _one(events, "surroundings_image").data
    assert surroundings["history_id"] == "hist-1"
    assert surroundings["seed"] == 77
    [update] = store.calls_of("update_history_surroundings")
    assert update["history_id"] == "hist-1"
    assert update["surroundings_image_path"].startswith("history_images/surroundings_")
    costs = [event.data["cost_usd"] for event in events if event.type == "cost"]
    assert costs[1] == pytest.approx(0.2)
    saved = list((tmp_path / "history_images").glob("surroundings_*.png"))
    assert len(saved) == 1 and saved[0].read_bytes() == b"surroundings"


# ---------------------------------------------------------------------------
# 共通の前処理
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_character_references_dropped_on_economy_model(monkeypatch) -> None:
    store = FakeSessionStore()
    store.user_settings["nsfw_mode"] = True
    store.user_settings["novelai_image_model"] = "nai-diffusion-5-full-medium"
    harness = _build(monkeypatch, provider="novelai", store=store)
    await _run(harness, character_references=[{"image": "abc", "type": "character"}])

    assert harness.image_calls[0]["character_references"] is None
    assert harness.image_calls[0]["novelai_image_model_override"] == (
        "nai-diffusion-5-full-medium"
    )


@pytest.mark.asyncio
async def test_character_references_kept_on_v5_curated_model(monkeypatch) -> None:
    store = FakeSessionStore()
    store.user_settings["novelai_curated_image_model"] = "nai-diffusion-5-curated"
    harness = _build(monkeypatch, provider="novelai", store=store)
    refs = [{"image": "abc", "type": "costume", "include_outfit": False}]
    await _run(harness, character_references=refs)

    assert harness.image_calls[0]["character_references"] == refs
    assert harness.image_calls[0]["novelai_image_model_override"] == (
        "nai-diffusion-5-curated"
    )


@pytest.mark.asyncio
async def test_session_setup_failure_emits_error_only(monkeypatch) -> None:
    harness = _build(monkeypatch)
    monkeypatch.setattr(
        harness.service,
        "_get_or_create_session_for_stream",
        AsyncMock(side_effect=RuntimeError("no session")),
    )
    events = await _run(harness)

    assert _types(events) == ["error"]
    assert _one(events, "error").data == {"message": "no session"}


# ---------------------------------------------------------------------------
# 複数人表示: 設定と現在の姿（履歴に残す姿）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_multi_character_turn_records_looks_by_ref(monkeypatch) -> None:
    from gateway.services.character_service import CharacterLook, build_stage_roster
    from gateway.services.game_service import _MultiCharacterSections

    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="1boy, short black hair",
            feeling_text="前回",
            instruction="前回の指示",
        )
    )
    harness = _build(
        monkeypatch,
        provider="novelai",
        store=store,
        novelai_prompt_json={
            # LLM が人物の順番を入れ替えても ref で対応付ける
            "characters": [
                {"ref": "C2", "tags": "1girl, red hair, hostess dress"},
                {"ref": "C1", "tags": "1girl, milky beige hair, shocked"},
            ],
            "scene": "bar",
        },
    )
    records = [
        SimpleNamespace(
            id="nao",
            slot_index=0,
            name="ナオ",
            position="center",
            appearance_tags="1girl, milky beige hair, white blouse",
            appearance_natural="",
            is_protagonist=True,
            on_stage=True,
            negative_tags="",
            profile_json=None,
            appearance_lock=False,
            exclude_from_effects=False,
            # ユーザーが手番の後に主人公の設定を書き換えた
            appearance_spec_rev=1,
        ),
        SimpleNamespace(
            id="emma",
            slot_index=1,
            name="エマ",
            position="center",
            appearance_tags="1girl, red hair, hostess dress",
            appearance_natural="",
            is_protagonist=False,
            on_stage=True,
            negative_tags="",
            profile_json=None,
            appearance_lock=False,
            exclude_from_effects=False,
            appearance_spec_rev=0,
        ),
    ]
    previous = [
        {"character_id": "nao", "tags": "1boy, short black hair", "spec_rev": 0},
    ]
    looks = {"nao": CharacterLook(tags="1boy, short black hair", spec_rev=0)}
    sections = _MultiCharacterSections(
        image="## Registered Characters",
        stage=tuple(build_stage_roster(records, looks=looks)),
        previous_states=tuple(previous),
        registered_ids=frozenset({"nao", "emma"}),
    )
    monkeypatch.setattr(
        harness.service,
        "_load_multi_character_sections",
        AsyncMock(return_value=sections),
    )
    ensure = AsyncMock()
    monkeypatch.setattr(gs_module, "_ensure_protagonist_after_turn", ensure)

    await _run(
        harness,
        instruction="僕は、ホステスドレスの女性であるエマに呪文をかけられ、美少女になった",
        enable_multiple_people=True,
        use_character_panel=True,
    )

    novelai_call = next(c["novelai"] for c in harness.text_calls if "novelai" in c)
    # 主人公は直前の姿（1boy）ではなく、書き換えた設定の姿から描く
    assert novelai_call["previous_prompt"] == "1girl, milky beige hair, white blouse"
    [history] = harness.store.calls_of("add_history")
    assert history["after_description"] == "1girl, milky beige hair, shocked"
    assert sorted(history["character_states"], key=lambda s: s["character_id"]) == [
        {
            "character_id": "emma",
            "tags": "1girl, red hair, hostess dress",
            "spec_rev": 0,
        },
        {
            "character_id": "nao",
            "tags": "1girl, milky beige hair, shocked",
            "spec_rev": 1,
        },
    ]
    ensure.assert_awaited_once()


def _stage_record(record_id: str, slot_index: int, **fields: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "id": record_id,
        "slot_index": slot_index,
        "name": record_id,
        "position": "center",
        "appearance_tags": "",
        "appearance_natural": "",
        "is_protagonist": False,
        "on_stage": True,
        "negative_tags": "",
        "profile_json": None,
        "appearance_lock": False,
        "exclude_from_effects": False,
        "appearance_spec_rev": 0,
    }
    values.update(fields)
    return SimpleNamespace(**values)


@pytest.mark.asyncio
async def test_turn_targeting_only_another_character_keeps_protagonist(
    monkeypatch,
) -> None:
    """主人公とリョウが指示対象外で、アヤだけが着替える手番。"""
    from gateway.services.character_service import CharacterLook, build_stage_roster
    from gateway.services.game_service import _MultiCharacterSections

    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="1girl, brown hair, red dress",
            feeling_text="前回",
            instruction="前回の指示",
        )
    )
    harness = _build(
        monkeypatch,
        provider="novelai",
        store=store,
        novelai_prompt_json={
            "characters": [
                # LLM が指示対象外の主人公まで着替えさせてしまった出力
                {"ref": "C1", "tags": "1girl, brown hair, green dress"},
                {"ref": "C2", "tags": "1boy, black hair, blue suit"},
                {"ref": "C3", "tags": "1girl, blonde hair, green dress"},
            ],
            "scene": "room",
            "targets": ["C3"],
        },
    )
    records = [
        _stage_record(
            "emi",
            0,
            name="エミ",
            position="left",
            appearance_tags="1girl, brown hair, white t-shirt",
            is_protagonist=True,
            exclude_from_effects=True,
        ),
        _stage_record(
            "ryo",
            1,
            name="リョウ",
            position="right",
            appearance_tags="1boy, black hair, blue suit",
            exclude_from_effects=True,
        ),
        _stage_record(
            "aya",
            2,
            name="アヤ",
            position="center",
            appearance_tags="1girl, blonde hair, yellow dress",
        ),
    ]
    aya_stats = {"bloom": 10, "shame": 50, "adaptation": 4, "transformation_count": 1}
    previous = [
        {"character_id": "emi", "tags": "1girl, brown hair, red dress", "spec_rev": 0},
        {
            "character_id": "aya",
            "tags": "1girl, blonde hair, yellow dress",
            "spec_rev": 0,
            "stats": aya_stats,
        },
    ]
    looks = {
        "emi": CharacterLook(tags="1girl, brown hair, red dress", spec_rev=0),
        "aya": CharacterLook(
            tags="1girl, blonde hair, yellow dress", spec_rev=0, stats=aya_stats
        ),
    }
    sections = _MultiCharacterSections(
        text="[同シーンの登場キャラクター一覧]",
        image="## Registered Characters",
        stage=tuple(build_stage_roster(records, looks=looks)),
        previous_states=tuple(previous),
        registered_ids=frozenset({"emi", "ryo", "aya"}),
    )
    monkeypatch.setattr(
        harness.service,
        "_load_multi_character_sections",
        AsyncMock(return_value=sections),
    )
    monkeypatch.setattr(gs_module, "_ensure_protagonist_after_turn", AsyncMock())

    events = await _run(
        harness,
        instruction="緑の長袖のロングワンピース、白い靴",
        enable_multiple_people=True,
        use_character_panel=True,
    )

    # 主人公のタグ記録・パラメータ・変身回数は動かさない
    assert _types(events) == ["text", "text", "image", "cost", "complete"]
    assert _one(events, "complete").data["transformation_count"] == 2
    assert store.calls_of("increment_transformation_count") == []
    assert store.calls_of("update_session_stats") == []
    assert store.calls_of("save_transformation_tag") == []

    # 指示対象外の主人公は今の姿のまま、登録した立ち位置の左から順に並ぶ
    call = harness.image_calls[0]
    assert [(c["prompt"], c["position"]) for c in call["characters"]] == [
        ("1girl, brown hair, red dress", (0.1, 0.5)),
        ("1girl, blonde hair, green dress", (0.5, 0.5)),
        ("1boy, black hair, blue suit", (0.9, 0.5)),
    ]
    assert all(c["fixed_position"] for c in call["characters"])

    # 心境は主人公が見た反応として書かせる
    [feeling] = harness.feeling_calls
    assert "姿が変わったのは主人公ではなく" in feeling["system_prompt"]
    assert (
        "- アヤ：1girl, blonde hair, yellow dress → 1girl, blonde hair, green dress"
        in (feeling["user_prompt"])
    )

    # アヤだけパラメータが進み、主人公の姿（履歴）は前回のまま
    [history] = store.calls_of("add_history")
    assert history["after_description"] == "1girl, brown hair, red dress"
    by_id = {s["character_id"]: s for s in history["character_states"]}
    assert by_id["emi"]["tags"] == "1girl, brown hair, red dress"
    assert by_id["aya"]["tags"] == "1girl, blonde hair, green dress"
    assert by_id["aya"]["stats"]["transformation_count"] == 2
    assert set(by_id["aya"]["stats"]) == set(aya_stats)
    assert "stats" not in by_id["emi"]


# ---------------------------------------------------------------------------
# 依頼モード
# ---------------------------------------------------------------------------

_SESSION_REQUEST = {
    "wish": "舞踏会のお姫様になってみたい",
    "status": "active",
    "preferences": [
        {"id": "p1", "text": "淡いピンクのドレス", "hint": "色合い"},
        {"id": "p2", "text": "膝より長い丈", "hint": "丈"},
    ],
}


@pytest.mark.asyncio
async def test_request_mode_evaluates_before_feeling_and_reports_fulfilment(
    monkeypatch,
) -> None:
    store = FakeSessionStore(session_request=_SESSION_REQUEST)
    harness = _build(monkeypatch, store=store)
    evaluation = {
        "satisfaction": 100,
        "fit": "perfect",
        "met_preference_ids": ["p1", "p2"],
        "hint": "",
    }
    evaluate = AsyncMock(return_value=evaluation)
    view = {"wish": _SESSION_REQUEST["wish"], "satisfaction": 100}
    monkeypatch.setattr(gs_module.session_request_service, "evaluate_turn", evaluate)
    monkeypatch.setattr(
        gs_module.session_request_service,
        "get_request_view",
        AsyncMock(return_value=view),
    )

    events = await _run(harness)

    assert _types(events) == [
        "text",
        "text",
        "tags",
        "stats",
        "request_evaluation",
        "image",
        "cost",
        "complete",
    ]
    assert _one(events, "request_evaluation").data == {
        "request": view,
        "newly_fulfilled": True,
    }
    # 評価は画像生成前に確定した姿で行い、心境に依頼の願いと満たした好みを渡す
    assert (
        evaluate.await_args.kwargs["current_look"] == "赤いドレスに着替えるに変身した姿"
    )
    # 画像を読むプロバイダーでは、手番前の姿(画像の説明)も評価に渡し、自然文で照合する
    assert evaluate.await_args.kwargs["previous_look"] == "described image"
    assert evaluate.await_args.kwargs["look_is_tags"] is False
    feeling_prompt = harness.feeling_calls[0]["user_prompt"]
    assert "舞踏会のお姫様になってみたい" in feeling_prompt
    assert "淡いピンクのドレス" in feeling_prompt
    [history] = store.calls_of("add_history")
    assert history["request_evaluation"] == evaluation
    assert store.calls_of("mark_session_request_fulfilled") == [
        {"session_id": SESSION_ID, "history_id": "hist-1"}
    ]


@pytest.mark.asyncio
async def test_request_mode_keeps_turn_when_evaluation_fails(monkeypatch) -> None:
    store = FakeSessionStore(
        session_request={**_SESSION_REQUEST, "status": "fulfilled"}
    )
    harness = _build(monkeypatch, store=store)
    monkeypatch.setattr(
        gs_module.session_request_service,
        "evaluate_turn",
        AsyncMock(return_value=None),
    )

    monkeypatch.setattr(
        gs_module.session_request_service,
        "get_request_view",
        AsyncMock(return_value={"wish": _SESSION_REQUEST["wish"]}),
    )

    events = await _run(harness)

    # 評価に失敗しても手番は続け、心境には願いだけを添える。手数として数えるため
    # 失敗の印を履歴に残し、残り手数を画面へ届ける
    assert "舞踏会のお姫様になってみたい" in harness.feeling_calls[0]["user_prompt"]
    assert store.calls_of("add_history")[0]["request_evaluation"] == {"failed": True}
    assert _one(events, "request_evaluation").data["newly_fulfilled"] is False
    assert store.calls_of("mark_session_request_fulfilled") == []


def _assert_request_feeling_prompt(call: dict[str, Any]) -> None:
    """依頼モードの心境は、強制された変身として書く心理段階を使わない。"""
    system_prompt = call["system_prompt"]
    user_prompt = call["user_prompt"]
    assert "強制ではなく、本人が望んで頼んだもの" in system_prompt
    assert "強制的に変えられる" not in system_prompt
    assert "3. 願いとの距離" in user_prompt
    assert "抵抗と理屈" not in user_prompt
    assert "嘘でしょ...こんなの聞いてない..." not in user_prompt


@pytest.mark.asyncio
async def test_request_mode_replaces_forced_stage_on_first_dress_up(
    monkeypatch,
) -> None:
    # 初回変身(強制された変身として書く段階)でも依頼用の心境に差し替える
    store = FakeSessionStore(
        session_request=_SESSION_REQUEST,
        protagonist_profile={"tsf_attitude": "女の子の姿には密かに憧れている"},
    )
    harness = _build(monkeypatch, store=store, session=_session(count=0))
    monkeypatch.setattr(
        gs_module.session_request_service,
        "evaluate_turn",
        AsyncMock(return_value=None),
    )

    await _run(harness)

    call = harness.feeling_calls[0]
    _assert_request_feeling_prompt(call)
    assert "初めて願いが形になる瞬間" in call["system_prompt"]
    # 頼んでいない体の変化は、主人公の TSF への態度に従わせる
    assert "TSFへの態度: 女の子の姿には密かに憧れている" in call["system_prompt"]


@pytest.mark.asyncio
async def test_request_mode_replaces_reality_feeling(monkeypatch) -> None:
    store = FakeSessionStore(session_request=_SESSION_REQUEST)
    harness = _build(monkeypatch, store=store)
    monkeypatch.setattr(
        gs_module.session_request_service,
        "evaluate_turn",
        AsyncMock(
            return_value={
                "satisfaction": 20,
                "fit": "partial",
                "met_preference_ids": [],
                "hint": "",
            }
        ),
    )

    await _run(
        harness,
        instruction="世界の常識が変わる",
        transformation_type="reality",
        instruction_type="reality_alter",
    )

    call = harness.feeling_calls[0]
    _assert_request_feeling_prompt(call)
    assert "という現実改変で、世界ごと姿が書き換わった" in call["user_prompt"]
    assert "元に戻して" not in call["system_prompt"]
    # TSF への態度が無ければ、性格から想像させる
    assert "TSFへの態度:" not in call["system_prompt"]


@pytest.mark.asyncio
async def test_request_mode_falls_back_to_template_tsf_attitude(monkeypatch) -> None:
    # 人物パネルに主人公の設定が無ければ、テンプレートキャラクターの TSF への態度を使う
    store = FakeSessionStore(session_request=_SESSION_REQUEST)
    character = _character()
    character.tsf_attitude = "お嬢様にずっと憧れている"
    harness = _build(monkeypatch, store=store, character=character)
    monkeypatch.setattr(
        gs_module.session_request_service,
        "evaluate_turn",
        AsyncMock(return_value=None),
    )

    await _run(harness)

    assert (
        "TSFへの態度: お嬢様にずっと憧れている"
        in harness.feeling_calls[0]["system_prompt"]
    )


@pytest.mark.asyncio
async def test_request_mode_uses_custom_character_tsf_attitude(monkeypatch) -> None:
    # テンプレートにも人物パネルにも無ければ、カスタム画像のキャラクターの設定を使う
    store = FakeSessionStore(session_request=_SESSION_REQUEST)
    harness = _build(monkeypatch, store=store)
    monkeypatch.setattr(
        harness.service,
        "_load_custom_session_metadata",
        lambda _id: {"tsf_attitude": "王子様になってみたい"},
    )
    monkeypatch.setattr(
        gs_module.session_request_service,
        "evaluate_turn",
        AsyncMock(return_value=None),
    )

    await _run(harness)

    assert (
        "TSFへの態度: 王子様になってみたい" in harness.feeling_calls[0]["system_prompt"]
    )


# ---------------------------------------------------------------------------
# カスタム画像のキャラクター(テンプレートキャラクター無し)
# ---------------------------------------------------------------------------

_CUSTOM_METADATA = {
    "name": "リン",
    "pronoun": "私",
    "gender": "woman",
    "personality": "気が強いツンデレ",
    "description": "赤髪の剣士",
}


def _build_custom(monkeypatch, **kwargs) -> Harness:
    harness = _build(monkeypatch, **kwargs)
    monkeypatch.setattr(
        harness.service,
        "_get_or_create_session_for_stream",
        AsyncMock(return_value=(_session(), None, b"before-image")),
    )
    monkeypatch.setattr(
        harness.service, "_load_custom_session_metadata", lambda _id: _CUSTOM_METADATA
    )
    return harness


@pytest.mark.asyncio
async def test_custom_character_personality_reaches_dress_up_feeling(
    monkeypatch,
) -> None:
    harness = _build_custom(monkeypatch)

    await _run(harness, character_id=None)

    system_prompt = harness.feeling_calls[0]["system_prompt"]
    assert "- 性格: 気が強いツンデレ" in system_prompt
    assert "- 説明: 赤髪の剣士" in system_prompt


@pytest.mark.asyncio
async def test_custom_character_personality_reaches_action_text(monkeypatch) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        )
    )
    harness = _build_custom(monkeypatch, store=store)

    await _run(
        harness, character_id=None, instruction="街を歩く", instruction_type="action"
    )

    prompts = (
        harness.feeling_calls[0]["system_prompt"]
        + harness.feeling_calls[0]["user_prompt"]
    )
    assert "気が強いツンデレ" in prompts


@pytest.mark.asyncio
async def test_request_turn_limit_stops_before_generation(monkeypatch) -> None:
    # 施術の手数を使い切ったら、画像生成も LLM も呼ばずに止める
    store = FakeSessionStore(
        session_request={**_SESSION_REQUEST, "turn_limit": 2},
        request_evaluations=[{"satisfaction": 40}, {"failed": True}],
    )
    harness = _build(monkeypatch, store=store)
    evaluate = AsyncMock(return_value=None)
    monkeypatch.setattr(gs_module.session_request_service, "evaluate_turn", evaluate)

    events = await _run(harness)

    assert _types(events) == ["error"]
    assert "施術の手数を使い切りました" in events[0].data["message"]
    assert harness.image_calls == []
    assert harness.feeling_calls == []
    assert evaluate.await_count == 0
    assert store.calls_of("add_history") == []


@pytest.mark.asyncio
async def test_request_turn_limit_leaves_action_turns_alone(monkeypatch) -> None:
    # 行動の手番は施術の手数に数えず、上限に達していても行える
    store = FakeSessionStore(
        session_request={**_SESSION_REQUEST, "turn_limit": 1},
        request_evaluations=[{"satisfaction": 40}],
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        ),
    )
    harness = _build(monkeypatch, store=store)

    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert "error" not in _types(events)
    assert store.calls_of("add_history")[0]["instruction_type"] == "action"


@pytest.mark.asyncio
@pytest.mark.parametrize(("sensitive", "framed"), [(True, True), (False, False)])
async def test_salon_experience_action_turn_is_framed_as_the_salon_dream(
    monkeypatch, sensitive: bool, framed: bool
) -> None:
    # 過激施術の体験の場面(行動の手番)は、サロンが仕上げの姿のまま見せる夢として書かせる
    store = FakeSessionStore(
        session_request={**_SESSION_REQUEST, "sensitive": sensitive},
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        ),
    )
    harness = _build(monkeypatch, store=store)

    await _run(harness, instruction="夢の中の寝室で", instruction_type="action")

    user_prompt = harness.feeling_calls[0]["user_prompt"]
    assert ("【サロンが見せる夢】" in user_prompt) is framed
    assert ("舞踏会のお姫様になってみたい" in user_prompt) is framed
    # 画像の指示では、行為に合わせて裸にせず仕上げた服を残させる
    assert (
        "keeps the outfit of their current look" in repr(harness.text_calls)
    ) is framed


# ---------------------------------------------------------------------------
# 提供元の内容フィルターに途中で止められた本文の書き直し
# ---------------------------------------------------------------------------


def _filtered_feeling(monkeypatch, harness: Harness, attempts: list[list[str]]):
    """心境のストリームを、内容フィルターに止められる回のある偽物に差し替える。

    attempts の各要素がその回に届く断片。最後の要素以外の回は、断片を流したあと止められる。
    止める回数を attempts と同じにしたいときは、末尾に None を置く。
    """
    opted_in: list[bool] = []
    plan = list(attempts)

    async def fake_feeling_stream(**kwargs: Any):
        harness.feeling_calls.append(kwargs)
        opted_in.append(llm_module._filtered_text_raises.get())
        chunks = plan.pop(0)
        for chunk in chunks:
            yield chunk
        if plan:
            raise LLMTextFilteredError("NanoGPT の内容フィルターが止めました。")

    monkeypatch.setattr(
        gs_module.llm_service, "generate_feeling_stream", fake_feeling_stream
    )
    return opted_in


@pytest.mark.asyncio
async def test_dress_up_rewrites_feeling_stopped_by_a_content_filter(
    monkeypatch,
) -> None:
    store = FakeSessionStore()
    harness = _build(monkeypatch, store=store)
    opted_in = _filtered_feeling(
        monkeypatch, harness, [["途中まで"], ["書き直した", "心境"]]
    )

    events = await _run(harness)

    # 届いた分を消す合図を挟んで、最初から流し直す
    assert _types(events)[:4] == ["text", "text_reset", "text", "text"]
    assert "text_filtered" not in _types(events)
    assert "error" not in _types(events)
    assert _one(events, "complete").data["feeling_text"] == "書き直した心境"
    assert store.calls_of("add_history")[0]["feeling_text"] == "書き直した心境"
    # 中断を例外で受け取ると伝えたうえで、2 回だけ生成する
    assert opted_in == [True, True]


@pytest.mark.asyncio
async def test_dress_up_keeps_what_arrived_when_the_rewrite_is_stopped_too(
    monkeypatch,
) -> None:
    store = FakeSessionStore()
    harness = _build(monkeypatch, store=store)
    _filtered_feeling(monkeypatch, harness, [["途中まで"], ["また途中"], []])

    events = await _run(harness)

    assert _types(events)[:4] == ["text", "text_reset", "text", "text_filtered"]
    assert "内容フィルター" in _one(events, "text_filtered").data["message"]
    # 作り直しは 1 回だけ。2 回目に届いた分を本文として残し、手番は成立させる
    assert len(harness.feeling_calls) == 2
    assert "error" not in _types(events)
    assert _one(events, "complete").data["feeling_text"] == "また途中"
    assert store.calls_of("add_history")[0]["feeling_text"] == "また途中"


@pytest.mark.asyncio
async def test_request_mode_rewrite_does_not_evaluate_the_turn_twice(
    monkeypatch,
) -> None:
    store = FakeSessionStore(session_request=_SESSION_REQUEST)
    harness = _build(monkeypatch, store=store)
    evaluation = {
        "satisfaction": 60,
        "fit": "partial",
        "met_preference_ids": ["p1"],
        "hint": "",
    }
    evaluate = AsyncMock(return_value=evaluation)
    monkeypatch.setattr(gs_module.session_request_service, "evaluate_turn", evaluate)
    monkeypatch.setattr(
        gs_module.session_request_service,
        "get_request_view",
        AsyncMock(return_value={"wish": _SESSION_REQUEST["wish"]}),
    )
    _filtered_feeling(monkeypatch, harness, [["途中まで"], ["書き直した心境"]])

    events = await _run(harness)

    assert _types(events)[:3] == ["text", "text_reset", "text"]
    assert evaluate.await_count == 1
    assert store.calls_of("add_history")[0]["feeling_text"] == "書き直した心境"
    assert store.calls_of("add_history")[0]["request_evaluation"] == evaluation


@pytest.mark.asyncio
async def test_action_turn_rewrites_text_stopped_by_a_content_filter(
    monkeypatch,
) -> None:
    store = FakeSessionStore(
        latest_history=SimpleNamespace(
            after_description="current look", feeling_text="", instruction="x"
        ),
    )
    harness = _build(monkeypatch, store=store)
    _filtered_feeling(monkeypatch, harness, [["途中まで"], ["書き直した行動"]])

    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _types(events)[:3] == ["text", "text_reset", "text"]
    assert "error" not in _types(events)
    assert store.calls_of("add_history")[0]["feeling_text"] == "書き直した行動"
