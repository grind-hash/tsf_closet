"""テスト共通フィクスチャ。

DB を使うテストは ``isolated_db`` で一時ファイル上の SQLite に差し替え、
開発者の実 DB (data/database.sqlite) に触れないようにする。
"""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from gateway.databases import base as db_base
from gateway.services import (
    aux_text_routing,
    image_generation,
    lmstudio_client,
    lmstudio_config,
    nanogpt_config,
    nanogpt_image_prose,
    nanogpt_usage,
    providers,
    secret_box,
)
from gateway.services import llm_service as llm_service_module
from gateway.services import novelai_generation_guard as generation_guard


def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
    # 本番の engine (gateway.databases.base) と同じく外部キー制約を有効にする
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _patch_everywhere(
    monkeypatch: pytest.MonkeyPatch, attr: str, original: object, replacement: object
) -> int:
    """import 済みの gateway.* モジュールで ``original`` を指す属性を置き換える。

    session factory は ``from ..databases.base import async_session_factory`` の形で
    各モジュールへコピーされているため、base だけ差し替えても他のモジュールには
    届かない。テスト開始時点で読み込まれているモジュールをすべて走査する。
    """
    count = 0
    for name, module in list(sys.modules.items()):
        if module is None or not name.startswith("gateway"):
            continue
        if getattr(module, attr, None) is original:
            monkeypatch.setattr(module, attr, replacement)
            count += 1
    return count


@dataclass(frozen=True)
class IsolatedDatabase:
    """``isolated_db`` が返す一時 DB のハンドル。"""

    path: Path
    engine: AsyncEngine
    async_factory: async_sessionmaker
    sync_engine: Engine
    sync_factory: sessionmaker


@pytest.fixture
def isolated_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[IsolatedDatabase]:
    """全テーブルを作成した一時 SQLite を用意し、gateway 全体の session factory を向ける。

    async engine は NullPool にして接続を保持しないため、同期フィクスチャのまま
    後始末できる。保存値を暗号化する鍵ファイル(secret_box)も、本番と同じく DB と
    同じフォルダに置く。
    """
    db_path = tmp_path / "test.sqlite"
    monkeypatch.setattr(
        secret_box,
        "secret_key_path",
        lambda: tmp_path / secret_box.SECRET_KEY_FILE_NAME,
    )

    sync_engine = create_engine(f"sqlite:///{db_path}", future=True)
    event.listen(sync_engine, "connect", _enable_foreign_keys)
    db_base.Base.metadata.create_all(sync_engine)
    sync_factory = sessionmaker(bind=sync_engine, expire_on_commit=False)

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}", future=True, poolclass=NullPool
    )
    event.listen(engine.sync_engine, "connect", _enable_foreign_keys)
    async_factory = async_sessionmaker(engine, expire_on_commit=False)

    _patch_everywhere(
        monkeypatch,
        "async_session_factory",
        db_base.async_session_factory,
        async_factory,
    )
    _patch_everywhere(
        monkeypatch, "sync_session_factory", db_base.sync_session_factory, sync_factory
    )

    yield IsolatedDatabase(
        path=db_path,
        engine=engine,
        async_factory=async_factory,
        sync_engine=sync_engine,
        sync_factory=sync_factory,
    )
    sync_engine.dispose()


_DEFAULT_DATABASE_REFUSED = (
    "テストが既定の DB (settings.database_path) へ接続しようとした。"
    "DB を使うテストは isolated_db を使い、使わないテストは読み出し元を差し替える"
)


def _refuse_sync_connection(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError(_DEFAULT_DATABASE_REFUSED)


async def _refuse_async_connection(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError(_DEFAULT_DATABASE_REFUSED)


@pytest.fixture(scope="session", autouse=True)
def _refuse_default_database() -> None:
    """既定の session factory を、接続しようとすると失敗する engine へ向ける。

    差し替え忘れた読み出しは、開発機では実 DB (data/database.sqlite) に届いて通り、
    DB の無い CI でだけ ``no such table`` で落ちる。どの環境でも同じように失敗させ、
    実 DB にも触れさせない。factory は同じオブジェクトのまま向き先だけを変えるので、
    ``isolated_db`` の差し替え(同一性で探す)はそのまま効く。
    """
    db_base.async_session_factory.configure(
        bind=create_async_engine(
            "sqlite+aiosqlite://", async_creator=_refuse_async_connection
        )
    )
    db_base.sync_session_factory.configure(
        bind=create_engine("sqlite://", creator=_refuse_sync_connection)
    )


def _refuse_default_secret_key() -> Path:
    raise RuntimeError(
        "テストが既定の鍵ファイル (data/secret.key) を使おうとした。"
        "isolated_db を使うか、secret_box.secret_key_path を差し替える"
    )


@pytest.fixture(scope="session", autouse=True)
def _block_default_secret_key() -> None:
    """保存値を暗号化する鍵ファイルを、開発者の data フォルダで読み書きさせない。

    鍵が要るテストは ``isolated_db`` を使うか、テストの中で鍵ファイルの場所を差し替える。
    """
    secret_box.secret_key_path = _refuse_default_secret_key


@pytest.fixture(autouse=True)
def _skip_novelai_image_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    """単体テストはリクエストの外からサービスを呼ぶため、NovelAI 画像・文章生成の枠の確認を外す。

    枠そのものの挙動は test_novelai_generation_guard.py で確かめる。
    """
    monkeypatch.setattr(
        image_generation, "consume_novelai_image_generation", lambda: None
    )
    # 文章生成の枠も同じ理由で外す
    monkeypatch.setattr(
        llm_service_module, "consume_novelai_text_generation", lambda: None
    )


@pytest.fixture(autouse=True)
def _pin_provider_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """プロバイダーの設定を既定値(CI と同じ)にそろえ、開発機の .env に左右されなくする。

    NovelAI の文章の制限(providers.novelai_*_text_limited)は構成で決まる。固定しないと、
    NovelAI だけの .env を持つ開発機でだけ、1 回の操作で 1 回の流れ(修復しない・
    やり直さないなど)に入ってテストの結果が変わる。NovelAI の構成を確かめるテストは
    ``novelai_only`` を使うか、テストの中で設定を差し替える。
    """
    monkeypatch.setattr(providers.settings, "feeling_provider", "selfhost")
    monkeypatch.setattr(providers.settings, "image_provider", "selfhost")
    monkeypatch.setattr(providers.settings, "image_description_provider", "selfhost")
    # LM Studio のつなぎ先は設定画面の値(実行時の設定)で決まる。テストごとに空へ戻し、
    # 開発機の .env のトークンも使わせない
    monkeypatch.setattr(providers.settings, "lmstudio_api_key", "")
    lmstudio_config.set_lmstudio_config()
    lmstudio_config.set_lmstudio_adult_content(False)
    lmstudio_client.reset_cache()
    # NanoGPT も同じ。開発機の .env のキーで本物へ送らせず、選んだモデルと台帳を戻す
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", "")
    nanogpt_config.set_nanogpt_config()
    nanogpt_usage.reset_state()
    nanogpt_image_prose.clear_cache()
    # 判断専用モデルの用途ごとの指定(off を含む)も、開発機の .env の値を使わせない
    for use in ("chat", "congruence", "tags"):
        monkeypatch.setattr(providers.settings, f"jev_model_{use}", "")
    yield
    lmstudio_config.set_lmstudio_config()
    lmstudio_config.set_lmstudio_adult_content(False)
    lmstudio_client.reset_cache()
    nanogpt_config.set_nanogpt_config()
    nanogpt_usage.reset_state()


@pytest.fixture
def novelai_only(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """NovelAI だけの構成(Booth の novelai 版の標準)にする。

    本文・画像・画像の説明がすべて NovelAI、補助の送り先は選べるものが無く、
    「NovelAI でも以前の動きを使う」は OFF。
    """
    monkeypatch.setattr(providers.settings, "feeling_provider", "novelai")
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    monkeypatch.setattr(providers.settings, "image_description_provider", "novelai")
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "")
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    aux_text_routing.set_aux_text_provider(None)
    generation_guard.set_novelai_auto_generation(False)
    yield
    aux_text_routing.set_aux_text_provider(None)
    generation_guard.set_novelai_auto_generation(False)


@pytest.fixture
def previous_behavior_available(monkeypatch):
    """設定「NovelAI でも以前の動きを使う」を選べる作りにする。

    配布するものでは選べない(novelai_generation_guard の
    NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE が False)。以前の動きの経路を確かめる
    テストだけ、これで選べるようにする。
    """
    monkeypatch.setattr(generation_guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", True)


class _FakeNovelAIResponse:
    def __init__(self, text: str, chunk_size: int) -> None:
        self._text = text
        self._chunk_size = max(1, chunk_size)

    def raise_for_status(self) -> None:
        return None

    async def aiter_lines(self) -> AsyncIterator[str]:
        for start in range(0, len(self._text), self._chunk_size):
            piece = self._text[start : start + self._chunk_size]
            payload = {"choices": [{"delta": {"content": piece}}]}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}"
        yield "data: [DONE]"


class _FakeNovelAIStream:
    def __init__(self, response: _FakeNovelAIResponse) -> None:
        self._response = response

    async def __aenter__(self) -> _FakeNovelAIResponse:
        return self._response

    async def __aexit__(self, *_exc: object) -> None:
        return None


class FakeNovelAIText:
    """NovelAI の文章 API の代役。送信の試行を数え、台本どおりの文章を返す。

    ``attempts`` は送ろうとした回数で、本番なら枠(1 回の操作で 1 回)に止められる
    2 回目以降も含む。枠の例外は呼び出し側で握りつぶされることが多いため、
    「1 回の操作で 1 回以下」は例外ではなくこの回数で確かめる。
    """

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")
        self.attempts = 0
        self.requests: list[dict[str, Any]] = []
        self.default_reply = "ok"
        self.chunk_size = 8
        self._replies: list[str | Exception] = []

    def queue(self, *replies: str | Exception) -> None:
        """次の送信から順に返す文章(例外を渡すとその送信で送出する)。"""
        self._replies.extend(replies)

    def reset(self) -> None:
        """回数と送信の記録を消す(準備の呼び出しと、確かめたい操作を分ける)。"""
        self.attempts = 0
        self.requests.clear()

    @property
    def prompts(self) -> list[tuple[str, str]]:
        """送った順の (system, 最後の user) の組。"""
        pairs: list[tuple[str, str]] = []
        for request in self.requests:
            messages = request.get("messages") or []
            system = next(
                (m["content"] for m in messages if m.get("role") == "system"), ""
            )
            user = next(
                (m["content"] for m in reversed(messages) if m.get("role") == "user"),
                "",
            )
            pairs.append((system, user))
        return pairs

    def _count_attempt(self) -> None:
        self.attempts += 1

    def _client(self, **_kwargs: object) -> FakeNovelAIText:
        return self

    async def __aenter__(self) -> FakeNovelAIText:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    def stream(
        self, _method: str, url: str, *, json: dict[str, Any], **_kwargs: object
    ) -> _FakeNovelAIStream:
        if not url.startswith(self._base_url):
            raise AssertionError(f"NovelAI 以外への送信は想定していません: {url}")
        self.requests.append(json)
        reply = self._replies.pop(0) if self._replies else self.default_reply
        if isinstance(reply, Exception):
            raise reply
        return _FakeNovelAIStream(_FakeNovelAIResponse(reply, self.chunk_size))

    async def post(self, url: str, **_kwargs: object) -> None:
        raise AssertionError(f"NovelAI 以外への送信は想定していません: {url}")


@pytest.fixture
def novelai_text_attempts(monkeypatch: pytest.MonkeyPatch) -> FakeNovelAIText:
    """NovelAI の文章 API を代役に差し替え、送信の試行を数える。

    llm_service モジュールの HTTP クライアントごと差し替えるため、NovelAI 以外へ
    送ろうとするとテストが失敗する。構成は ``novelai_only`` などで別に決める。
    """
    fake = FakeNovelAIText(providers.settings.novelai_text_base_url)
    monkeypatch.setattr(
        llm_service_module, "consume_novelai_text_generation", fake._count_attempt
    )
    monkeypatch.setattr(llm_service_module, "async_client", fake._client)
    # 既定の llm_service が持つ NovelAI クライアントは作り直させる(API キー・URL は設定値)
    monkeypatch.setattr(llm_service_module.llm_service, "_novelai_client", None)
    return fake
