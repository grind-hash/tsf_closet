"""履歴の「本文を待つ手番」(pending_text_json)の保存と、API への出方のテスト。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from gateway.databases.models import User
from gateway.services.session import DatabaseSessionStore
from gateway.services.session_response import build_history_item

PENDING = {
    "kind": "feeling",
    "system_prompt": "system",
    "user_prompt": "user",
    "language": "ja",
    "novelai_text_model": None,
    "max_tokens": 1024,
}


async def _store(isolated_db, tmp_path: Path, monkeypatch) -> tuple:
    module = sys.modules["gateway.services.session"]
    history_images_dir = tmp_path / "history_images"
    history_images_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(module.settings, "history_images_dir", history_images_dir)
    async with isolated_db.async_factory() as db_session:
        db_session.add(User(id="u1"))
        await db_session.commit()
    store = DatabaseSessionStore(history_images_dir=history_images_dir)
    session = await store.create_session(
        image_path="session/start.png", character_id="char-1", user_id="u1"
    )
    return store, session


@pytest.mark.asyncio
async def test_pending_text_is_kept_until_the_text_is_written(
    isolated_db, tmp_path, monkeypatch
) -> None:
    store, session = await _store(isolated_db, tmp_path, monkeypatch)
    waiting = await store.add_history(
        session_id=session.id,
        instruction="赤いドレス",
        image_data=b"PNG",
        feeling_text="",
        pending_text=PENDING,
    )

    loaded = await store.get_history_by_id(waiting.id)
    assert loaded.pending_text == PENDING
    assert loaded.text_pending_kind == "feeling"
    assert (await build_history_item(store, loaded)).text_pending == "feeling"

    done = await store.complete_history_text(waiting.id, feeling_text="鏡を見た。")
    assert done.feeling_text == "鏡を見た。"
    assert done.pending_text is None
    reloaded = await store.get_history_by_id(waiting.id)
    assert reloaded.feeling_text == "鏡を見た。"
    assert (await build_history_item(store, reloaded)).text_pending is None
    assert await store.complete_history_text("missing", feeling_text="x") is None


@pytest.mark.asyncio
async def test_next_turn_drops_the_text_an_older_turn_was_waiting_for(
    isolated_db, tmp_path, monkeypatch
) -> None:
    store, session = await _store(isolated_db, tmp_path, monkeypatch)
    first = await store.add_history(
        session_id=session.id,
        instruction="1 手目",
        image_data=b"PNG",
        pending_text={**PENDING, "kind": "request"},
        request_evaluation={"failed": True, "pending": True},
    )
    assert (await store.get_history_by_id(first.id)).text_pending_kind == "request"

    second = await store.add_history(
        session_id=session.id,
        instruction="2 手目",
        image_data=b"PNG",
        pending_text=PENDING,
    )

    # 本文を待てるのは最新の手番だけ。前の手番は本文なしのまま確定する
    assert (await store.get_history_by_id(first.id)).pending_text is None
    assert (await store.get_history_by_id(second.id)).text_pending_kind == "feeling"
    # 見せなかった手番は、採点なしの手番として手数に数えたまま残る
    assert await store.get_request_evaluations(session.id) == [
        {"failed": True, "pending": True}
    ]


@pytest.mark.asyncio
async def test_writing_the_text_replaces_the_waiting_evaluation(
    isolated_db, tmp_path, monkeypatch
) -> None:
    store, session = await _store(isolated_db, tmp_path, monkeypatch)
    waiting = await store.add_history(
        session_id=session.id,
        instruction="施術",
        image_data=b"PNG",
        pending_text={**PENDING, "kind": "request"},
        request_evaluation={"failed": True, "pending": True},
    )

    await store.complete_history_text(
        waiting.id,
        feeling_text="すてき……",
        request_evaluation={"satisfaction": 80, "fit": "good"},
    )

    assert await store.get_request_evaluations(session.id) == [
        {"satisfaction": 80, "fit": "good"}
    ]
