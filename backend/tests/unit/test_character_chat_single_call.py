"""キャラチャット: NovelAI だけの構成では、1 回の操作で作る文章を 1 回にする。

判定 LLM・着替えのタグづくり・要約も NovelAI へ向かう構成(novelai_only)で、発言・
「新しい姿を描く」・「ここまでの会話を覚えてもらう」のそれぞれが NovelAI へ送る文章の
生成を 1 回以下にとどめることを、送信の回数(novelai_text_attempts)で確かめる。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from PIL import Image

import gateway.services.adventure_service  # noqa: F401
from gateway.consts.character_chat import SUMMARY_EVERY
from gateway.databases.models import CharacterChatMessage, CharacterChatThread
from gateway.services import aux_text_routing, providers
from gateway.services import character_chat_service as module
from gateway.services.character_chat_play_proposal import PlayCatalogEntry
from gateway.services.character_chat_service import (
    CharacterChatError,
    CharacterChatService,
    _HeaderBuffer,
    _reply_history,
)
from gateway.services.llm_json import SECTION_MARKER

_TAGS = json.dumps(
    {
        "identity_tags": "1girl, solo, silver hair, green eyes",
        "clothing_tags": "maid dress, white apron",
        "description": "メイド服の姿",
    },
    ensure_ascii=False,
)
_PROPOSAL = json.dumps(
    {
        "title": "文化祭のメイド喫茶",
        "reason": "着せ替えのプレイが多いので",
        "character_ref": "template:char1",
        "self_mode": False,
        "instruction_type": "dress_up",
        "instruction": "メイド服に着替える",
    },
    ensure_ascii=False,
)


def _png() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (32, 48), "blue").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def service(
    isolated_db, novelai_only, tmp_path: Path, monkeypatch
) -> CharacterChatService:
    svc = CharacterChatService()
    svc._images_dir = tmp_path / "character_chat_images"
    bundled = tmp_path / "bundled"
    bundled.mkdir()
    monkeypatch.setattr(module, "base_portrait_dir", lambda: bundled)
    monkeypatch.setattr(
        module.settings_service, "get_memory_text", AsyncMock(return_value=None)
    )
    return svc


async def _collect(generator) -> list[dict]:
    return [event async for event in generator]


def _phases(events: list[dict]) -> list[str]:
    return [e["data"]["phase"] for e in events if e["event"] == "status"]


def _streamed(events: list[dict]) -> str:
    return "".join(e["data"]["chunk"] for e in events if e["event"] == "chat_chunk")


def _done(events: list[dict]) -> dict:
    return next(e for e in events if e["event"] == "chat_done")["data"]


async def _appearance(service: CharacterChatService, thread_id: str) -> dict:
    """保存してある appearance_json(API に出さない項目も含む)。"""
    async with module.async_session_factory() as db:
        thread = await db.get(CharacterChatThread, thread_id)
        return json.loads(thread.appearance_json or "{}")


def _patch_catalog(monkeypatch, *, empty: bool = False) -> None:
    catalog = (
        {}
        if empty
        else {
            "template:char1": PlayCatalogEntry(
                ref="template:char1",
                source="template",
                id="char1",
                name="カナタ",
                gender="man",
                personality="",
                description="",
            )
        }
    )
    monkeypatch.setattr(module, "build_play_catalog", AsyncMock(return_value=catalog))
    monkeypatch.setattr(
        module.settings_service, "get_self_profile", AsyncMock(return_value=None)
    )


async def test_a_message_sends_one_text_generation(
    service: CharacterChatService, novelai_text_attempts
) -> None:
    fake = novelai_text_attempts
    fake.queue("[change=no]\nこんにちは。今日は何をしましょうか。")
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(thread_id=thread["id"], content="こんにちは")
    )

    assert fake.attempts == 1
    # 判定 LLM も要約も呼ばない
    assert _phases(events) == ["reply"]
    assert _streamed(events) == "こんにちは。今日は何をしましょうか。"
    done = _done(events)
    assert (
        done["character_message"]["content"] == "こんにちは。今日は何をしましょうか。"
    )
    assert done["character_message"]["meta"]["appearance_request"] is None
    assert done["thread"]["summary_due"] is False
    assert "appearance_updated" not in [e["event"] for e in events]
    # 返答の生成に、着替えの印を書かせている
    system, user = fake.prompts[0]
    assert "[change=<yes|no>]" in system
    assert user == "こんにちは"


async def test_change_request_is_queued_then_turned_into_tags_when_drawn(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    portrait = AsyncMock(return_value=_png())
    monkeypatch.setattr(module, "generate_portrait_bytes", portrait)
    thread = await service.get_or_create_base_thread()
    before = (await service.get_thread(thread["id"]))["appearance"]

    # 1 回目の操作: 発言。着替えの依頼は貯めるだけで、タグは作らない
    fake.queue("[change=yes]\nいいですよ。メイド服に着替えますね。")
    events = await _collect(
        service.stream_message(thread_id=thread["id"], content="メイド服に着替えて")
    )
    assert fake.attempts == 1
    portrait.assert_not_awaited()
    updated = next(e for e in events if e["event"] == "appearance_updated")["data"]
    assert updated["reason"] == "change_requested"
    assert updated["appearance"]["portrait_pending"] is True
    assert updated["appearance"]["clothing_tags"] == before["clothing_tags"]
    # 画面は依頼の文面を「まだ描いていない姿」として見せる
    assert updated["appearance"]["pending_change_request"] == "メイド服に着替えて"
    assert _done(events)["character_message"]["meta"]["appearance_request"] == (
        "メイド服に着替えて"
    )
    stored = await _appearance(service, thread["id"])
    assert stored["pending_change_request"] == "メイド服に着替えて"
    # 返答の本文も、キャラが口にした新しい姿の説明として残す
    assert stored["pending_change_reply"] == "いいですよ。メイド服に着替えますね。"

    # 2 回目の操作: 次の発言。依頼の姿として話し、履歴の返答にも印を付け直す
    fake.reset()
    fake.queue("[change=no]\nどうでしょう、似合っていますか。")
    await _collect(service.stream_message(thread_id=thread["id"], content="いいね"))
    assert fake.attempts == 1
    system, _ = fake.prompts[0]
    assert "[着替えた後の姿]\n相手の依頼: メイド服に着替えて" in system
    history = [
        message["content"]
        for message in fake.requests[0]["messages"]
        if message["role"] == "assistant"
    ]
    assert history == ["[change=yes]\nいいですよ。メイド服に着替えますね。"]

    # 3 回目の操作: 「新しい姿を描く」。ここで文章 1 回(タグづくり)と画像 1 枚
    fake.reset()
    fake.queue(_TAGS)
    drawn = await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert fake.attempts == 1
    portrait.assert_awaited_once()
    assert _phases(drawn) == ["tags", "portrait"]
    # タグづくりには、依頼に加えてキャラが口にした説明も添える
    tag_system, tag_user = fake.prompts[0]
    assert "character_description is what the character said" in tag_system
    tag_input = json.loads(tag_user)
    assert tag_input["request"] == "メイド服に着替えて"
    assert tag_input["character_description"] == (
        "いいですよ。メイド服に着替えますね。"
    )
    # 描く前に、作った外見タグを画面へ伝える(画像が失敗してもタグは見える)
    tagged = next(e for e in drawn if e["event"] == "appearance_updated")["data"]
    assert tagged["reason"] == "manual_draw"
    assert tagged["appearance"]["clothing_tags"] == "maid dress, white apron"
    assert tagged["appearance"]["pending_change_request"] == ""
    assert "maid dress, white apron" in portrait.await_args.kwargs["tags"]
    after = await _appearance(service, thread["id"])
    assert after["clothing_tags"] == "maid dress, white apron"
    assert "pending_change_request" not in after
    assert "pending_change_reply" not in after
    assert not after.get("portrait_pending")

    # 4 回目の操作: もう一度描く。依頼は写し終えているので文章は作らない
    fake.reset()
    await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert fake.attempts == 0
    assert portrait.await_count == 2


async def test_tags_are_kept_when_the_image_fails_so_the_next_press_only_draws(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    portrait = AsyncMock(side_effect=RuntimeError("image api down"))
    monkeypatch.setattr(module, "generate_portrait_bytes", portrait)
    thread = await service.get_or_create_base_thread()
    fake.queue("[change=yes]\n着替えますね。")
    await _collect(
        service.stream_message(thread_id=thread["id"], content="メイド服に着替えて")
    )

    fake.reset()
    fake.queue(_TAGS)
    with pytest.raises(CharacterChatError):
        await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert fake.attempts == 1
    stored = await _appearance(service, thread["id"])
    assert stored["clothing_tags"] == "maid dress, white apron"
    assert "pending_change_request" not in stored
    assert stored["portrait_pending"] is True

    fake.reset()
    portrait.side_effect = None
    portrait.return_value = _png()
    await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert fake.attempts == 0


async def test_japanese_tag_parts_are_dropped_without_a_second_generation(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    monkeypatch.setattr(
        module, "generate_portrait_bytes", AsyncMock(return_value=_png())
    )
    thread = await service.get_or_create_base_thread()
    fake.queue("[change=yes]\n着替えますね。")
    await _collect(
        service.stream_message(thread_id=thread["id"], content="メイド服に着替えて")
    )

    fake.reset()
    fake.queue(
        json.dumps(
            {
                "identity_tags": "1girl, solo, silver hair",
                "clothing_tags": "maid dress, メイドカチューシャ",
                "description": "メイド服の姿",
            },
            ensure_ascii=False,
        )
    )
    await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert fake.attempts == 1
    assert (await _appearance(service, thread["id"]))["clothing_tags"] == "maid dress"


async def test_tags_that_are_all_japanese_are_refused_and_the_request_is_kept(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    portrait = AsyncMock(return_value=_png())
    monkeypatch.setattr(module, "generate_portrait_bytes", portrait)
    thread = await service.get_or_create_base_thread()
    fake.queue("[change=yes]\n着替えますね。")
    await _collect(
        service.stream_message(thread_id=thread["id"], content="メイド服に着替えて")
    )

    fake.reset()
    fake.queue(
        json.dumps(
            {"identity_tags": "1girl", "clothing_tags": "メイド服", "description": ""},
            ensure_ascii=False,
        )
    )
    with pytest.raises(CharacterChatError) as raised:
        await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert raised.value.code == "appearance_tags_not_english"
    assert fake.attempts == 1
    portrait.assert_not_awaited()
    # 依頼は残るので、押し直せばもう一度試せる
    stored = await _appearance(service, thread["id"])
    assert stored["pending_change_request"] == "メイド服に着替えて"


async def test_unreadable_tags_are_reported_without_a_repair_generation(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    monkeypatch.setattr(
        module, "generate_portrait_bytes", AsyncMock(return_value=_png())
    )
    thread = await service.get_or_create_base_thread()
    fake.queue("[change=yes]\n着替えますね。")
    await _collect(
        service.stream_message(thread_id=thread["id"], content="メイド服に着替えて")
    )

    fake.reset()
    fake.queue("タグを作れませんでした")
    with pytest.raises(CharacterChatError) as raised:
        await _collect(service.stream_portrait_regeneration(thread["id"]))
    assert raised.value.code == "appearance_change_failed"
    assert fake.attempts == 1


async def test_play_proposal_button_makes_one_generation_with_the_card(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    fake.chunk_size = 5
    _patch_catalog(monkeypatch)
    fake.queue(
        "[change=no]\nカナタさんにメイド服を着せてみませんか。\n"
        f"{SECTION_MARKER}\n{_PROPOSAL}"
    )
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(
            thread_id=thread["id"],
            content="おすすめのプレイを教えて",
            request_play_proposal=True,
        )
    )

    assert fake.attempts == 1
    assert _phases(events) == ["propose", "reply"]
    # 画面へ流した分にも保存した返答にも、区切りと JSON を混ぜない
    assert _streamed(events) == "カナタさんにメイド服を着せてみませんか。\n"
    message = _done(events)["character_message"]
    assert message["content"] == "カナタさんにメイド服を着せてみませんか。"
    card = message["meta"]["play_proposal"]
    assert card["title"] == "文化祭のメイド喫茶"
    assert card["character"]["name"] == "カナタ"
    assert card["first_instruction"]["text"] == "メイド服に着替える"
    system, _ = fake.prompts[0]
    assert "[Recommended play: materials]" in system
    assert "template:char1" in system
    # 出力の形の指示は、「JSON は禁止」と書いた会話のルールより後ろに置く
    assert system.index("会話のルール") < system.index(
        "[Recommended play: output format"
    )


async def test_play_proposal_with_broken_data_still_replies_without_card(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    _patch_catalog(monkeypatch)
    fake.queue(
        "[change=no]\nカナタさんと遊んでみませんか。\n"
        f'{SECTION_MARKER}\n{{"title": "途中で切れた'
    )
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(
            thread_id=thread["id"],
            content="おすすめのプレイを教えて",
            request_play_proposal=True,
        )
    )

    assert fake.attempts == 1
    message = _done(events)["character_message"]
    assert message["content"] == "カナタさんと遊んでみませんか。"
    assert "play_proposal" not in message["meta"]


async def test_play_proposal_naming_an_unknown_character_shows_no_card(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    _patch_catalog(monkeypatch)
    unknown = json.loads(_PROPOSAL) | {"character_ref": "template:nobody"}
    fake.queue(
        "[change=no]\n遊んでみませんか。\n"
        f"{SECTION_MARKER}\n{json.dumps(unknown, ensure_ascii=False)}"
    )
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(
            thread_id=thread["id"],
            content="おすすめのプレイを教えて",
            request_play_proposal=True,
        )
    )

    assert fake.attempts == 1
    assert "play_proposal" not in _done(events)["character_message"]["meta"]


async def test_play_proposal_without_characters_is_one_plain_reply(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    _patch_catalog(monkeypatch, empty=True)
    fake.queue("[change=no]\nごめんなさい、いまは提案を用意できませんでした。")
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(
            thread_id=thread["id"],
            content="おすすめのプレイを教えて",
            request_play_proposal=True,
        )
    )

    assert fake.attempts == 1
    system, _ = fake.prompts[0]
    assert "[おすすめのプレイ]" in system
    assert "[Recommended play: output format" not in system
    assert "play_proposal" not in _done(events)["character_message"]["meta"]


async def test_summary_waits_for_the_button(
    service: CharacterChatService, novelai_text_attempts
) -> None:
    fake = novelai_text_attempts
    thread = await service.get_or_create_base_thread()
    exchanges = SUMMARY_EVERY // 2

    due: list[bool] = []
    for index in range(exchanges):
        fake.reset()
        fake.queue(f"[change=no]\n返事 {index}")
        events = await _collect(
            service.stream_message(thread_id=thread["id"], content=f"発言 {index}")
        )
        # 要約がたまっても、発言の中では作らない
        assert fake.attempts == 1
        assert "memory" not in _phases(events)
        due.append(_done(events)["thread"]["summary_due"])
    assert due == [False] * (exchanges - 1) + [True]
    assert (await service.get_thread(thread["id"]))["summary_due"] is True

    fake.reset()
    fake.queue("これまでの話題: あいさつ")
    result = await service.summarize_thread(thread["id"])
    assert fake.attempts == 1
    assert result["updated"] is True
    assert result["summary_text"] == "これまでの話題: あいさつ"
    assert result["summary_due"] is False
    detail = await service.get_thread(thread["id"])
    assert detail["summary_due"] is False
    assert detail["summary_text"] == "これまでの話題: あいさつ"

    # 要約する発言が無ければ、押しても生成しない
    fake.reset()
    again = await service.summarize_thread(thread["id"])
    assert fake.attempts == 0
    assert again["updated"] is False


async def test_one_press_summarizes_a_bounded_number_of_messages(
    service: CharacterChatService, novelai_text_attempts
) -> None:
    fake = novelai_text_attempts
    thread = await service.get_or_create_base_thread()
    # 長く押さなかった会話: 1 回に取り込む数(自動の要約 2 回ぶん)より 1 回ぶん多い
    per_press = SUMMARY_EVERY * 2
    total = per_press + SUMMARY_EVERY
    start = datetime(2026, 1, 1)
    async with module.async_session_factory() as db:
        for index in range(total):
            db.add(
                CharacterChatMessage(
                    id=f"m{index:03d}",
                    thread_id=thread["id"],
                    role="user" if index % 2 == 0 else "character",
                    content=f"発言その{index:03d}",
                    created_at=start + timedelta(minutes=index),
                )
            )
        await db.commit()

    fake.queue("前半の要約")
    first = await service.summarize_thread(thread["id"])
    assert fake.attempts == 1
    _, user_prompt = fake.prompts[0]
    assert "発言その000" in user_prompt
    assert f"発言その{per_press - 1:03d}" in user_prompt
    assert f"発言その{per_press:03d}" not in user_prompt
    # 残りがあるあいだは、ボタンを出したままにする
    assert first["summary_due"] is True

    fake.reset()
    fake.queue("全体の要約")
    second = await service.summarize_thread(thread["id"])
    assert fake.attempts == 1
    _, user_prompt = fake.prompts[0]
    assert "前半の要約" in user_prompt
    assert f"発言その{per_press:03d}" in user_prompt
    assert f"発言その{per_press - 1:03d}" not in user_prompt
    assert second["summary_due"] is False
    assert second["summary_text"] == "全体の要約"


async def test_web_search_is_left_out_but_weather_stays(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    fake = novelai_text_attempts
    fake.queue("[change=no]\n今日は晴れですよ。")
    monkeypatch.setattr(
        module,
        "available_real_world_kinds",
        lambda **_kwargs: frozenset({"web_search", "weather"}),
    )
    seen: dict = {}
    real_rule_plan = module.rule_plan

    def spy(message, **kwargs):
        seen.update(kwargs)
        return real_rule_plan(message, **kwargs)

    monkeypatch.setattr(module, "rule_plan", spy)
    monkeypatch.setattr(
        module,
        "run_lookups",
        AsyncMock(return_value=module.LookupRun(real_world_text="## 天気\n晴れ")),
    )
    thread = await service.get_or_create_base_thread()

    await _collect(
        service.stream_message(
            thread_id=thread["id"],
            content="今日の天気を調べて",
            use_web_search=True,
            use_weather=True,
        )
    )

    assert fake.attempts == 1
    assert seen["real_world_kinds"] == frozenset({"weather"})
    plan = module.run_lookups.await_args.args[0]
    assert [lookup.kind for lookup in plan.lookups] == ["weather"]
    assert "web_search" not in module.run_lookups.await_args.kwargs["allowed_kinds"]


async def test_moving_aux_text_keeps_the_planner_flow(
    service: CharacterChatService, novelai_text_attempts, monkeypatch
) -> None:
    """補助を別のプロバイダーへ移した構成は、いままでの流れ(判定 LLM あり)のまま。"""
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")
    aux_text_routing.set_aux_text_provider("openrouter")
    fake = novelai_text_attempts
    fake.queue("こんにちは。")
    planned: list[str] = []

    async def fake_plan(**kwargs):
        planned.append(kwargs["message"])
        return module.empty_plan()

    monkeypatch.setattr(service, "_plan", fake_plan)
    thread = await service.get_or_create_base_thread()

    events = await _collect(
        service.stream_message(thread_id=thread["id"], content="こんにちは")
    )

    assert planned == ["こんにちは"]
    assert _phases(events) == ["plan", "reply"]
    # NovelAI へ送るのは返答だけで、着替えの印は求めない
    assert fake.attempts == 1
    assert "change=" not in fake.prompts[0][0]


def test_reply_history_restores_the_change_flag() -> None:
    def message(role: str, content: str, meta: dict | None = None):
        return CharacterChatMessage(
            id=content,
            thread_id="t",
            role=role,
            content=content,
            meta_json=json.dumps(meta, ensure_ascii=False) if meta else None,
        )

    messages = [
        message("user", "メイド服に着替えて"),
        message(
            "character",
            "着替えますね。",
            {
                "appearance_request": "メイド服に着替えて",
                "expression": "happy",
                "gesture": "nod",
            },
        ),
        message("user", "いいね"),
        message("character", "ありがとうございます。"),
    ]

    plain = _reply_history(messages, change_flag=True)
    assert [item["content"] for item in plain if item["role"] == "assistant"] == [
        "[change=yes]\n着替えますね。",
        "[change=no]\nありがとうございます。",
    ]
    with_expression = _reply_history(
        messages,
        expressions=("neutral", "happy"),
        gestures=("idle", "nod"),
        change_flag=True,
    )
    assert [
        item["content"] for item in with_expression if item["role"] == "assistant"
    ] == [
        "[expression=happy gesture=nod change=yes]\n着替えますね。",
        "[expression=neutral gesture=idle change=no]\nありがとうございます。",
    ]


@pytest.mark.parametrize("size", [1, 3, 7, 200])
def test_header_buffer_strips_the_header_with_the_change_flag(size: int) -> None:
    text = "[expression=embarrassed gesture=cover_mouth change=yes]\nえっ、いま着替えるの？"
    buffer = _HeaderBuffer(enabled=True)
    out: list[str] = []
    for start in range(0, len(text), size):
        out += buffer.feed(text[start : start + size])
    out += buffer.flush()
    assert "".join(out) == "えっ、いま着替えるの？"
