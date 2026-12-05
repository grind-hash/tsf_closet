"""補助の文章生成(計画・判定・タグ変換・要約・JSON の修復など)の送り先。

本文(物語・心境・返答・出来事など、利用者が読む文章)はこれまでどおり
FEELING_PROVIDER などで決まるプロバイダーで生成する。設定画面「補助の文章生成」で
OpenRouter・LM Studio・自分のサーバー(LiteLLM)のどれかを選んだときだけ、NovelAI へ
送るはずだった補助の生成をそちらへ回す。利用者が選んでいない送り先へは回さない。

補助の生成は aux_text_generation(デコレーター)か aux_text_scope(with 文)で示す。
印の無い呼び出しは本文として扱うため、付け忘れても送り先は変わらない。
実際の振り分けは providers.route_text_provider が行う。
"""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import ParamSpec, TypeVar

# 設定で選べる送り先(Provider の値)。「変えない」は AUX_TEXT_PROVIDER_DEFAULT
AUX_TEXT_PROVIDER_CHOICES: tuple[str, ...] = ("openrouter", "lmstudio", "selfhost")
AUX_TEXT_PROVIDER_DEFAULT = "default"
# 設定画面で準備する送り先。準備が済む前でも選んでおける(済むまでは回さない)。
# ほかの送り先は、設定ファイルに設定があるときだけ選べる
AUX_TEXT_PROVIDERS_SET_UP_IN_APP: tuple[str, ...] = ("lmstudio",)

_P = ParamSpec("_P")
_R = TypeVar("_R")

_aux_scope: ContextVar[bool] = ContextVar("aux_text_generation", default=False)
_aux_text_provider: str | None = None


def normalize_aux_text_provider(value: object) -> str | None:
    """保存値を送り先に正規化する。選べる値でなければ None(変えない)。"""
    text = str(value or "").strip().lower()
    return text if text in AUX_TEXT_PROVIDER_CHOICES else None


def set_aux_text_provider(value: object) -> None:
    """設定画面で選んだ送り先を反映する(起動時と保存時)。"""
    global _aux_text_provider
    _aux_text_provider = normalize_aux_text_provider(value)


def aux_text_provider_setting() -> str | None:
    """選ばれている送り先。選んでいなければ None。"""
    return _aux_text_provider


def in_aux_text_scope() -> bool:
    """いま実行中の生成が補助の生成として印を付けられているか。"""
    return _aux_scope.get()


@contextmanager
def aux_text_scope() -> Iterator[None]:
    """この中で行う文章生成を補助の生成として扱う。"""
    token = _aux_scope.set(True)
    try:
        yield
    finally:
        _aux_scope.reset(token)


def aux_text_generation(
    func: Callable[_P, Awaitable[_R]],
) -> Callable[_P, Awaitable[_R]]:
    """非同期関数の中で行う文章生成を、補助の生成として扱うデコレーター。"""

    @functools.wraps(func)
    async def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        with aux_text_scope():
            return await func(*args, **kwargs)

    return wrapper
