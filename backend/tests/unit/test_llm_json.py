"""services/llm_json.py: フェンス除去・JSON 抽出・検証と修復ループ・引用符の補い。"""

from __future__ import annotations

import json

import pytest
from pydantic import BaseModel, Field, ValidationError

from gateway.services.llm_json import (
    StructuredOutputError,
    extract_json_object,
    generate_validated,
    quote_bare_string_values,
    salvage_json_objects,
    strip_code_fence,
    validate_model_json,
)


class _Out(BaseModel):
    title: str = Field(max_length=10)
    count: int = 0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('```json\n{"a": 1}\n```', '{"a": 1}'),
        ('```\n{"a": 1}\n```', '{"a": 1}'),
        ('{"a": 1}', '{"a": 1}'),
        ('  {"a": 1}  ', '{"a": 1}'),
        ('```json\n{"a": 1}```', '{"a": 1}'),
        ('```json\n{"a": 1}\n```\n```', '{"a": 1}'),
        ('{"a": 1}\n```', '{"a": 1}'),
        ("", ""),
        (None, ""),
        ("「そのまま」", "「そのまま」"),
    ],
)
def test_strip_code_fence(raw, expected) -> None:
    assert strip_code_fence(raw) == expected


def test_extract_json_object_ignores_surrounding_prose() -> None:
    assert extract_json_object(
        'Here you go:\n```json\n{"a": {"b": 1}}\n```\nDone.'
    ) == ('{"a": {"b": 1}}')
    assert extract_json_object("no braces here") == "no braces here"
    assert extract_json_object("} {") == "} {"


def test_validate_model_json_accepts_fenced_and_control_characters() -> None:
    assert validate_model_json(_Out, '```json\n{"title": "ok"}\n```').title == "ok"
    # 文字列内の生の改行は厳密パースでは不正だが、strict=False で救済する
    assert validate_model_json(_Out, '{"title": "a\nb"}').title == "a\nb"
    with pytest.raises(ValidationError):
        validate_model_json(_Out, '{"title": "this title is far too long"}')
    with pytest.raises(ValidationError):
        validate_model_json(_Out, "not json at all")


async def test_generate_validated_returns_first_valid_output() -> None:
    calls: list[tuple[str, str]] = []

    async def generate(system: str, user: str) -> str:
        calls.append((system, user))
        return '{"title": "fine"}'

    result = await generate_validated(
        _Out, generate=generate, system_prompt="SYS", user_prompt="USER"
    )
    assert result.title == "fine"
    assert calls == [("SYS", "USER")]


async def test_generate_validated_repairs_once_with_errors_and_source() -> None:
    calls: list[tuple[str, str]] = []
    outputs = iter(['{"title": "this title is far too long"}', '{"title": "short"}'])

    async def generate(system: str, user: str) -> str:
        calls.append((system, user))
        return next(outputs)

    result = await generate_validated(
        _Out,
        generate=generate,
        system_prompt="SYS",
        user_prompt="USER",
        repair_system_prompt="REPAIR-SYS",
    )
    assert result.title == "short"
    assert len(calls) == 2
    assert calls[1][0] == "REPAIR-SYS"
    assert "Fix these validation errors" in calls[1][1]
    assert "this title is far too long" in calls[1][1]


async def test_generate_validated_raises_after_second_failure() -> None:
    async def generate(system: str, user: str) -> str:
        return '{"title": "this title is far too long"}'

    with pytest.raises(StructuredOutputError) as info:
        await generate_validated(
            _Out,
            generate=generate,
            system_prompt="SYS",
            user_prompt="USER",
            repair_prompt=lambda err, raw: f"custom:{raw}",
        )
    assert info.value.model_name == "_Out"
    assert info.value.raw == info.value.repaired
    assert isinstance(info.value.first_error, ValidationError)
    assert isinstance(info.value.second_error, ValidationError)


class _Line(BaseModel):
    speaker: str
    text: str


class _Event(BaseModel):
    title: str
    narration: str = Field(min_length=5)
    lines: list[_Line] = Field(min_length=1)
    bgm: str | None = None


# 実モデルの出力で見つかった形。"narration" の値の前後の引用符が両方とも抜けている
_BARE_NARRATION = (
    '{"title": "庭先の午後", "narration":午後の庭で水やりをしていた。'
    '風が裾を揺らす。,"lines":[{"speaker":"サクラ","text":"いい天気だね"}],'
    '"bgm":"daily"}'
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (_BARE_NARRATION, None),
        # 数字で始まる文(先頭だけが数値として読まれる)
        ('{"a":3人は庭で話した。,"b":1}', {"a": "3人は庭で話した。", "b": 1}),
        # オブジェクトの最後の項目と、配列の中のオブジェクト
        (
            '{"l":[{"s":"A","t":こんにちは},{"s":"B","t":"やあ"}]}',
            {"l": [{"s": "A", "t": "こんにちは"}, {"s": "B", "t": "やあ"}]},
        ),
        # 1 つの出力に 2 か所
        ('{"a":庭で。,"b":昼。\n}', {"a": "庭で。", "b": "昼。"}),
        # 引用符の代わりの鉤括弧は外す。文の途中の鉤括弧は残す
        ('{"a":「こんにちは」,"b":1}', {"a": "こんにちは", "b": 1}),
        (
            '{"a":「あ」と言い、「い」,"b":1}',
            {"a": "「あ」と言い、「い」", "b": 1},
        ),
        # 開く引用符だけが抜けた形
        ('{"a":午後の庭。","b":1}', {"a": "午後の庭。", "b": 1}),
        # 文の中の引用符と、すでに書かれたエスケープ
        (
            '{"a":彼は"違う"と言った。,"b":1}',
            {"a": '彼は"違う"と言った。', "b": 1},
        ),
        ('{"a":一行目\\n二行目。,"b":1}', {"a": "一行目\n二行目。", "b": 1}),
    ],
)
def test_quote_bare_string_values_restores_dropped_quotes(raw, expected) -> None:
    data = json.loads(quote_bare_string_values(raw), strict=False)
    if expected is None:
        assert data["narration"] == "午後の庭で水やりをしていた。風が裾を揺らす。"
        assert data["lines"] == [{"speaker": "サクラ", "text": "いい天気だね"}]
        assert data["bgm"] == "daily"
    else:
        assert data == expected


@pytest.mark.parametrize(
    "raw",
    [
        # 正しい JSON
        '{"a": "ok", "b": [1, 2]}',
        # 区切りの抜け。数値の直後の文とは扱わない
        '{"m":{"x":-4 "y":5}}',
        # 文字列ではない値の書き損じ。引用符を補うと別の値になる
        '{"a":True,"b":1}',
        '{"a":None}',
        # 配列の要素、空の値、途中で切れた出力
        '{"a":[x,"y"]}',
        '{"a": }',
        '{"a":"x","b":途中で切れ',
        "JSON ではない返事",
    ],
)
def test_quote_bare_string_values_leaves_other_breakage_alone(raw) -> None:
    assert quote_bare_string_values(raw) == raw


def test_validate_model_json_reads_values_with_dropped_quotes() -> None:
    event = validate_model_json(_Event, f"```json\n{_BARE_NARRATION}\n```")
    assert event.narration == "午後の庭で水やりをしていた。風が裾を揺らす。"
    assert event.lines[0].speaker == "サクラ"
    # 補ったあともスキーマの検証は通す(短すぎる narration は落とす)
    with pytest.raises(ValidationError):
        validate_model_json(
            _Event,
            '{"title":"t","narration":短い,"lines":[{"speaker":"A","text":"x"}]}',
        )


async def test_generate_validated_does_not_ask_for_a_repair_for_dropped_quotes() -> (
    None
):
    calls: list[tuple[str, str]] = []

    async def generate(system: str, user: str) -> str:
        calls.append((system, user))
        return _BARE_NARRATION

    result = await generate_validated(
        _Event, generate=generate, system_prompt="SYS", user_prompt="USER"
    )
    assert result.title == "庭先の午後"
    # 引用符を補えば読めるので、2 回目の生成(修復の依頼)は起きない
    assert len(calls) == 1


def test_salvage_json_objects_keeps_elements_after_a_dropped_quote() -> None:
    raw = (
        '{"events":[{"title":"朝","narration":朝の庭で。,"lines":[]},'
        '{"title":"昼","narration":"昼の広場で。","lines":[]},'
        '{"title":"夜","narration":"夜の'
    )
    items = salvage_json_objects(raw, "events")
    # 引用符の抜けた要素も、その後ろの要素も読める(途中で切れた最後の要素は捨てる)
    assert [item["title"] for item in items] == ["朝", "昼"]
    assert items[0]["narration"] == "朝の庭で。"
