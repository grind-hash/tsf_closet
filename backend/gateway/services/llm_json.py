"""LLM の出力から JSON を取り出して検証するための共通処理。

モデルは JSON をコードフェンスで囲んだり前後に説明文を付けたりするため、
各サービスで似た前処理が繰り返されていた。フェンス除去・オブジェクト抽出・
Pydantic 検証・「検証に失敗したら 1 回だけ修復を依頼する」ループをここに集約する。
値の引用符が抜けただけの出力は、修復を依頼する前に Python で引用符を補って読む。
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ValidationError

from .aux_text_routing import aux_text_scope
from .providers import novelai_aux_text_limited

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)

_FENCE = "```"


def strip_code_fence(raw: str | None) -> str:
    """``\\`\\`\\`json ... \\`\\`\\``` のようなコードフェンスと前後の空白を取り除く。

    先頭のフェンス行（言語タグ付きを含む）、末尾のフェンス、途中に紛れた
    フェンスだけの行を除く。フェンスが無ければ空白除去だけを行う。
    """
    text = (raw or "").strip()
    if not text:
        return ""
    lines = text.splitlines()
    if lines and lines[0].startswith(_FENCE):
        lines = lines[1:]
    if lines and lines[-1].rstrip().endswith(_FENCE):
        last = lines[-1].rstrip()[: -len(_FENCE)]
        lines = lines[:-1] + ([last] if last.strip() else [])
    lines = [line for line in lines if line.strip() != _FENCE]
    return "\n".join(lines).strip()


def extract_json_object(raw: str | None) -> str:
    """フェンスを除いたうえで、最初の ``{`` から最後の ``}`` までを返す。

    前後に説明文が混ざった出力向け。波括弧が見つからなければフェンス除去後の
    テキストをそのまま返す。
    """
    text = strip_code_fence(raw)
    start = text.find("{")
    end = text.rfind("}")
    return text[start : end + 1] if start >= 0 and end > start else text


# 引用符の抜けた値の終わり。次の項目("key":)の手前か、オブジェクトを閉じるかっこの手前
_BARE_VALUE_END_RE = re.compile(r',\s*"[^"\\\n]*"\s*:|\}\s*(?:[,\]}]|$)')
# 数字で始まる文は、先頭だけが数値として読まれ、続きの文字でエラーになる
_NUMBER_BEFORE_ERROR_RE = re.compile(r":\s*(-?\d[\d.eE+-]*)$")
# 文字列ではない値の書き損じ(True / None など)。引用符を補うと別の値になるので直さない
_BARE_LITERAL_RE = re.compile(
    r"(?:true|false|null|none|nan|undefined|[-+]?\d[\d.,]*)", re.IGNORECASE
)
_UNESCAPED_QUOTE_RE = re.compile(r'(?<!\\)"')
_BARE_VALUE_REPAIRS_MAX = 8


def _bare_value_start(text: str, error: json.JSONDecodeError) -> int | None:
    """引用符の抜けた値の開始位置。エラーがその形でなければ None。"""
    position = error.pos
    if error.msg == "Expecting value":
        # ":" の直後で値を読めなかったときだけ(配列の要素などは対象にしない)
        return position if text[:position].rstrip().endswith(":") else None
    if error.msg == "Expecting ',' delimiter" and position < len(text):
        # 区切りの抜け({"a":1 "b":2})と取り違えないよう、数値の直後に文が続く形に限る
        follower = text[position]
        if follower.isspace() or follower in '",:{}[]':
            return None
        number = _NUMBER_BEFORE_ERROR_RE.search(text, 0, position)
        return number.start(1) if number else None
    return None


def _bare_value_text(raw: str) -> str:
    """引用符の抜けた値の中身。直さない値(空・文字列以外の書き損じ)は空文字を返す。"""
    value = raw.strip()
    if len(_UNESCAPED_QUOTE_RE.findall(value)) % 2 and value.endswith('"'):
        # 開く引用符だけが抜け、閉じる引用符は残っている
        value = value[:-1].rstrip()
    if value.startswith("「") and value.find("」") == len(value) - 1:
        # 引用符の代わりに書かれた鉤括弧
        value = value[1:-1].strip()
    if _BARE_LITERAL_RE.fullmatch(value):
        return ""
    return value


def quote_bare_string_values(text: str) -> str:
    """``"key": 値`` の値の引用符が抜けた箇所へ、引用符を補った文字列を返す。

    モデルは ``"narration":午後の庭で…。,"lines":[`` のように、文字列の値の前後の
    引用符を落とすことがある。値は次の項目(``,"key":``)かオブジェクトの終わりまでと
    みなす。直せる箇所が無ければ text をそのまま返す。補ったあとも JSON として
    読めるか、スキーマに合うかは呼び出し側で確かめる。
    """
    decoder = json.JSONDecoder(strict=False)
    fixed_until = -1
    for _ in range(_BARE_VALUE_REPAIRS_MAX):
        try:
            decoder.decode(text)
        except json.JSONDecodeError as error:
            start = _bare_value_start(text, error)
            if start is None or start <= fixed_until:
                break
            end = _BARE_VALUE_END_RE.search(text, start)
            if end is None:
                break
            value = _bare_value_text(text[start : end.start()])
            if not value:
                break
            # 文の中に残った引用符はエスケープする(すでに書かれたエスケープは変えない)
            literal = '"' + _UNESCAPED_QUOTE_RE.sub(r'\\"', value) + '"'
            text = text[:start] + literal + text[end.start() :]
            fixed_until = start
        else:
            break
    return text


def validate_model_json(
    model: type[ModelT],
    raw: str,
    *,
    context: dict[str, Any] | None = None,
) -> ModelT:
    """LLM 出力の JSON を Pydantic モデルで検証する。制御文字だけが不正な場合は救済する。

    ローカルモデルは JSON 文字列内へ生の改行を混ぜやすく、厳密パースだけでは
    復旧可能な出力まで失うため、``json.loads(strict=False)`` で再試行する。
    それでも読めなければ、値の引用符の抜けを補って読み直す。
    どれでも読めなければ元の検証エラーを送出し、呼び出し側の修復へ委ねる。
    """
    text = extract_json_object(raw)
    try:
        return model.model_validate_json(text, context=context)
    except ValidationError as strict_error:
        try:
            data = json.loads(text, strict=False)
        except ValueError as lenient_error:
            quoted = quote_bare_string_values(text)
            if quoted == text:
                raise strict_error from lenient_error
            try:
                data = json.loads(quoted, strict=False)
            except ValueError:
                raise strict_error from lenient_error
            logger.info(
                "%s JSON had unquoted string values; quoted them without a repair",
                model.__name__,
            )
        return model.model_validate(data, context=context)


class StructuredOutputError(Exception):
    """修復を 1 回試しても JSON がスキーマに合わなかった。"""

    def __init__(
        self,
        model_name: str,
        first_error: ValidationError,
        second_error: ValidationError,
        *,
        raw: str,
        repaired: str,
    ) -> None:
        super().__init__(f"{model_name} output failed validation twice")
        self.model_name = model_name
        self.first_error = first_error
        self.second_error = second_error
        self.raw = raw
        self.repaired = repaired


def default_repair_prompt(first_error: ValidationError, raw: str) -> str:
    """修復依頼の既定文。元の出力に無い事実を足させず、長さ制限も守らせる。"""
    return (
        "Repair the following output into one valid compact JSON object for "
        "the required schema. Return JSON only and do not add new facts. "
        "Respect every string length limit in the schema; when a value is "
        "too long, shorten it by dropping trailing details. "
        f"Fix these validation errors:\n{first_error}\n\n" + raw
    )


async def generate_validated(
    model: type[ModelT],
    *,
    generate: Callable[[str, str], Awaitable[str]],
    system_prompt: str,
    user_prompt: str,
    context: dict[str, Any] | None = None,
    repair_prompt: Callable[[ValidationError, str], str] = default_repair_prompt,
    repair_system_prompt: str | None = None,
    allow_repair: bool | None = None,
) -> ModelT:
    """LLM に生成させ、検証に失敗したら 1 回だけ修復を依頼して再検証する。

    ``generate(system_prompt, user_prompt)`` はテキストを返すコルーチン。
    2 回目も失敗したら :class:`StructuredOutputError` を送出する。

    ``allow_repair`` が False のときは修復を依頼せず、1 回目の失敗で送出する。
    None のときは、補助の生成が制限つきで NovelAI へ向かう構成でだけ修復しない
    (修復は 1 回の操作の中の 2 回目の生成になるため)。
    """
    raw = await generate(system_prompt, user_prompt)
    try:
        return validate_model_json(model, raw, context=context)
    except ValidationError as first_error:
        if allow_repair is None:
            allow_repair = not novelai_aux_text_limited()
        if not allow_repair:
            logger.warning(
                "%s JSON validation failed; repair is not allowed here: %s",
                model.__name__,
                first_error,
            )
            raise StructuredOutputError(
                model.__name__,
                first_error,
                first_error,
                raw=raw,
                repaired="",
            ) from first_error
        logger.warning(
            "%s JSON validation failed; requesting a repair: %s",
            model.__name__,
            first_error,
        )
        # JSON の修復は補助の生成として扱う(設定しだいで NovelAI 以外へ回す)
        with aux_text_scope():
            repaired = await generate(
                repair_system_prompt or system_prompt,
                repair_prompt(first_error, raw),
            )
        try:
            return validate_model_json(model, repaired, context=context)
        except ValidationError as second_error:
            raise StructuredOutputError(
                model.__name__,
                first_error,
                second_error,
                raw=raw,
                repaired=repaired,
            ) from second_error


# 1 回の生成に「本文」と「JSON」を続けて書かせるときの区切り。この行だけを 1 行で
# 書かせる。行頭が "[" や "***" になる形は、モデルの停止文字列に当たるため使わない
SECTION_MARKER = "<<<DATA>>>"

# 書き崩れた区切り行(< や > の数・空白・大文字小文字の違い)
_LOOSE_MARKER_LINE_RE = re.compile(
    r"^[ \t]*<{2,4}[ \t]*data[ \t]*>{2,4}[ \t]*$", re.I | re.M
)

# 区切りやフェンスの書きかけかもしれない行を、行が終わるまで保留する長さの上限
_HOLD_LINE_MAX = 24


class JsonSectionStream:
    """1 回の生成に本文と JSON を続けて書かせたときの、配信用の切り分け。

    - ``mode="tail"``: 本文 → 区切り行 → JSON
    - ``mode="head"``: JSON → 区切り行 → 本文

    :meth:`feed` は届いた断片を受け取り、画面へ流してよい本文だけを返す(JSON と
    区切りは返さない)。区切りが断片の境目で割れても、割れた分は次の断片まで保留する。
    生成が終わったら :meth:`flush` で保留していた本文の残りを受け取り、
    :meth:`finish` で (本文, JSON の文字列か None) を受け取る。

    モデルが形を守らない場合にも本文へ JSON を流さないよう、次のように扱う。

    - 区切りが無い: tail では行頭の ``{`` かコードフェンスを、head では先頭の JSON
      オブジェクトの終わりを境目にする
    - 区切りが書き崩れている(``<<DATA>>`` など): その行を区切りとして扱う
    - 順序が逆(tail なのに JSON から、head なのに本文から始まる): 逆の順序として読む
    - head で JSON が閉じないまま終わった: 最後の ``}`` までを JSON とし、本文には流さない
    """

    def __init__(
        self,
        mode: Literal["tail", "head"] = "tail",
        *,
        marker: str = SECTION_MARKER,
    ) -> None:
        self._mode = mode
        self._marker = marker
        self._pending = ""
        self._prose = ""
        self._data: str | None = None
        # head: JSON を読み終え、本文の配信に入ったか
        self._in_prose = False
        # 順序が逆の出力に合わせて mode を切り替えたか(切り替えは 1 回だけ)
        self._switched = False
        self._at_line_start = True
        self._flushed = False

    def feed(self, chunk: str) -> str:
        if not chunk or self._flushed:
            return ""
        return self._advance(chunk, final=False)

    def flush(self) -> str:
        """生成の終わりに呼ぶ。保留していた分を確定し、まだ流していない本文を返す。"""
        if self._flushed:
            return ""
        self._flushed = True
        return self._advance("", final=True)

    def finish(self) -> tuple[str, str | None]:
        """残りを確定し、(本文, JSON の文字列か None) を返す。"""
        self.flush()
        prose = _LOOSE_MARKER_LINE_RE.sub("", self._prose).strip()
        data = (self._data or "").strip()
        return prose, data or None

    def _advance(self, chunk: str, *, final: bool) -> str:
        if self._mode == "tail":
            return self._feed_tail(chunk, final=final)
        return self._feed_head(chunk, final=final)

    def _emit(self, text: str) -> str:
        if not self._prose:
            # 本文の前の空行は流さない
            text = text.lstrip()
        if text:
            self._prose += text
            self._at_line_start = text.endswith("\n")
        return text

    # --- tail: 本文 → 区切り → JSON -------------------------------------

    def _feed_tail(self, chunk: str, *, final: bool) -> str:
        if self._data is not None:
            self._data += chunk
            return ""
        text = self._pending + chunk
        boundary = self._tail_boundary(text, final=final)
        if boundary is not None:
            prose_end, data_start = boundary
            if (
                prose_end == data_start
                and not self._switched
                and not self._prose
                and not text[:prose_end].strip()
            ):
                # 本文より先に JSON が始まった: head の順序として読み直す
                self._switched = True
                self._mode = "head"
                self._pending = ""
                return self._feed_head(text, final=final)
            self._pending = ""
            self._data = text[data_start:]
            return self._emit(text[:prose_end])
        hold = 0 if final else self._holdback(text)
        self._pending = text[len(text) - hold :] if hold else ""
        return self._emit(text[: len(text) - hold])

    def _tail_boundary(self, text: str, *, final: bool) -> tuple[int, int] | None:
        """(本文の終わり, JSON の始まり)。境目がまだ無ければ None。"""
        found: list[tuple[int, int]] = []
        marker_at = text.find(self._marker)
        if marker_at >= 0:
            found.append((marker_at, marker_at + len(self._marker)))
        loose = self._loose_marker(text, final=final)
        if loose is not None:
            found.append(loose)
        for opener in ("{", _FENCE):
            opener_at = self._line_start(text, opener)
            if opener_at >= 0:
                found.append((opener_at, opener_at))
        return min(found) if found else None

    def _line_start(self, text: str, token: str) -> int:
        """行頭にある token の位置(行頭の空白は許す)。無ければ -1。"""
        if self._at_line_start or not self._prose:
            lead = len(text) - len(text.lstrip(" \t\r\n"))
            if text.startswith(token, lead):
                return lead
        match = re.search(r"\n[ \t]*" + re.escape(token), text)
        return match.end() - len(token) if match else -1

    @staticmethod
    def _loose_marker(text: str, *, final: bool) -> tuple[int, int] | None:
        match = _LOOSE_MARKER_LINE_RE.search(text)
        if match is None:
            return None
        if match.end() == len(text) and not final:
            # 行が終わるまで待つ(まだ続きが書かれるかもしれない)
            return None
        return match.start(), match.end()

    def _holdback(self, text: str) -> int:
        """区切りやフェンスの書きかけとして、次の断片まで保留する末尾の長さ。"""
        hold = 0
        for size in range(min(len(self._marker) - 1, len(text)), 0, -1):
            if self._marker.startswith(text[-size:]):
                hold = size
                break
        newline_at = text.rfind("\n")
        if newline_at < 0 and self._prose and not self._at_line_start:
            # 行の途中: 区切りそのものの書きかけだけを保留する
            return hold
        line = text[newline_at + 1 :]
        if len(line) <= _HOLD_LINE_MAX and line.lstrip(" \t")[:1] in ("<", "`"):
            hold = max(hold, len(line))
        elif not line.strip(" \t"):
            # 行頭の空白だけ: 次に "{" が来るかを見てから流す
            hold = max(hold, len(line))
        return hold

    # --- head: JSON → 区切り → 本文 -------------------------------------

    def _feed_head(self, chunk: str, *, final: bool) -> str:
        if self._in_prose:
            return self._emit(chunk)
        self._pending += chunk
        split = self._split_head(self._pending, final=final)
        if split is None:
            return ""
        data, rest = split
        self._pending = ""
        if data is None and not self._switched:
            # JSON より先に本文が始まった: tail の順序として読み直す
            self._switched = True
            self._mode = "tail"
            return self._feed_tail(rest, final=final)
        self._data = data or ""
        self._in_prose = True
        return self._emit(rest)

    def _split_head(self, text: str, *, final: bool) -> tuple[str | None, str] | None:
        """(JSON の文字列, 本文の書き出し)。まだ決められなければ None。

        JSON が無い(本文から始まった)ときは JSON の側を None にする。
        """
        body = text.lstrip()
        if not final and _FENCE.startswith(body):
            # 空、またはフェンスの書きかけ
            return None
        if body.startswith(_FENCE):
            _fence_line, newline, after_fence = body.partition("\n")
            if not newline and not final:
                return None
            body = after_fence.lstrip()
            if not body and not final:
                return None
        if not body.startswith("{"):
            return None, body

        marker_at = body.find(self._marker)
        if marker_at >= 0:
            return body[:marker_at], body[marker_at + len(self._marker) :]
        loose = self._loose_marker(body, final=final)
        if loose is not None:
            return body[: loose[0]], body[loose[1] :]
        try:
            _, end = json.JSONDecoder(strict=False).raw_decode(body)
        except ValueError:
            if not final:
                return None
            # JSON として読めないまま終わった。かっこが閉じていれば、そこまでを JSON と
            # して残りを本文にする。閉じていなければ途中で切れた出力なので、残りは
            # JSON の続きであり本文としては流さない
            end = _balanced_object_end(body)
            return (body, "") if end is None else (body[:end], body[end:])
        rest = body[end:].lstrip()
        if rest.startswith(_FENCE):
            rest = rest[len(_FENCE) :].lstrip()
        if not final and self._may_continue_marker(rest):
            return None
        return body[:end], rest

    @staticmethod
    def _may_continue_marker(rest: str) -> bool:
        """JSON の直後が、区切りやフェンスの書きかけかもしれないか。"""
        if not rest:
            return True
        return (
            "\n" not in rest and len(rest) <= _HOLD_LINE_MAX and rest[:1] in ("<", "`")
        )


def _balanced_object_end(text: str) -> int | None:
    """先頭の ``{`` に対応する ``}`` の次の位置。閉じていなければ None。

    JSON として読めない出力に使うので、引用符は当てにせず、かっこの数だけで数える
    (引用符の壊れた JSON でも、後ろの本文を拾えるようにする)。
    """
    depth = 0
    for index, char in enumerate(text):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
    return None


def split_prose_and_json(
    text: str | None,
    *,
    mode: Literal["tail", "head"] = "tail",
) -> tuple[str, str | None]:
    """配信しない生成の結果を (本文, JSON の文字列か None) に分ける。"""
    stream = JsonSectionStream(mode)
    stream.feed(text or "")
    return stream.finish()


def validate_optional_json(
    model: type[ModelT],
    raw: str | None,
    *,
    context: dict[str, Any] | None = None,
) -> ModelT | None:
    """JSON を検証し、読めなければ None を返す(例外にしない)。

    本文に添えさせた JSON 用。読めないときは呼び出し側が既定の値で続ける。
    """
    if not raw or not raw.strip():
        return None
    try:
        return validate_model_json(model, raw, context=context)
    except ValidationError as error:
        logger.warning("%s optional JSON was not usable: %s", model.__name__, error)
        return None


def salvage_json_objects(raw: str | None, key: str) -> list[dict[str, Any]]:
    """``{"key": [{...}, {...}`` の配列から、読めた要素だけを順に取り出す。

    出力が途中で切れたり、後ろの要素だけ壊れたりしても、先に書かれた要素を使うため。
    key が見つからない・配列でないときは空のリストを返す。
    """
    text = strip_code_fence(raw)
    start = text.find("{")
    if start >= 0:
        # 値の引用符が 1 つ抜けただけで、その要素から後ろをすべて失わないよう先に補う
        text = text[:start] + quote_bare_string_values(text[start:])
    match = re.search(r'"' + re.escape(key) + r'"\s*:\s*\[', text)
    if match is None:
        return []
    decoder = json.JSONDecoder(strict=False)
    position = match.end()
    items: list[dict[str, Any]] = []
    while position < len(text):
        while position < len(text) and text[position] in " \t\r\n,":
            position += 1
        if position >= len(text) or text[position] != "{":
            break
        try:
            item, position = decoder.raw_decode(text, position)
        except ValueError:
            break
        if isinstance(item, dict):
            items.append(item)
    return items


def empty_json_array(raw: str | None, key: str) -> str | None:
    """``"key": [...]`` の配列を空にした文字列を返す。配列が見つからなければ None。

    配列の中だけが壊れた JSON(要素の区切りや引用符の崩れ)から、ほかの項目を読むために
    使う。引用符が崩れていると文字列の範囲を当てにできないので、配列の終わりは角かっこの
    対応だけで決める。要素に角かっこを含む配列には使えない。
    """
    text = strip_code_fence(raw)
    match = re.search(r'"' + re.escape(key) + r'"\s*:\s*\[', text)
    if match is None:
        return None
    depth = 1
    for position in range(match.end(), len(text)):
        char = text[position]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return text[: match.end()] + text[position:]
    return None
