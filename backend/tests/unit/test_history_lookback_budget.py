"""履歴遡及の文字数の上限・重複の除去・指示ではない行の除外のテスト。"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from gateway.consts.history_lookback import (
    HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS,
    HISTORY_LOOKBACK_TIMELINE_MAX_CHARS,
)
from gateway.databases.models import History as HistoryORM
from gateway.databases.models import Session as SessionORM
from gateway.databases.models import User
from gateway.services.conversation import build_conversation_prompt
from gateway.services.history_context import (
    build_conversation_lookback_texts,
    build_history_context,
    drop_conversation_duplicates,
    fit_recent_lines,
)
from gateway.services.session import DatabaseSessionStore


def _message(role: str, content: str) -> SimpleNamespace:
    return SimpleNamespace(role=role, content=content)


def test_fit_recent_lines_keeps_newest_within_limit() -> None:
    lines = ["a" * 4, "b" * 4, "c" * 4]
    # 新しい 2 行と区切り 1 字で 9 字。3 行目を足すと 14 字で超える
    assert fit_recent_lines(lines, 10) == ["b" * 4, "c" * 4]


def test_fit_recent_lines_truncates_single_long_latest_line() -> None:
    kept = fit_recent_lines(["old", "x" * 50], 10)
    assert kept == ["x" * 9 + "…"]


def test_fit_recent_lines_returns_all_when_short() -> None:
    assert fit_recent_lines(["a", "b"], 100) == ["a", "b"]
    assert fit_recent_lines([], 100) == []


def test_drop_conversation_duplicates_only_drops_shown_conversation() -> None:
    timeline = [
        ("conversation", "こんにちは"),
        ("dress_up", "こんにちは"),
        ("conversation", "古い発言"),
    ]
    assert drop_conversation_duplicates(timeline, ["こんにちは"]) == [
        ("dress_up", "こんにちは"),
        ("conversation", "古い発言"),
    ]


def test_conversation_lookback_does_not_repeat_shown_messages() -> None:
    history = [
        _message("user", "最初の発言"),
        _message("assistant", "最初の返事"),
        _message("user", "次の発言"),
        _message("assistant", "次の返事"),
    ]
    timeline = [
        ("dress_up", "メイド服を着せる"),
        ("conversation", "最初の発言"),
        ("conversation", "次の発言"),
    ]
    conversation_text, timeline_text = build_conversation_lookback_texts(
        history,
        timeline,
        character_name="サクラ",
        conversation_count=4,
        timeline_count=10,
    )
    assert conversation_text.splitlines() == [
        "ユーザー: 最初の発言",
        "サクラ: 最初の返事",
        "ユーザー: 次の発言",
        "サクラ: 次の返事",
    ]
    assert timeline_text == "- [着替] メイド服を着せる"


def test_conversation_lookback_keeps_messages_dropped_by_the_cap() -> None:
    long_reply = "長" * (HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS - 10)
    history = [
        _message("user", "古い発言"),
        _message("assistant", long_reply),
    ]
    timeline = [("conversation", "古い発言")]
    conversation_text, timeline_text = build_conversation_lookback_texts(
        history,
        timeline,
        character_name="サクラ",
        conversation_count=2,
        timeline_count=10,
    )
    # 会話の欄から落ちた古い発言は、経緯の欄に残す
    assert "古い発言" not in conversation_text
    assert timeline_text == "- [会話] 古い発言"
    assert len(conversation_text) <= HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS


def test_conversation_prompt_counts_timeline_after_removing_duplicates() -> None:
    history = [_message("user", f"発言{i}") for i in range(3)]
    timeline = [("dress_up", f"着替{i}") for i in range(5)] + [
        ("conversation", f"発言{i}") for i in range(3)
    ]
    _, user_prompt = build_conversation_prompt(
        message="いまの発言",
        conversation_history=history,
        stats=SimpleNamespace(
            bloom=0, shame=0, mental_state="normal", adaptation=0, affection=0
        ),
        current_outfit_desc="",
        character_name="サクラ",
        pronoun="僕",
        session_timeline=timeline,
        lookback_count=5,
    )
    # 経緯は 5 × 1.6 = 8 件まで。重複を除いた着替 5 件が全部載り、会話は重ねない
    for i in range(5):
        assert f"- [着替] 着替{i}" in user_prompt
    assert "- [会話]" not in user_prompt


def test_build_history_context_is_capped_by_characters() -> None:
    entries = [("dress_up", f"指示{i:02d} " + "あ" * 1000) for i in range(10)]
    context = build_history_context(entries)
    lines = [line for line in context.splitlines() if line.startswith("- [")]
    assert lines[-1].startswith("- [着替] 指示09")
    assert sum(len(line) + 1 for line in lines) - 1 <= (
        HISTORY_LOOKBACK_TIMELINE_MAX_CHARS
    )
    assert "指示00" not in context


@pytest.mark.asyncio
async def test_recent_instructions_can_skip_placeholder_rows(
    isolated_db, tmp_path: Path
) -> None:
    factory = isolated_db.async_factory
    start = datetime(2026, 1, 1, 12, 0, 0)
    rows = [
        ("初期状態", None),
        ("メイド服を着せる", "dress_up"),
        ("🎨 画質改善", None),
        ("散歩に出かける", "action"),
        ("🎨 画質改善", None),
    ]
    async with factory() as db_session:
        db_session.add(User(id="placeholder-user"))
        db_session.add(
            SessionORM(
                id="placeholder-session",
                user_id="placeholder-user",
                current_image_path="images/current.png",
            )
        )
        await db_session.flush()
        db_session.add_all(
            [
                HistoryORM(
                    id=f"history-{index}",
                    session_id="placeholder-session",
                    instruction=instruction,
                    instruction_type=instruction_type,
                    image_path=f"images/{index}.png",
                    created_at=start + timedelta(minutes=index),
                )
                for index, (instruction, instruction_type) in enumerate(rows)
            ]
        )
        await db_session.commit()

    store = DatabaseSessionStore(history_images_dir=tmp_path / "history-images")
    skipped = await store.get_recent_instructions(
        "placeholder-session", limit=2, exclude_placeholders=True
    )
    kept = await store.get_recent_instructions("placeholder-session", limit=2)

    assert skipped == [("dress_up", "メイド服を着せる"), ("action", "散歩に出かける")]
    # 既定では従来どおり(指示の提案などはこちらを使う)
    assert kept == [("action", "散歩に出かける"), ("unknown", "🎨 画質改善")]
