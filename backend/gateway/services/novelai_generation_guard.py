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
TEXT_MANUAL_ACTION_REQUIRED_CODE = "novelai_text_manual_action_required"


@dataclass
class _Allowance:
    # None は上限なし(テスト用)
    limit: int | None
    used: int = 0


# 設定「NovelAI でも以前の動きを使う」を使えるようにするかどうか。
# 以前の動きは NovelAI の API 方針に沿わない生成(自動の生成・まとめての生成)を
# 含むので、配布するものは False にする。False のあいだは設定画面に項目を出さず、
# 保存済みの ON も効かせず、ON の保存も断る。
# 環境変数や設定ファイルでは切り替えられない。使うにはこの値を書き換える
NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE = False

# 設定画面の「NovelAI でも以前の動きを使う」。ON のときは数えず、以前と同じく
# 自動の生成・まとめての生成・1 回の操作での複数回の文章生成も通す
# (利用者が NovelAI の方針を確かめたうえで選ぶ)。
# 起動時と設定の保存時に settings_service が反映する
_auto_generation = False


def novelai_auto_generation_available() -> bool:
    """設定「NovelAI でも以前の動きを使う」を選べるか。"""
    return NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE


def set_novelai_auto_generation(enabled: bool) -> None:
    global _auto_generation
    _auto_generation = bool(enabled)


def novelai_auto_generation_enabled() -> bool:
    """以前の動きが有効か。選べない作りでは、保存済みの値にかかわらず False。"""
    return NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE and _auto_generation


# 子タスク(asyncio.create_task / SSE の送出)へはコンテキストの写しが渡るが、
# 中身の _Allowance は同じオブジェクトなので、1 リクエストの中で数が共有される
_allowance: ContextVar[_Allowance | None] = ContextVar(
    "novelai_image_allowance", default=None
)


# 文章生成の枠。画像とは別に数える(1 回の操作で文章 1 回と画像 1 枚までを許す)
_text_allowance: ContextVar[_Allowance | None] = ContextVar(
    "novelai_text_allowance", default=None
)


class NovelAIManualActionRequired(RuntimeError):
    """人の操作に対応しない NovelAI の画像生成を送ろうとした。"""

    code = MANUAL_ACTION_REQUIRED_CODE


class NovelAITextManualActionRequired(NovelAIManualActionRequired):
    """人の操作に対応しない NovelAI の文章生成を送ろうとした。"""

    code = TEXT_MANUAL_ACTION_REQUIRED_CODE


def consume_novelai_image_generation() -> None:
    """NovelAI へ画像生成を 1 回送る直前に呼ぶ。許されない生成なら例外にする。"""
    if novelai_auto_generation_enabled():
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


def consume_novelai_text_generation() -> None:
    """NovelAI へ文章生成を 1 回送る直前に呼ぶ。許されない生成なら例外にする。

    1 回の操作の裏で文章 API を何度も呼ぶ作り(補助の判定・タグへの変換・要約・
    再試行など)は、2 回目を送る前にここで止まる。補助の生成を別のプロバイダーへ
    移していれば、NovelAI へ送るのは本文の 1 回だけになる。
    """
    if novelai_auto_generation_enabled():
        return
    allowance = _text_allowance.get()
    if allowance is None:
        raise NovelAITextManualActionRequired(
            "NovelAI の文章生成は、画面の操作(リクエスト)の中でしか送れません"
        )
    if allowance.limit is not None and allowance.used >= allowance.limit:
        raise NovelAITextManualActionRequired(
            "NovelAI の文章生成は、1 回の操作につき 1 回までです"
        )
    allowance.used += 1


@contextmanager
def novelai_text_scope(limit: int | None = 1) -> Iterator[None]:
    """文章生成の 1 回の操作の範囲。HTTP リクエストはミドルウェアがこれで包む。"""
    token = _text_allowance.set(_Allowance(limit=limit))
    try:
        yield
    finally:
        _text_allowance.reset(token)


@contextmanager
def novelai_image_scope(limit: int | None = 1) -> Iterator[None]:
    """1 回の操作の範囲。HTTP リクエストはミドルウェアがこれで包む。"""
    token = _allowance.set(_Allowance(limit=limit))
    try:
        yield
    finally:
        _allowance.reset(token)


class NovelAIImageAllowanceMiddleware:
    """HTTP リクエストごとに NovelAI の画像生成の枠(1 枚)と文章生成の枠(1 回)を
    用意する ASGI ミドルウェア。

    BaseHTTPMiddleware ではなく素の ASGI にして、ストリーミング応答(SSE)の送出が
    終わるまで同じ枠の中に置く。
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        with novelai_image_scope(), novelai_text_scope():
            await self.app(scope, receive, send)
