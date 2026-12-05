"""通常プレイを「1 回の操作で NovelAI の文章生成は 1 回まで」にした流れのテスト。

NovelAI だけの構成では、手番は絵まで(タグづくり 1 回 + 絵 1 枚)で終え、本文は
別の操作(stream_turn_text)で書く。送信の回数は novelai_text_attempts で数える
(枠の例外は握りつぶされることが多いため、例外ではなく回数で確かめる)。
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from gateway.consts.session_request import (
    REQUEST_EVALUATION_FAILED,
    REQUEST_EVALUATION_PENDING,
)
from gateway.models import PersistedHistory
from gateway.services import game_service as gs_module
from gateway.services.llm_json import SECTION_MARKER
from gateway.services.play_memory_service import play_memory_service
from tests.unit.test_play_with_stream_characterization import (
    SESSION_ID,
    FakeSessionStore,
    _build,
    _one,
    _run,
    _session,
    _types,
)

TAG_JSON = json.dumps({"character": "1boy, red dress", "scene": "scene tags"})
REQUEST = {
    "wish": "春らしい、やわらかい雰囲気になりたい",
    "preferences": [
        {"id": "p1", "hint": "色合い", "text": "淡い色"},
        {"id": "p2", "hint": "丈", "text": "ひざ下の丈"},
    ],
    "questions": [],
    "status": "active",
    "turn_limit": None,
    "question_limit": 0,
}


class PendingStore(FakeSessionStore):
    """本文を待つ手番を履歴として持てる偽のストア。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.saved: PersistedHistory | None = None
        self.session = _session()

    async def add_history(self, **kwargs: Any):
        self._record("add_history", **kwargs)
        pending = kwargs.get("pending_text")
        evaluation = kwargs.get("request_evaluation")
        self.saved = PersistedHistory(
            id="hist-1",
            session_id=SESSION_ID,
            instruction=kwargs["instruction"],
            image_path="history_images/hist-1.png",
            feeling_text=kwargs.get("feeling_text"),
            before_description=kwargs.get("before_description"),
            after_description=kwargs.get("after_description"),
            created_at=None,  # type: ignore[arg-type]
            instruction_type=kwargs.get("instruction_type"),
            request_evaluation_json=json.dumps(evaluation) if evaluation else None,
            pending_text_json=json.dumps(pending, ensure_ascii=False)
            if pending
            else None,
        )
        if evaluation is not None:
            self.request_evaluations.append(evaluation)
        return self.saved

    async def get_history_by_id(self, history_id: str):
        return self.saved if self.saved and self.saved.id == history_id else None

    async def get_session_by_id(self, session_id: str):
        return self.session

    async def complete_history_text(self, history_id: str, **kwargs: Any):
        self._record("complete_history_text", history_id=history_id, **kwargs)
        assert self.saved is not None
        self.saved.feeling_text = kwargs["feeling_text"]
        self.saved.pending_text_json = None
        if kwargs.get("request_evaluation") is not None:
            self.request_evaluations[-1] = kwargs["request_evaluation"]
        return self.saved


def _novelai_harness(monkeypatch, store: PendingStore | None = None, **kwargs: Any):
    store = store or PendingStore(
        latest_history=SimpleNamespace(
            after_description="1boy, previous prompt",
            feeling_text="前回",
            instruction="前回の指示",
        )
    )
    harness = _build(
        monkeypatch, provider="novelai", store=store, real_llm=True, **kwargs
    )
    # 依頼の表示は DB を読むので差し替える
    monkeypatch.setattr(
        gs_module.session_request_service,
        "get_request_view",
        AsyncMock(return_value={"wish": REQUEST["wish"]}),
    )
    # プレイメモの読み出しも DB を読むので差し替える
    monkeypatch.setattr(
        play_memory_service, "build_context", AsyncMock(return_value="")
    )
    return harness


async def _text_turn(harness, history_id: str = "hist-1") -> list[Any]:
    return [event async for event in harness.service.stream_turn_text(history_id)]


# ---------------------------------------------------------------------------
# 1 回目の操作: 絵まで
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dress_up_draws_without_text_and_keeps_the_prompt(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    events = await _run(harness, use_play_memory=True)

    # 本文は流さない。タグ・パラメータ・絵はいまどおりこの操作で確定する
    assert _types(events) == ["tags", "stats", "image", "cost", "complete"]
    complete = _one(events, "complete").data
    assert complete["text_pending"] == "feeling"
    assert complete["feeling_text"] == ""
    # プレイメモの更新は補助の生成なので、この操作では送らない
    assert complete["play_memory_update"] == "skipped"

    saved = harness.store.calls_of("add_history")[0]
    assert saved["feeling_text"] == ""
    pending = saved["pending_text"]
    assert pending["kind"] == "feeling"
    assert "赤いドレスに着替える" in pending["user_prompt"]
    assert pending["system_prompt"]
    assert pending["max_tokens"] == 1024

    # NovelAI へ送った文章生成は、絵のタグづくりの 1 回だけ
    assert novelai_text_attempts.attempts == 1
    # 実績の分類は LLM を呼ばず、規則で行う
    gs_module.classify_for_achievement.assert_not_awaited()
    assert len(harness.image_calls) == 1


@pytest.mark.asyncio
async def test_reality_turn_is_split_the_same_way(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    events = await _run(
        harness,
        instruction="みんなが彼を最初から女の子だと思っている",
        transformation_type="reality",
        instruction_type="reality_alter",
    )

    assert "text" not in _types(events)
    assert "reality_attribute_added" in _types(events)
    assert _one(events, "complete").data["text_pending"] == "feeling"
    assert novelai_text_attempts.attempts == 1


@pytest.mark.asyncio
async def test_action_turn_skips_the_summary_and_keeps_the_prompt(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    events = await _run(harness, instruction="街を歩く", instruction_type="action")

    assert _types(events) == ["image", "cost", "complete"]
    assert _one(events, "complete").data["text_pending"] == "feeling"
    pending = harness.store.calls_of("add_history")[0]["pending_text"]
    assert "街を歩く" in pending["user_prompt"]
    # 前の状況の要約は作らず、タグづくりの 1 回だけ
    assert novelai_text_attempts.attempts == 1


@pytest.mark.asyncio
async def test_congruence_uses_rules_when_the_judge_would_go_to_novelai(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    store = PendingStore(
        user_settings={
            "nsfw_mode": False,
            "difficulty": "normal",
            "language": "ja",
            "novelai_text_model": None,
            "bloom_calc_method": "legacy",
            "feeling_mode": "gender_aware",
            "gender_congruence_llm_enabled": True,
        }
    )
    harness = _novelai_harness(monkeypatch, store=store)
    novelai_text_attempts.queue(TAG_JSON)
    await _run(harness)

    # 性別適合の LLM 判定を送らず、タグづくりの 1 回だけ
    assert novelai_text_attempts.attempts == 1


@pytest.mark.usefixtures("previous_behavior_available")
@pytest.mark.asyncio
async def test_previous_behavior_keeps_the_single_action_flow(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    from gateway.services import novelai_generation_guard as guard

    guard.set_novelai_auto_generation(True)
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON, "心境の本文")
    events = await _run(harness)

    # 「以前の動き」ON: 本文もこの操作で作り、待ちは残さない
    assert "text" in _types(events)
    complete = _one(events, "complete").data
    assert "text_pending" not in complete
    assert complete["feeling_text"] == "心境の本文"
    assert harness.store.calls_of("add_history")[0]["pending_text"] is None


# ---------------------------------------------------------------------------
# 2 回目の操作: 本文
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_text_turn_writes_the_text_with_one_generation(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    await _run(harness)
    pending = harness.store.calls_of("add_history")[0]["pending_text"]
    novelai_text_attempts.reset()

    novelai_text_attempts.queue("鏡の前で、息をのんだ。")
    events = await _text_turn(harness)

    assert _types(events)[-1] == "complete"
    text = "".join(e.data["chunk"] for e in events if e.type == "text")
    assert text == "鏡の前で、息をのんだ。"
    assert _one(events, "complete").data["feeling_text"] == text
    # 1 回目の操作で残したプロンプトをそのまま送る
    assert novelai_text_attempts.prompts == [
        (pending["system_prompt"], pending["user_prompt"])
    ]
    assert novelai_text_attempts.attempts == 1
    done = harness.store.calls_of("complete_history_text")[0]
    assert done["feeling_text"] == text
    assert done["request_evaluation"] is None
    assert harness.store.saved.pending_text is None


@pytest.mark.asyncio
async def test_failed_text_turn_keeps_the_turn_waiting(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    await _run(harness)
    novelai_text_attempts.reset()

    novelai_text_attempts.queue(RuntimeError("upstream down"))
    events = await _text_turn(harness)

    assert _types(events) == ["error"]
    assert harness.store.calls_of("complete_history_text") == []
    # 待ちは残る(押し直せる)
    assert harness.store.saved.pending_text is not None

    # 空の本文も保存しない
    novelai_text_attempts.queue("   ")
    events = await _text_turn(harness)
    assert _one(events, "error").data["code"] == "text_empty"
    assert harness.store.saved.pending_text is not None


@pytest.mark.asyncio
async def test_text_turn_refuses_a_turn_that_is_not_waiting(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    harness = _novelai_harness(monkeypatch)
    novelai_text_attempts.queue(TAG_JSON)
    await _run(harness)
    novelai_text_attempts.reset()
    novelai_text_attempts.queue("本文")
    await _text_turn(harness)
    novelai_text_attempts.reset()

    # 書き終えた手番をもう一度押しても生成しない
    events = await _text_turn(harness)
    assert _one(events, "error").data["code"] == "text_not_pending"
    events = await _text_turn(harness, "missing")
    assert _one(events, "error").data["code"] == "history_not_found"
    assert novelai_text_attempts.attempts == 0


# ---------------------------------------------------------------------------
# 依頼モード
# ---------------------------------------------------------------------------


def _reaction(evaluation: dict[str, Any], text: str) -> str:
    return f"{json.dumps(evaluation, ensure_ascii=False)}\n{SECTION_MARKER}\n{text}"


@pytest.mark.asyncio
async def test_request_turn_waits_for_scoring_until_it_is_shown(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    store = PendingStore(session_request=dict(REQUEST))
    harness = _novelai_harness(monkeypatch, store=store)
    novelai_text_attempts.queue(
        json.dumps({"character": "1girl, pale blue dress, midi skirt", "scene": "room"})
    )
    events = await _run(harness)

    # 1 回目: 採点も反応も作らず、採点待ちの印で手数に数える
    assert "text" not in _types(events)
    assert _one(events, "complete").data["text_pending"] == "request"
    saved = store.calls_of("add_history")[0]
    assert saved["request_evaluation"] == REQUEST_EVALUATION_PENDING
    assert saved["pending_text"]["kind"] == "request"
    assert saved["pending_text"]["request"]["look_is_tags"] is True
    assert _one(events, "request_evaluation").data["newly_fulfilled"] is False
    assert novelai_text_attempts.attempts == 1
    novelai_text_attempts.reset()

    # 2 回目: 採点と反応を 1 回の生成で作る
    novelai_text_attempts.queue(
        _reaction(
            {
                "fit": "perfect",
                "met_preferences": [
                    {"id": "p1", "evidence": "pale blue dress"},
                    {"id": "p2", "evidence": "midi skirt"},
                ],
                "hints": [],
            },
            "わあ……こんな色、ずっと着てみたかったんです。",
        )
    )
    events = await _text_turn(harness)

    text = "".join(e.data["chunk"] for e in events if e.type == "text")
    # 画面へ流すのは反応だけ(採点の JSON と区切りは流さない)
    assert text == "わあ……こんな色、ずっと着てみたかったんです。"
    assert novelai_text_attempts.attempts == 1
    system, user = novelai_text_attempts.prompts[0]
    assert SECTION_MARKER in system
    assert "request_judging" in user and "淡い色" in user

    done = store.calls_of("complete_history_text")[0]
    assert done["feeling_text"] == text
    evaluation = done["request_evaluation"]
    assert evaluation["fit"] == "perfect"
    assert evaluation["met_preference_ids"] == ["p1", "p2"]
    assert evaluation["satisfaction"] == 100
    # 依頼の達成は、採点したこの操作で決まる
    assert _one(events, "request_evaluation").data["newly_fulfilled"] is True
    assert store.calls_of("mark_session_request_fulfilled") == [
        {"session_id": SESSION_ID, "history_id": "hist-1"}
    ]


@pytest.mark.asyncio
async def test_request_reaction_without_readable_scoring_still_saves_the_text(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    store = PendingStore(session_request=dict(REQUEST))
    harness = _novelai_harness(monkeypatch, store=store)
    novelai_text_attempts.queue(TAG_JSON)
    await _run(harness)
    novelai_text_attempts.reset()

    # 採点を書かず、反応だけが届いた
    novelai_text_attempts.queue("うーん、悪くはないんですけど……。")
    events = await _text_turn(harness)

    done = store.calls_of("complete_history_text")[0]
    assert done["feeling_text"] == "うーん、悪くはないんですけど……。"
    # 採点なしの手番として残す(手数には数える)
    assert done["request_evaluation"] == REQUEST_EVALUATION_FAILED
    assert _one(events, "request_evaluation").data["newly_fulfilled"] is False
    assert novelai_text_attempts.attempts == 1


@pytest.mark.asyncio
async def test_request_turn_without_split_scores_and_reacts_in_one_generation(
    monkeypatch, novelai_text_attempts
) -> None:
    # 本文だけ NovelAI(画像は別): 絵の編集指示は NovelAI の文章 API を使わないので
    # 手番は分けない。採点(補助)と反応(本文)が 2 回にならないよう、1 回にまとめる
    store = PendingStore(session_request=dict(REQUEST))
    harness = _novelai_harness(
        monkeypatch,
        store=store,
        providers={
            "feeling_provider": "novelai",
            "image_provider": "selfhost",
            "image_description_provider": "selfhost",
            "openrouter_api_key": "",
        },
    )
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    novelai_text_attempts.queue(
        _reaction(
            {"fit": "partial", "met_preferences": [], "hints": []},
            "少しだけ、近づいた気がします。",
        )
    )
    events = await _run(harness)

    text = "".join(e.data["chunk"] for e in events if e.type == "text")
    assert text == "少しだけ、近づいた気がします。"
    complete = _one(events, "complete").data
    assert "text_pending" not in complete
    saved = store.calls_of("add_history")[0]
    assert saved["pending_text"] is None
    assert saved["request_evaluation"]["fit"] == "partial"
    assert novelai_text_attempts.attempts == 1
