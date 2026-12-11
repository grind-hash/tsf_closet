"""履歴遡及の対象判定とプロンプト用コンテキストを提供する。"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from ..consts.history_lookback import (
    HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS,
    HISTORY_LOOKBACK_DEFAULT,
    HISTORY_LOOKBACK_MAX,
    HISTORY_LOOKBACK_MIN,
    HISTORY_LOOKBACK_TIMELINE_MAX_CHARS,
)

_TYPE_LABELS = {
    "dress_up": "着替",
    "reality_alter": "改変",
    "action": "行動",
    "conversation": "会話",
}

_TRUNCATION_MARK = "…"


def resolve_history_lookback_enabled(
    explicit: bool | None,
    *,
    instruction_type: str | None = None,
    transformation_type: str | None = None,
) -> bool:
    """明示値または操作種別から履歴遡及の有効状態を解決する。"""
    if explicit is not None:
        return explicit
    if instruction_type in {"action", "conversation"}:
        return True
    if transformation_type == "reality":
        return False
    return False


def clamp_history_lookback_count(value: object) -> int:
    """履歴遡及件数を [MIN, MAX] に収める。数値でなければ既定値を返す。"""
    try:
        ivalue = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return HISTORY_LOOKBACK_DEFAULT
    return max(HISTORY_LOOKBACK_MIN, min(HISTORY_LOOKBACK_MAX, ivalue))


def fit_recent_lines(lines: Sequence[str], max_chars: int) -> list[str]:
    """古い順の行の並びから、新しい行を優先して max_chars 字に収まる分だけ残す。

    行の区切り(改行 1 字)も数える。直近の 1 行は必ず残し、それだけで上限を超えるときは
    末尾を切って印を付ける。並びは古い順のまま返す。
    """
    kept: list[str] = []
    total = 0
    for line in reversed(lines):
        cost = len(line) + (1 if kept else 0)
        if total + cost > max_chars:
            if not kept:
                kept.append(line[: max(0, max_chars - 1)] + _TRUNCATION_MARK)
            break
        kept.append(line)
        total += cost
    kept.reverse()
    return kept


def format_timeline_lines(entries: Iterable[tuple[str, str]]) -> list[str]:
    """(種類, 本文) の並びを「- [着替] 本文」の行にする。"""
    return [
        f"- [{_TYPE_LABELS.get(instruction_type, instruction_type)}] {text}"
        for instruction_type, text in entries
    ]


def drop_conversation_duplicates(
    timeline: Sequence[tuple[str, str]], conversation_texts: Iterable[str]
) -> list[tuple[str, str]]:
    """会話の欄に載っている発言を、経緯の並びから外す(同じ発言を 2 回載せない)。"""
    shown = {text for text in conversation_texts if text}
    return [
        (instruction_type, text)
        for instruction_type, text in timeline
        if not (instruction_type == "conversation" and text in shown)
    ]


def build_conversation_lookback_texts(
    conversation_history: Sequence[Any] | None,
    session_timeline: Sequence[tuple[str, str]] | None,
    *,
    character_name: str,
    conversation_count: int,
    timeline_count: int,
) -> tuple[str, str]:
    """会話のプロンプトに載せる「これまでの会話」と「これまでの経緯」の本文を組む。

    会話は直近 conversation_count 発言、経緯は会話の欄に載せた発言を除いた直近
    timeline_count 件。どちらも欄ごとの文字数の上限に収める。
    conversation_history の要素は role と content を持つ。
    """
    recent = list(conversation_history or [])[-conversation_count:]
    conversation_lines = fit_recent_lines(
        [
            f"{'ユーザー' if message.role == 'user' else character_name}: "
            f"{message.content}"
            for message in recent
        ],
        HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS,
    )
    # 上限で落とした古い発言は会話の欄に無いので、経緯の欄に残す
    shown = recent[len(recent) - len(conversation_lines) :]
    timeline = drop_conversation_duplicates(
        session_timeline or [],
        (message.content for message in shown if message.role == "user"),
    )[-timeline_count:]
    timeline_lines = fit_recent_lines(
        format_timeline_lines(timeline), HISTORY_LOOKBACK_TIMELINE_MAX_CHARS
    )
    return "\n".join(conversation_lines), "\n".join(timeline_lines)


def build_history_context(entries: list[tuple[str, str]] | None) -> str:
    """統合タイムラインをプロンプトへ追加できる参考情報へ整形する。"""
    if not entries:
        return ""

    lines = fit_recent_lines(
        format_timeline_lines(entries), HISTORY_LOOKBACK_TIMELINE_MAX_CHARS
    )
    return (
        "\n\n【これまでの履歴（参考情報）】\n"
        + "\n".join(lines)
        + "\n上記は現在状態に至る経緯としてのみ参照し、"
        "現在の指示にない過去の変更を再実行しないでください。"
    )
