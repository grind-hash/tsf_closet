"""services/llm_json.py: 1 回の生成に本文と JSON を続けて書かせたときの切り分け。"""

from __future__ import annotations

import json

import pytest
from pydantic import BaseModel, Field

from gateway.services.llm_json import (
    SECTION_MARKER,
    JsonSectionStream,
    StructuredOutputError,
    empty_json_array,
    generate_validated,
    salvage_json_objects,
    split_prose_and_json,
    validate_optional_json,
)
from gateway.services.providers import override_text_limits

_JSON = '{"score": 80, "note": "似合う"}'
_PROSE = "彼女は鏡の前で息をのんだ。\n\n「これが、僕……？」"

# (mode, モデルの出力, 期待する本文, 期待する JSON。None は JSON なし)
_CASES: list[tuple[str, str, str, str | None]] = [
    # --- tail: 本文 → 区切り → JSON
    ("tail", f"{_PROSE}\n{SECTION_MARKER}\n{_JSON}", _PROSE, _JSON),
    # 区切りを本文の行末に続けて書いた
    ("tail", f"{_PROSE}{SECTION_MARKER}{_JSON}", _PROSE, _JSON),
    # 区切りを書かずに JSON を続けた
    ("tail", f"{_PROSE}\n\n{_JSON}", _PROSE, _JSON),
    ("tail", f"{_PROSE}\n  {_JSON}", _PROSE, _JSON),
    # 区切りが書き崩れた
    ("tail", f"{_PROSE}\n<<DATA>>\n{_JSON}", _PROSE, _JSON),
    ("tail", f"{_PROSE}\n<<< data >>>\n{_JSON}", _PROSE, _JSON),
    # JSON をコードフェンスで囲んだ
    ("tail", f"{_PROSE}\n{SECTION_MARKER}\n```json\n{_JSON}\n```", _PROSE, _JSON),
    ("tail", f"{_PROSE}\n```json\n{_JSON}\n```", _PROSE, _JSON),
    # JSON を書かなかった
    ("tail", _PROSE, _PROSE, None),
    ("tail", f"\n\n{_PROSE}\n", _PROSE, None),
    # 本文を書かなかった
    ("tail", f"{SECTION_MARKER}\n{_JSON}", "", _JSON),
    # 順序が逆
    ("tail", f"{_JSON}\n{SECTION_MARKER}\n{_PROSE}", _PROSE, _JSON),
    ("tail", f"```json\n{_JSON}\n```\n{_PROSE}", _PROSE, _JSON),
    # 本文に < や ` で始まる行がある
    (
        "tail",
        f"<3 と書かれた手紙。\n{SECTION_MARKER}\n{_JSON}",
        "<3 と書かれた手紙。",
        _JSON,
    ),
    # --- head: JSON → 区切り → 本文
    ("head", f"{_JSON}\n{SECTION_MARKER}\n{_PROSE}", _PROSE, _JSON),
    ("head", f"{_JSON}{SECTION_MARKER}{_PROSE}", _PROSE, _JSON),
    # 区切りを書かずに本文を続けた
    ("head", f"{_JSON}\n\n{_PROSE}", _PROSE, _JSON),
    # 区切りが書き崩れた
    ("head", f"{_JSON}\n<<DATA>>\n{_PROSE}", _PROSE, _JSON),
    # JSON をコードフェンスで囲んだ
    ("head", f"```json\n{_JSON}\n```\n{SECTION_MARKER}\n{_PROSE}", _PROSE, _JSON),
    ("head", f"```json\n{_JSON}\n```\n\n{_PROSE}", _PROSE, _JSON),
    # JSON を書かなかった
    ("head", _PROSE, _PROSE, None),
    # 本文を書かなかった
    ("head", _JSON, "", _JSON),
    ("head", f"{_JSON}\n{SECTION_MARKER}\n", "", _JSON),
    # 順序が逆
    ("head", f"{_PROSE}\n{SECTION_MARKER}\n{_JSON}", _PROSE, _JSON),
    # 入れ子の JSON
    (
        "head",
        '{"a": {"b": [1, {"c": "}"}]}}\n' + SECTION_MARKER + "\nよくお似合いです。",
        "よくお似合いです。",
        '{"a": {"b": [1, {"c": "}"}]}}',
    ),
]


def _run(mode: str, text: str, size: int) -> tuple[str, str, str | None]:
    """size 文字ずつ流し、(流した本文, 確定した本文, JSON) を返す。"""
    stream = JsonSectionStream(mode)  # type: ignore[arg-type]
    emitted = "".join(
        stream.feed(text[start : start + size]) for start in range(0, len(text), size)
    )
    emitted += stream.flush()
    prose, data = stream.finish()
    return emitted, prose, data


@pytest.mark.parametrize(("mode", "text", "prose", "data"), _CASES)
@pytest.mark.parametrize("size", [1, 2, 3, 5, 7, 11, 1000])
def test_sections_split_the_same_way_for_any_chunking(
    mode: str, text: str, prose: str, data: str | None, size: int
) -> None:
    emitted, got_prose, got_data = _run(mode, text, size)

    assert got_prose == prose
    if data is None:
        assert got_data is None
    else:
        assert got_data is not None
        assert data in got_data
    # 画面へ流した分に、区切りや JSON が混ざらない
    assert "DATA" not in emitted.upper()
    assert "score" not in emitted
    assert "```" not in emitted
    assert emitted.strip() == prose


def test_split_prose_and_json_matches_the_stream() -> None:
    assert split_prose_and_json(f"{_PROSE}\n{SECTION_MARKER}\n{_JSON}") == (
        _PROSE,
        _JSON,
    )
    assert split_prose_and_json(
        f"{_JSON}\n{SECTION_MARKER}\n{_PROSE}", mode="head"
    ) == (_PROSE, _JSON)
    assert split_prose_and_json(None) == ("", None)
    assert split_prose_and_json("") == ("", None)


@pytest.mark.parametrize("size", [1, 4, 1000])
def test_head_json_that_never_closes_is_not_shown_as_prose(size: int) -> None:
    # 出力が途中で切れた: JSON の書きかけを本文として流さない
    emitted, prose, data = _run("head", '{"score": 80, "note": "似合', size)
    assert emitted == ""
    assert prose == ""
    assert data == '{"score": 80, "note": "似合'


@pytest.mark.parametrize("size", [1, 4, 1000])
def test_head_json_cut_inside_a_nested_object_is_not_shown_as_prose(size: int) -> None:
    # 入れ子の途中で切れた: 最後に閉じたかっこの後ろも JSON の続きで、本文ではない
    text = '{"fit": "partial", "hints": [{"id": "p1", "text": "a"}, {"id": "p2", "text": "裾'
    emitted, prose, data = _run("head", text, size)
    assert emitted == ""
    assert prose == ""
    assert data == text


@pytest.mark.parametrize("size", [1, 4, 1000])
def test_head_broken_json_keeps_the_prose_after_it(size: int) -> None:
    # 引用符が壊れて読めない JSON でも、後ろの本文は使う
    text = '{"score": 80, "note": "いい"感じ"}\n\nよくお似合いです。'
    emitted, prose, data = _run("head", text, size)
    assert prose == "よくお似合いです。"
    assert emitted.strip() == prose
    assert data == '{"score": 80, "note": "いい"感じ"}'


def test_prose_is_streamed_before_the_json_arrives() -> None:
    stream = JsonSectionStream("tail")
    assert stream.feed("彼女は") == "彼女は"
    assert stream.feed("笑った。\n") == "笑った。\n"
    # 区切りの書きかけは、続きが届くまで流さない
    assert stream.feed("<<<DA") == ""
    assert stream.feed('TA>>>\n{"a"') == ""
    assert stream.feed(": 1}") == ""
    assert stream.finish() == ("彼女は笑った。", '{"a": 1}')


def test_held_text_is_released_when_it_is_not_a_marker() -> None:
    stream = JsonSectionStream("tail")
    assert stream.feed("値は ") == "値は "
    assert stream.feed("<") == ""
    assert stream.feed("10 未満。") == "<10 未満。"
    assert stream.finish() == ("値は <10 未満。", None)


def test_flush_releases_what_was_held_at_the_end() -> None:
    stream = JsonSectionStream("tail")
    assert stream.feed("5 ") == "5 "
    assert stream.feed("<") == ""
    assert stream.flush() == "<"
    assert stream.flush() == ""
    assert stream.feed("あとから届いた分") == ""
    assert stream.finish() == ("5 <", None)


def test_head_streams_prose_once_the_json_is_closed() -> None:
    stream = JsonSectionStream("head")
    assert stream.feed('{"score": ') == ""
    assert stream.feed("80}") == ""
    assert stream.feed(f"\n{SECTION_MARKER}\n") == ""
    assert stream.feed("よくお似合い") == "よくお似合い"
    assert stream.feed("です。") == "です。"
    assert stream.finish() == ("よくお似合いです。", '{"score": 80}')


class _Scored(BaseModel):
    score: int = Field(ge=0, le=100)


def test_validate_optional_json_returns_none_instead_of_raising() -> None:
    assert validate_optional_json(_Scored, '{"score": 80}') == _Scored(score=80)
    assert validate_optional_json(_Scored, '```json\n{"score": 80}\n```') == _Scored(
        score=80
    )
    assert validate_optional_json(_Scored, '{"score": 800}') is None
    assert validate_optional_json(_Scored, '{"score": 8') is None
    assert validate_optional_json(_Scored, "") is None
    assert validate_optional_json(_Scored, None) is None


def test_salvage_json_objects_keeps_the_items_that_were_written() -> None:
    complete = '{"events": [{"id": 1, "t": "a"}, {"id": 2, "t": "b"}]}'
    assert salvage_json_objects(complete, "events") == [
        {"id": 1, "t": "a"},
        {"id": 2, "t": "b"},
    ]
    # 3 件目の途中で切れた
    truncated = '{"events": [{"id": 1, "t": {"x": "}"}},\n {"id": 2}, {"id": 3, "t": "c'
    assert salvage_json_objects(truncated, "events") == [
        {"id": 1, "t": {"x": "}"}},
        {"id": 2},
    ]
    # コードフェンスつき
    assert salvage_json_objects(f"```json\n{complete}\n```", "events") == [
        {"id": 1, "t": "a"},
        {"id": 2, "t": "b"},
    ]
    assert salvage_json_objects('{"other": [{"id": 1}]}', "events") == []
    assert salvage_json_objects('{"events": "none"}', "events") == []
    assert salvage_json_objects("", "events") == []
    assert salvage_json_objects(None, "events") == []


def test_empty_json_array_drops_only_the_named_array() -> None:
    # 配列の中の区切りや引用符が崩れていても、ほかの項目は読める形になる
    broken_separator = (
        '{"choices": [{"id": "1", "label": "a"}, {"id": "2":"label": "b"}], '
        '"clues": ["x"], "status": "continue"}'
    )
    assert json.loads(empty_json_array(broken_separator, "choices")) == {
        "choices": [],
        "clues": ["x"],
        "status": "continue",
    }
    broken_quote = (
        '{"status": "continue", "choices": [{"id": "1", "label：「a」}, '
        '{"id": "2", "label": "b"}], "clues": []}'
    )
    assert json.loads(empty_json_array(broken_quote, "choices")) == {
        "status": "continue",
        "choices": [],
        "clues": [],
    }
    # 入れ子の配列は外側の角かっこまでを 1 つとして扱う
    nested = '{"choices": [{"tags": ["a", "b"]}, {"tags": []}], "n": 1}'
    assert json.loads(empty_json_array(nested, "choices")) == {"choices": [], "n": 1}
    # コードフェンスつき
    assert json.loads(
        empty_json_array('```json\n{"choices": [1, 2], "n": 1}\n```', "choices")
    ) == {"choices": [], "n": 1}
    # 配列が無い・閉じていないときは None
    assert empty_json_array('{"other": [1]}', "choices") is None
    assert empty_json_array('{"choices": [{"id": "1"}', "choices") is None
    assert empty_json_array('{"choices": "none"}', "choices") is None
    assert empty_json_array("", "choices") is None
    assert empty_json_array(None, "choices") is None


def _generator(replies: list[str], calls: list[str]):
    async def generate(_system: str, user: str) -> str:
        calls.append(user)
        return replies[len(calls) - 1]

    return generate


async def test_generate_validated_repairs_by_default() -> None:
    calls: list[str] = []
    result = await generate_validated(
        _Scored,
        generate=_generator(["not json", '{"score": 5}'], calls),
        system_prompt="s",
        user_prompt="u",
    )
    assert result.score == 5
    assert len(calls) == 2


async def test_generate_validated_without_repair_fails_after_one_call() -> None:
    calls: list[str] = []
    with pytest.raises(StructuredOutputError) as raised:
        await generate_validated(
            _Scored,
            generate=_generator(["not json", '{"score": 5}'], calls),
            system_prompt="s",
            user_prompt="u",
            allow_repair=False,
        )
    assert len(calls) == 1
    assert raised.value.raw == "not json"
    assert raised.value.repaired == ""


async def test_generate_validated_skips_repair_when_aux_text_is_limited() -> None:
    # 補助の生成も NovelAI へ向く構成では、修復が 1 回の操作の 2 回目の生成になる
    calls: list[str] = []
    with override_text_limits(aux=True), pytest.raises(StructuredOutputError):
        await generate_validated(
            _Scored,
            generate=_generator(["not json", '{"score": 5}'], calls),
            system_prompt="s",
            user_prompt="u",
        )
    assert len(calls) == 1

    # 明示すれば、制限つきの構成でも修復する
    calls.clear()
    with override_text_limits(aux=True):
        result = await generate_validated(
            _Scored,
            generate=_generator(["not json", '{"score": 5}'], calls),
            system_prompt="s",
            user_prompt="u",
            allow_repair=True,
        )
    assert result.score == 5
    assert len(calls) == 2
