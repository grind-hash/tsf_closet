"""本文の生成の失敗の理由が、各モードの画面へ届くこと。

- 通常プレイ: 本文は定型文に置き換え、理由は text_error で知らせる
- 会話: 定型の返事の error に理由を添える
- TSFシナリオ: 本文のストリームの失敗を AdventureError にする
- AI箱庭: 指示した出来事の失敗は、提供元の理由があればそれを出す
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from gateway.services import hakoniwa_generation as gen
from gateway.services import hakoniwa_logic as logic
from gateway.services import nanogpt_client
from gateway.services.adventure_service import AdventureError
from gateway.services.game_service import GameService, _ParallelTurnResult
from gateway.services.hakoniwa_errors import HakoniwaError
from gateway.services.llm_service import (
    LLMServiceError,
    LLMTextFilteredError,
    _nanogpt_llm_error,
    collect_text_failures,
    note_text_failure,
)
from tests.unit.test_adventure_single_call import (
    _mission_state,
    _play_turn,
    _run,
    _service,
)

QUOTA = nanogpt_client.failure_message(
    nanogpt_client.NanoGPTError("quota_text", "weekly limit")
)


def _quota_error() -> LLMServiceError:
    return _nanogpt_llm_error(nanogpt_client.NanoGPTError("quota_text", "weekly limit"))


# --- 失敗の印 ---


def test_nanogpt_errors_carry_a_user_message_and_whether_to_retry() -> None:
    quota = _quota_error()
    assert quota.user_message == QUOTA
    assert quota.retryable is False

    timeout = _nanogpt_llm_error(nanogpt_client.NanoGPTError("timeout", "slow"))
    assert timeout.user_message and timeout.user_message.startswith("NanoGPT の応答")
    assert timeout.retryable is True

    filtered = _nanogpt_llm_error(
        nanogpt_client.NanoGPTError("text_filtered", "stopped")
    )
    assert isinstance(filtered, LLMTextFilteredError)
    assert filtered.user_message

    # 本文が 1 字も届かなかった(考えるだけで出力の上限に達したモデルなど)
    empty = _nanogpt_llm_error(nanogpt_client.NanoGPTError("empty", "no content"))
    assert empty.user_message
    assert "本文を返しませんでした" in empty.user_message
    assert empty.retryable is True


def test_other_errors_have_no_user_message() -> None:
    error = LLMServiceError("NovelAI API error: 500")
    assert error.user_message is None
    assert error.retryable is True


def test_notes_are_kept_only_inside_the_collector() -> None:
    # 集める場所の外では何もしない
    note_text_failure(_quota_error())
    with collect_text_failures() as notices:
        note_text_failure(_quota_error())
        note_text_failure(_quota_error())
        note_text_failure(LLMServiceError("raw provider error"))
    assert notices == [QUOTA]


# --- 通常プレイ ---


async def _no_image() -> tuple[bytes, float | None, int | None]:
    return b"png", None, 1


async def _events(
    make_text_stream, *, text_fallback: str | None
) -> list[tuple[str, dict]]:
    service = GameService()
    result = _ParallelTurnResult()
    return [
        (event.type, event.data)
        async for event in service._stream_parallel_turn(
            make_text_stream,
            _no_image,
            result,
            text_fallback=text_fallback,
            log_label="test",
        )
    ]


@pytest.mark.asyncio
async def test_feeling_failure_sends_the_reason_after_the_fallback_text(
    monkeypatch,
) -> None:
    async def failing_stream(*_args, **_kwargs) -> AsyncIterator[str]:
        raise _quota_error()
        yield ""

    monkeypatch.setattr(
        "gateway.services.game_service.llm_service.generate_feeling_stream",
        failing_stream,
    )
    service = GameService()

    events = await _events(
        lambda: service._stream_feeling(
            system_prompt="sys", user_prompt="usr", language="ja"
        ),
        text_fallback=None,
    )

    assert events == [
        ("text", {"chunk": "(心境生成に失敗しました)"}),
        ("text_error", {"message": QUOTA}),
    ]


@pytest.mark.asyncio
async def test_action_failure_sends_the_reason() -> None:
    async def failing_stream() -> AsyncIterator[str]:
        raise _quota_error()
        yield ""

    events = await _events(
        failing_stream, text_fallback="(行動テキスト生成に失敗しました)"
    )

    assert events == [
        ("text", {"chunk": "(行動テキスト生成に失敗しました)"}),
        ("text_error", {"message": QUOTA}),
    ]


@pytest.mark.asyncio
async def test_failure_without_a_user_message_sends_no_reason() -> None:
    async def failing_stream() -> AsyncIterator[str]:
        raise LLMServiceError("NovelAI API error: 500")
        yield ""

    events = await _events(
        failing_stream, text_fallback="(行動テキスト生成に失敗しました)"
    )

    assert [event_type for event_type, _ in events] == ["text"]


# --- TSFシナリオ ---


@pytest.mark.asyncio
async def test_adventure_narrative_failure_becomes_an_error(
    monkeypatch, tmp_path, novelai_only
) -> None:
    async def failing_stream(*_args, **_kwargs) -> AsyncIterator[str]:
        raise _quota_error()
        yield ""

    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_feeling_stream",
        failing_stream,
    )
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)

    with pytest.raises(AdventureError) as error:
        await _play_turn(service)

    assert error.value.code == "narrative_failed"
    assert str(error.value) == QUOTA


@pytest.mark.asyncio
async def test_adventure_narrative_failure_without_a_reason_uses_a_plain_message(
    monkeypatch, tmp_path, novelai_only
) -> None:
    async def failing_stream(*_args, **_kwargs) -> AsyncIterator[str]:
        raise LLMServiceError("NovelAI API error: 500")
        yield ""

    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_feeling_stream",
        failing_stream,
    )
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)

    with pytest.raises(AdventureError) as error:
        await _play_turn(service)

    assert str(error.value) == "本文を生成できませんでした。もう一度お試しください。"


# --- AI箱庭 ---


def _hakoniwa_group():
    state = logic.new_world_state(
        [logic.preset_resident(pid) for pid in ("aoi", "tamako")]
    )
    return state, (logic.find_resident(state, "aoi"),)


@pytest.mark.asyncio
async def test_directed_event_stops_at_a_quota_failure(monkeypatch) -> None:
    calls: list[str] = []

    async def fake(system, user, *, novelai_model, max_tokens=1400):
        calls.append(user)
        raise _quota_error()

    monkeypatch.setattr(gen, "_generate_text", fake)
    state, group = _hakoniwa_group()

    with pytest.raises(HakoniwaError) as error:
        await gen.generate_directed_event(
            state,
            group,
            "二人で散歩する",
            "ja",
            novelai_model=None,
            nsfw=False,
            area_id="living",
        )

    assert error.value.code == "event_generation_failed"
    assert str(error.value) == QUOTA
    # 枠切れはやり直しても変わらないので 1 回で止める
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_directed_event_keeps_the_instruction_hint_for_bad_output(
    monkeypatch,
) -> None:
    async def fake(system, user, *, novelai_model, max_tokens=1400):
        return "{}"

    monkeypatch.setattr(gen, "_generate_text", fake)
    state, group = _hakoniwa_group()

    with pytest.raises(HakoniwaError) as error:
        await gen.generate_directed_event(
            state,
            group,
            "二人で散歩する",
            "ja",
            novelai_model=None,
            nsfw=False,
            area_id="living",
        )

    assert "指示の文を変えて" in str(error.value)
