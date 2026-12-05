"""NovelAI 画像生成の枠(人の操作 1 回につき 1 枚)のテスト。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from httpx import ASGITransport, AsyncClient

from gateway.services import image_generation, providers
from gateway.services import novelai_generation_guard as guard
from gateway.services.image_generation import NovelAIImageClient
from gateway.services.settings_service import settings_service


@pytest.fixture(autouse=True)
def _reset_auto_generation():
    guard.set_novelai_auto_generation(False)
    yield
    guard.set_novelai_auto_generation(False)


def test_consume_outside_request_is_refused() -> None:
    with pytest.raises(guard.NovelAIManualActionRequired):
        guard.consume_novelai_image_generation()


def test_second_generation_in_one_scope_is_refused() -> None:
    with guard.novelai_image_scope():
        guard.consume_novelai_image_generation()
        with pytest.raises(guard.NovelAIManualActionRequired):
            guard.consume_novelai_image_generation()


def _build_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(guard.NovelAIImageAllowanceMiddleware)

    @app.exception_handler(guard.NovelAIManualActionRequired)
    async def _handler(_request: Request, error: guard.NovelAIManualActionRequired):
        return JSONResponse(status_code=409, content={"code": error.code})

    @app.post("/one")
    async def one() -> dict:
        guard.consume_novelai_image_generation()
        return {"ok": True}

    @app.post("/two")
    async def two() -> dict:
        guard.consume_novelai_image_generation()
        guard.consume_novelai_image_generation()
        return {"ok": True}

    @app.post("/task")
    async def task() -> dict:
        # 子タスクで送った分も同じリクエストの枠で数える
        await asyncio.create_task(_consume_async())
        guard.consume_novelai_image_generation()
        return {"ok": True}

    @app.post("/stream")
    async def stream() -> StreamingResponse:
        async def body():
            yield b"start\n"
            try:
                guard.consume_novelai_image_generation()
                yield b"first\n"
                guard.consume_novelai_image_generation()
                yield b"second\n"
            except guard.NovelAIManualActionRequired:
                yield b"refused\n"

        return StreamingResponse(body())

    return app


async def _consume_async() -> None:
    guard.consume_novelai_image_generation()


@pytest.mark.asyncio
async def test_middleware_gives_each_request_one_generation() -> None:
    app = _build_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.post("/one")).status_code == 200
        # 前のリクエストで使った分は次のリクエストへ持ち越さない
        assert (await client.post("/one")).status_code == 200
        response = await client.post("/two")
        assert response.status_code == 409
        assert response.json()["code"] == guard.MANUAL_ACTION_REQUIRED_CODE
        assert (await client.post("/task")).status_code == 409
        streamed = await client.post("/stream")
        assert streamed.text == "start\nfirst\nrefused\n"


@pytest.mark.asyncio
async def test_novelai_client_refuses_before_sending(monkeypatch) -> None:
    # conftest は枠の確認を外しているので、このテストだけ本物に戻す
    monkeypatch.setattr(
        image_generation,
        "consume_novelai_image_generation",
        guard.consume_novelai_image_generation,
    )
    client = NovelAIImageClient(api_key="test", nsfw_mode=True)
    request = SimpleNamespace(model=None, action=None, parameters=SimpleNamespace())
    generated_image = SimpleNamespace(
        save=lambda buffer, **_kwargs: buffer.write(b"image")
    )
    send = AsyncMock(return_value=[generated_image])
    sdk_client = SimpleNamespace(
        api_client=SimpleNamespace(image=SimpleNamespace(generate=send))
    )
    monkeypatch.setattr(client, "_get_client", AsyncMock(return_value=sdk_client))
    monkeypatch.setattr(
        "gateway.services.image_generation.async_convert_user_params_to_api_request",
        AsyncMock(return_value=request),
    )

    with pytest.raises(guard.NovelAIManualActionRequired):
        await client.generate("1girl")
    with guard.novelai_image_scope():
        await client.generate("1girl")
        with pytest.raises(guard.NovelAIManualActionRequired):
            await client.generate_scenery("park")
    assert send.await_count == 1


@pytest.mark.usefixtures("previous_behavior_available")
def test_auto_generation_setting_lifts_the_limit() -> None:
    guard.set_novelai_auto_generation(True)
    # 以前の動きを選んだときは、リクエストの外でも何枚でも通す
    guard.consume_novelai_image_generation()
    with guard.novelai_image_scope():
        for _ in range(3):
            guard.consume_novelai_image_generation()


@pytest.mark.usefixtures("previous_behavior_available")
def test_needs_click_follows_provider_and_setting(monkeypatch) -> None:
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    assert providers.image_generation_needs_click() is True
    assert providers.image_generation_needs_click("selfhost") is False
    guard.set_novelai_auto_generation(True)
    assert providers.image_generation_needs_click() is False


@pytest.mark.usefixtures("previous_behavior_available")
async def test_auto_generation_setting_persists_and_applies(isolated_db) -> None:
    assert (await settings_service.get_user_settings())[
        "novelai_auto_generation"
    ] is False
    updated = await settings_service.update_user_settings(novelai_auto_generation=True)
    assert updated["novelai_auto_generation"] is True
    assert guard.novelai_auto_generation_enabled() is True

    # ほかの設定だけを保存しても据え置き
    await settings_service.update_user_settings(difficulty="hard")
    assert (await settings_service.get_user_settings())["novelai_auto_generation"]

    # 起動時の読み込みで、保存値が判定へ戻る
    guard.set_novelai_auto_generation(False)
    await settings_service.load_generation_settings()
    assert guard.novelai_auto_generation_enabled() is True

    await settings_service.update_user_settings(novelai_auto_generation=False)
    assert guard.novelai_auto_generation_enabled() is False


def test_previous_behavior_is_not_available_in_the_shipped_source() -> None:
    # 配布するものでは選べない。True のまま出さないための確認
    assert guard.NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE is False
    assert guard.novelai_auto_generation_available() is False


def test_unavailable_previous_behavior_ignores_the_toggle(monkeypatch) -> None:
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    guard.set_novelai_auto_generation(True)

    assert guard.novelai_auto_generation_enabled() is False
    assert providers.image_generation_needs_click() is True
    with pytest.raises(guard.NovelAIManualActionRequired):
        guard.consume_novelai_image_generation()
    with pytest.raises(guard.NovelAITextManualActionRequired):
        guard.consume_novelai_text_generation()
    with guard.novelai_image_scope(), guard.novelai_text_scope():
        guard.consume_novelai_image_generation()
        guard.consume_novelai_text_generation()
        with pytest.raises(guard.NovelAIManualActionRequired):
            guard.consume_novelai_image_generation()
        with pytest.raises(guard.NovelAITextManualActionRequired):
            guard.consume_novelai_text_generation()


async def test_unavailable_previous_behavior_cannot_be_saved(isolated_db) -> None:
    with pytest.raises(ValueError, match="not available"):
        await settings_service.update_user_settings(novelai_auto_generation=True)
    assert (await settings_service.get_user_settings())[
        "novelai_auto_generation"
    ] is False
    assert guard.novelai_auto_generation_enabled() is False

    # OFF へ戻す保存は通す
    updated = await settings_service.update_user_settings(novelai_auto_generation=False)
    assert updated["novelai_auto_generation"] is False


async def test_unavailable_previous_behavior_hides_a_stored_on(
    isolated_db, monkeypatch
) -> None:
    # 選べる作りで ON を保存したあと、選べない作り(配布するもの)で読む
    monkeypatch.setattr(guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", True)
    await settings_service.update_user_settings(novelai_auto_generation=True)
    assert guard.novelai_auto_generation_enabled() is True

    monkeypatch.setattr(guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", False)
    assert guard.novelai_auto_generation_enabled() is False
    assert (await settings_service.get_user_settings())[
        "novelai_auto_generation"
    ] is False
    await settings_service.load_generation_settings()
    assert guard.novelai_auto_generation_enabled() is False


async def test_settings_api_tells_whether_previous_behavior_is_offered(
    isolated_db, monkeypatch
) -> None:
    import importlib

    # gateway.routes は同名の APIRouter を公開しているため、モジュールは名前で読み込む
    settings_router = importlib.import_module("gateway.routes.settings_router")
    app = FastAPI()
    app.include_router(settings_router.router, prefix="/api")

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        shipped = (await client.get("/api/settings/user")).json()
        refused = await client.put(
            "/api/settings/user", json={"novelai_auto_generation": True}
        )
        monkeypatch.setattr(guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", True)
        offered = (await client.get("/api/settings/user")).json()
        accepted = await client.put(
            "/api/settings/user", json={"novelai_auto_generation": True}
        )

    assert shipped["novelai_auto_generation_available"] is False
    assert shipped["novelai_auto_generation"] is False
    assert refused.status_code == 400
    assert offered["novelai_auto_generation_available"] is True
    assert accepted.status_code == 200
    assert accepted.json()["novelai_auto_generation"] is True


@pytest.mark.usefixtures("previous_behavior_available")
def test_text_generation_is_counted_separately_from_images() -> None:
    with pytest.raises(guard.NovelAITextManualActionRequired):
        guard.consume_novelai_text_generation()
    with guard.novelai_image_scope(), guard.novelai_text_scope():
        # 1 回の操作で文章 1 回と画像 1 枚までは通す
        guard.consume_novelai_text_generation()
        guard.consume_novelai_image_generation()
        with pytest.raises(guard.NovelAITextManualActionRequired) as error:
            guard.consume_novelai_text_generation()
    assert error.value.code == guard.TEXT_MANUAL_ACTION_REQUIRED_CODE

    # 以前の動きを選んだときは数えない
    guard.set_novelai_auto_generation(True)
    guard.consume_novelai_text_generation()
    with guard.novelai_text_scope():
        for _ in range(3):
            guard.consume_novelai_text_generation()


@pytest.mark.asyncio
async def test_novelai_text_client_refuses_second_call_before_sending(
    monkeypatch,
) -> None:
    # conftest は枠の確認を外しているので、このテストだけ本物に戻す
    from gateway.services import llm_service as llm_module

    monkeypatch.setattr(
        llm_module,
        "consume_novelai_text_generation",
        guard.consume_novelai_text_generation,
    )
    sent: list[str] = []

    class _Response:
        def raise_for_status(self) -> None:
            return None

        async def aiter_lines(self):
            yield 'data: {"choices": [{"delta": {"content": "ok"}}]}'
            yield "data: [DONE]"

    class _Stream:
        async def __aenter__(self):
            sent.append("post")
            return _Response()

        async def __aexit__(self, *_args) -> None:
            return None

    class _Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        def stream(self, *_args, **_kwargs):
            return _Stream()

    monkeypatch.setattr(llm_module, "async_client", lambda **_kwargs: _Client())
    client = llm_module.NovelAILLMClient(api_key="test")
    with guard.novelai_text_scope():
        await client.generate_text("s", "u")
        with pytest.raises(guard.NovelAITextManualActionRequired):
            await client.generate_text("s", "u")
    assert sent == ["post"]
