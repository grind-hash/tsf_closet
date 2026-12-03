"""NovelAI の画像生成を「人の操作 1 回につき 1 枚」に保つ安全網。

NovelAI の API 方針(2026-12-03 に doc.json の "Human action required" で確認)は、
生成 1 回ごとに、その生成を意図した人の個別の操作を求める。スクリプト・ループ・
バッチ・予約実行・AI エージェントによる代理生成は、ユーザーが頼んでいても認めない。

画面の操作は 1 回の HTTP リクエストになるので、リクエストごとに NovelAI の画像
生成を 1 回までと数え、2 回目と、リクエストの外(スクリプト・バックグラウンド)
からの生成は送る前に止める。機能側で 1 クリック 1 枚にしてあっても、今後の変更で
ループや自動生成が混ざったときにここで気づけるようにする。
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

MANUAL_ACTION_REQUIRED_CODE = "novelai_manual_action_required"


@dataclass
class _Allowance:
    # None は上限なし(テスト用)
    limit: int | None
    used: int = 0


# 設定画面の「NovelAI でも以前の描き方を使う」。ON のときは数えず、以前と同じく
# 自動の生成・まとめての生成も通す(利用者が NovelAI の方針を確かめたうえで選ぶ)。
# 起動時と設定の保存時に settings_service が反映する
_auto_generation = False


def set_novelai_auto_generation(enabled: bool) -> None:
    global _auto_generation
    _auto_generation = bool(enabled)


def novelai_auto_generation_enabled() -> bool:
    return _auto_generation


# 子タスク(asyncio.create_task / SSE の送出)へはコンテキストの写しが渡るが、
# 中身の _Allowance は同じオブジェクトなので、1 リクエストの中で数が共有される
_allowance: ContextVar[_Allowance | None] = ContextVar(
    "novelai_image_allowance", default=None
)


class NovelAIManualActionRequired(RuntimeError):
    """人の操作に対応しない NovelAI の画像生成を送ろうとした。"""

    code = MANUAL_ACTION_REQUIRED_CODE


def consume_novelai_image_generation() -> None:
    """NovelAI へ画像生成を 1 回送る直前に呼ぶ。許されない生成なら例外にする。"""
    if _auto_generation:
        return
    allowance = _allowance.get()
    if allowance is None:
        raise NovelAIManualActionRequired(
            "NovelAI の画像生成は、画面の操作(リクエスト)の中でしか送れません"
        )
    if allowance.limit is not None and allowance.used >= allowance.limit:
        raise NovelAIManualActionRequired(
            "NovelAI の画像生成は、1 回の操作につき 1 枚までです"
        )
    allowance.used += 1


@contextmanager
def novelai_image_scope(limit: int | None = 1) -> Iterator[None]:
    """1 回の操作の範囲。HTTP リクエストはミドルウェアがこれで包む。"""
    token = _allowance.set(_Allowance(limit=limit))
    try:
        yield
    finally:
        _allowance.reset(token)


class NovelAIImageAllowanceMiddleware:
    """HTTP リクエストごとに NovelAI の画像生成の枠(1 枚)を用意する ASGI ミドルウェア。

    BaseHTTPMiddleware ではなく素の ASGI にして、ストリーミング応答(SSE)の送出が
    終わるまで同じ枠の中に置く。
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        with novelai_image_scope():
            await self.app(scope, receive, send)
