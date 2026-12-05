"""サロン経営を「1 回の操作で NovelAI の文章生成は 1 回まで」にした流れのテスト。

NovelAI だけの構成では、接客の開始は文章を生成せず、依頼は「依頼を聞く」の操作で
1 回だけ作る。質問・会計・週の締めも、1 回の操作で送る文章は 1 回まで。
送信の回数は novelai_text_attempts で数える(依頼の生成そのものは差し替えない)。
施術の手番(絵と、採点＋反応の 2 回の操作)は test_play_turn_single_call.py で確かめる。
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pytest

from gateway.databases.models import History, User
from gateway.services import salon_service as salon_module
from gateway.services.salon_rules import Customer
from gateway.services.salon_service import SalonError, salon_service
from gateway.services.session import DEFAULT_USER_ID, session_store
from gateway.services.session_request_service import session_request_service

GENERATED = {
    "wish": "一度でいいから、舞踏会のお姫様になってみたいんだ",
    "preferences": [
        {"text": "淡いピンクのドレス", "hint": "色合い"},
        {"text": "膝より長い丈", "hint": "丈"},
    ],
}
REVIEW = "鏡を見るたびに、あの日の気持ちを思い出します。"


@pytest.fixture
async def salon(isolated_db, monkeypatch) -> list[str]:
    """お客様 1 人のサロン。セッションの作成だけを差し替え、作った ID を返す。"""
    async with isolated_db.async_factory() as db:
        db.add(User(id=DEFAULT_USER_ID))
        await db.commit()
    started: list[str] = []

    async def fake_pool(_db):
        return [Customer("template", "yuya", "水瀬ユウヤ", "man")]

    async def fake_start_session(**_kwargs):
        session = await session_store.create_session(image_path="img/start.png")
        async with isolated_db.async_factory() as db:
            db.add(
                History(
                    id=f"start-{session.id}",
                    session_id=session.id,
                    instruction="初期状態",
                    image_path="img/start.png",
                    after_description="スーツ姿の青年",
                    created_at=datetime(2026, 11, 1, 10, 0),
                )
            )
            await db.commit()
        started.append(session.id)
        return session, None, "normal"

    monkeypatch.setattr(salon_module, "_customer_pool", fake_pool)
    monkeypatch.setattr(salon_module.game_service, "start_session", fake_start_session)
    return started


async def _open(run_name: str = "店") -> tuple[dict[str, Any], dict[str, Any]]:
    run = await salon_service.create_run(run_name)
    visit = next(item for item in run["visits"] if item["status"] == "booked")
    return run, visit


async def _add_scored_turn(isolated_db, session_id: str) -> None:
    """採点まで済んだ施術の手番を 1 件足す。"""
    async with isolated_db.async_factory() as db:
        db.add(
            History(
                id=f"turn-{session_id}",
                session_id=session_id,
                instruction="淡いピンクのドレス",
                image_path="img/turn.png",
                after_description="1girl, pale pink dress",
                feeling_text="鏡の前で、息をのんだ。",
                instruction_type="dress_up",
                request_evaluation_json='{"fit": "good", "satisfaction": 82}',
                created_at=datetime(2026, 11, 1, 12, 0),
            )
        )
        await db.commit()


@pytest.mark.asyncio
async def test_opening_a_visit_sends_no_text_and_asking_sends_one(
    salon, novelai_only, novelai_text_attempts
) -> None:
    run, visit = await _open()

    started = await salon_service.start_visit(run["id"], visit["id"], language="ja")

    # 接客画面を開いただけでは、文章を生成しない
    assert novelai_text_attempts.attempts == 0
    assert started["request"] is None
    assert started["run"]["visits"][0]["status"] == "serving"

    novelai_text_attempts.queue(json.dumps(GENERATED, ensure_ascii=False))
    asked = await salon_service.request_visit(run["id"], visit["id"], language="ja")

    assert novelai_text_attempts.attempts == 1
    assert asked["request"]["wish"] == GENERATED["wish"]
    assert asked["request"]["turns_remaining"] == 3
    assert asked["request"]["questions_remaining"] == 2

    # 依頼があるお客様に聞き直しても、生成しない
    again = await salon_service.request_visit(run["id"], visit["id"], language="ja")
    assert novelai_text_attempts.attempts == 1
    assert again["request"]["wish"] == GENERATED["wish"]


@pytest.mark.asyncio
async def test_failed_request_is_asked_again_in_the_same_session(
    salon, novelai_only, novelai_text_attempts
) -> None:
    run, visit = await _open()
    started = await salon_service.start_visit(run["id"], visit["id"], language="ja")
    novelai_text_attempts.queue("うまく言葉にできません")

    with pytest.raises(SalonError) as failed:
        await salon_service.request_visit(run["id"], visit["id"], language="ja")

    # 修復もやり直しも送らない(どちらも 2 回目の生成になる)
    assert novelai_text_attempts.attempts == 1
    assert failed.value.code == "request_failed"
    # 全年齢の依頼は段階が無い(同じ操作をもう一度試すだけ)
    assert failed.value.next_stage is None

    novelai_text_attempts.reset()
    novelai_text_attempts.queue(json.dumps(GENERATED, ensure_ascii=False))
    asked = await salon_service.request_visit(run["id"], visit["id"], language="ja")

    assert novelai_text_attempts.attempts == 1
    assert asked["request"]["wish"] == GENERATED["wish"]
    # セッションは最初に作った 1 つのまま(失敗のたびに作り直さない)
    assert salon == [started["session_id"]]


@pytest.mark.asyncio
async def test_question_checkout_and_week_close_send_one_text_each(
    salon, isolated_db, novelai_only, novelai_text_attempts
) -> None:
    run, visit = await _open()
    started = await salon_service.start_visit(run["id"], visit["id"], language="ja")
    session_id = started["session_id"]
    novelai_text_attempts.queue(json.dumps(GENERATED, ensure_ascii=False))
    await salon_service.request_visit(run["id"], visit["id"], language="ja")

    # 質問: 答えの 1 回
    novelai_text_attempts.reset()
    novelai_text_attempts.queue("春の花みたいな色が好きなんだ")
    view, _cost = await session_request_service.ask_question(
        session_id, "好きな色は？", language="ja"
    )
    assert novelai_text_attempts.attempts == 1
    assert view["questions"][0]["answer"] == "春の花みたいな色が好きなんだ"

    # 会計: 口コミの 1 回
    await _add_scored_turn(isolated_db, session_id)
    novelai_text_attempts.reset()
    novelai_text_attempts.queue(REVIEW)
    done = await salon_service.checkout_visit(run["id"], visit["id"], language="ja")
    assert novelai_text_attempts.attempts == 1
    assert done["visit"]["review"] == REVIEW

    # 週の締め: 接客中のお客様がいなければ、文章を生成しない
    novelai_text_attempts.reset()
    closed = (await salon_service.close_week(run["id"]))["run"]
    assert novelai_text_attempts.attempts == 0

    # 施術したお客様を残して締めると、その会計の口コミの 1 回だけ
    next_visit = next(item for item in closed["visits"] if item["status"] == "booked")
    restarted = await salon_service.start_visit(
        run["id"], next_visit["id"], language="ja"
    )
    novelai_text_attempts.queue(json.dumps(GENERATED, ensure_ascii=False))
    await salon_service.request_visit(run["id"], next_visit["id"], language="ja")
    await _add_scored_turn(isolated_db, restarted["session_id"])
    novelai_text_attempts.reset()
    novelai_text_attempts.queue(REVIEW)
    await salon_service.close_week(run["id"])
    assert novelai_text_attempts.attempts == 1
