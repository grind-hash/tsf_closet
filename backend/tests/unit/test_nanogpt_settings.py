"""NanoGPT のモデルの保存(設定画面)・利用状況の API・補助の文章生成の送り先。"""

from __future__ import annotations

import importlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.routes.nanogpt_router import router as nanogpt_router
from gateway.routes.settings_router import router as settings_router
from gateway.services import aux_text_routing as routing
from gateway.services import nanogpt_client, nanogpt_config, providers
from gateway.services.providers import Provider, route_text_provider
from gateway.services.settings_service import settings_service
from tests.support.nanogpt import (
    API_KEY,
    CHAT_PATH,
    USAGE_PATH,
    FakeNanoGPT,
)

settings_router_module = importlib.import_module("gateway.routes.settings_router")


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeNanoGPT:
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    monkeypatch.setattr(providers.settings, "nanogpt_base_url", "https://nano.test")
    return FakeNanoGPT().install(monkeypatch)


@pytest.fixture
def novelai_text(monkeypatch: pytest.MonkeyPatch):
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(providers.settings, name, "novelai")
    routing.set_aux_text_provider(None)
    yield
    routing.set_aux_text_provider(None)


async def test_models_persist_and_apply(isolated_db) -> None:
    current = await settings_service.get_user_settings()
    assert current["nanogpt_text_model"] == "z-ai/glm-5.3"
    assert current["nanogpt_image_model"] == "chroma"

    updated = await settings_service.update_user_settings(
        nanogpt_text_model="z-ai/glm-4.7", nanogpt_image_model="qwen-image"
    )

    assert updated["nanogpt_text_model"] == "z-ai/glm-4.7"
    assert updated["nanogpt_image_model"] == "qwen-image"
    assert nanogpt_config.nanogpt_text_model().id == "z-ai/glm-4.7"
    assert nanogpt_config.nanogpt_image_model_edits() is True

    # 起動時の読み込みで保存値が戻る
    nanogpt_config.set_nanogpt_config()
    await settings_service.load_generation_settings()
    assert nanogpt_config.nanogpt_text_model().id == "z-ai/glm-4.7"
    assert nanogpt_config.nanogpt_image_model().id == "qwen-image"


async def test_unknown_models_are_not_saved(isolated_db) -> None:
    await settings_service.update_user_settings(nanogpt_image_model="hidream")

    with pytest.raises(ValueError, match="text model"):
        await settings_service.update_user_settings(nanogpt_text_model="gpt-9")
    with pytest.raises(ValueError, match="image model"):
        await settings_service.update_user_settings(nanogpt_image_model="flux")

    current = await settings_service.get_user_settings()
    assert current["nanogpt_text_model"] == "z-ai/glm-5.3"
    assert current["nanogpt_image_model"] == "hidream"


async def test_settings_api_reports_the_nanogpt_setup(
    isolated_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(providers.settings, name, "nanogpt")
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    app = FastAPI()
    app.include_router(settings_router, prefix="/api")

    with TestClient(app) as client:
        before = client.get("/api/settings/user").json()
        after = client.put(
            "/api/settings/user", json={"nanogpt_image_model": "qwen-image"}
        ).json()
        rejected = client.put(
            "/api/settings/user", json={"nanogpt_image_model": "flux"}
        )

    assert before["nanogpt_in_use"] is True
    assert before["nanogpt_image_in_use"] is True
    assert before["nanogpt_configured"] is True
    # 既定の Chroma は描き変えられないので、衣装の画像は添えられない
    assert before["image_edit_supported"] is False
    assert after["nanogpt_image_model"] == "qwen-image"
    assert after["image_edit_supported"] is True
    assert rejected.status_code == 400
    assert API_KEY not in str(before) + str(after)


def test_other_setups_keep_editing_and_hide_nanogpt(monkeypatch) -> None:
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(providers.settings, name, "openrouter")
    app = FastAPI()
    app.include_router(settings_router, prefix="/api")

    class _Stub:
        async def get_user_settings(self):
            return {"nsfw_mode": False, "difficulty": "normal", "language": "ja"}

    monkeypatch.setattr(settings_router_module, "settings_service", _Stub())
    with TestClient(app) as client:
        body = client.get("/api/settings/user").json()

    assert body["nanogpt_in_use"] is False
    assert body["nanogpt_image_in_use"] is False
    assert body["nanogpt_configured"] is False
    assert body["image_edit_supported"] is True


async def test_usage_api_returns_quota_and_ledger(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(providers.settings, "image_provider", "nanogpt")
    await nanogpt_client.chat([{"role": "user", "content": "hi"}])
    app = FastAPI()
    app.include_router(nanogpt_router, prefix="/api")

    with TestClient(app) as client:
        body = client.get("/api/nanogpt/usage").json()

    assert body["in_use"] is True
    assert body["configured"] is True
    assert body["subscription_only"] is True
    assert body["weekly_input_tokens"]["limit"] == 60000000
    assert body["daily_images"]["remaining"] == 92
    assert body["ledger"]["text_requests"] == 1
    assert body["ledger"]["reference_usd"] == pytest.approx(0.00115)
    assert body["ledger"]["charged_usd"] == 0
    assert body["error"] is None
    assert fake.count(USAGE_PATH) == 1


def test_usage_api_without_a_key_does_not_call_nanogpt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeNanoGPT().install(monkeypatch)
    app = FastAPI()
    app.include_router(nanogpt_router, prefix="/api")

    with TestClient(app) as client:
        usage = client.get("/api/nanogpt/usage").json()
        models = client.get("/api/nanogpt/models").json()

    assert usage["configured"] is False
    assert usage["in_use"] is False
    assert usage["daily_images"] is None
    assert fake.requests == []
    # モデルの一覧は、キーが無くても定数の値で返す
    assert [model["id"] for model in models["text_models"]] == [
        "z-ai/glm-5.4",
        "z-ai/glm-5.3",
        "z-ai/glm-4.7",
        "z-ai/glm-4.6",
        "deepseek/deepseek-v4-pro-0813",
        "deepseek/deepseek-v4-flash",
        "xiaomi/mimo-v2.6-pro",
        "google/gemma-4-31b-it",
    ]
    # 入力トークンを 2 倍で数えるモデル
    assert [
        model["id"] for model in models["text_models"] if model["input_multiplier"] > 1
    ] == ["z-ai/glm-5.4", "deepseek/deepseek-v4-pro-0813"]
    assert [model["id"] for model in models["image_models"] if model["edit"]] == [
        "qwen-image"
    ]
    assert models["default_text_model"] == "z-ai/glm-5.3"
    assert models["default_image_model"] == "chroma"
    assert models["vision_model"] == "z-ai/glm-5.4"


def test_models_api_uses_catalog_prices(fake: FakeNanoGPT) -> None:
    fake.models = [
        {
            "id": "z-ai/glm-4.6",
            "pricing": {"prompt": 0.7, "completion": 2.5},
            "subscription": {"inputTokenMultiplier": 1},
        }
    ]
    app = FastAPI()
    app.include_router(nanogpt_router, prefix="/api")

    with TestClient(app) as client:
        models = client.get("/api/nanogpt/models").json()

    entry = next(m for m in models["text_models"] if m["id"] == "z-ai/glm-4.6")
    assert (entry["prompt_usd"], entry["completion_usd"]) == (0.7, 2.5)


def test_models_api_without_catalog_does_not_call_nanogpt(fake: FakeNanoGPT) -> None:
    """同意の前の画面は catalog=false で読み、キーを使って NanoGPT へ問い合わせない。"""
    app = FastAPI()
    app.include_router(nanogpt_router, prefix="/api")

    with TestClient(app) as client:
        models = client.get("/api/nanogpt/models?catalog=false").json()

    assert fake.requests == []
    assert "z-ai/glm-5.3" in [model["id"] for model in models["text_models"]]
    assert models["default_text_model"] == "z-ai/glm-5.3"


def test_nanogpt_is_an_aux_destination_only_with_a_key(
    novelai_text, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "")
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    routing.set_aux_text_provider("nanogpt")
    # キーを書く前でも選んでおける。書くまでは補助も NovelAI で行う
    assert "nanogpt" not in providers.aux_text_provider_options()
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
    assert providers.nanogpt_in_use() is False

    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    assert providers.aux_text_provider_options() == ["nanogpt"]
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NANOGPT
    # 本文は NovelAI のまま
    assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI
    # 利用状況の表示を出す
    assert providers.nanogpt_in_use() is True
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.6")
    assert providers.aux_text_provider_details()["nanogpt"] == {"models": ["GLM 4.6"]}


async def test_aux_calls_reach_nanogpt_with_the_chosen_model(
    novelai_text, fake: FakeNanoGPT, isolated_db
) -> None:
    from gateway.services.llm_service import LLMService

    updated = await settings_service.update_user_settings(
        aux_text_provider="nanogpt", nanogpt_text_model="z-ai/glm-4.7"
    )
    assert updated["aux_text_provider"] == "nanogpt"

    with routing.aux_text_scope():
        result = await LLMService().generate_text("sys", "user")

    assert result.provider == "nanogpt"
    [body] = fake.bodies(CHAT_PATH)
    assert body["model"] == "z-ai/glm-4.7"
