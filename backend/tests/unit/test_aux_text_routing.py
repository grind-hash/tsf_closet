"""補助の文章生成の送り先(設定画面「補助の文章生成」)のテスト。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from gateway.services import aux_text_routing as routing
from gateway.services import providers
from gateway.services.llm_json import StructuredOutputError, generate_validated
from gateway.services.llm_service import LLMService
from gateway.services.providers import Provider, route_text_provider
from gateway.services.settings_service import settings_service


@pytest.fixture(autouse=True)
def _reset_aux_provider(monkeypatch):
    routing.set_aux_text_provider(None)
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")
    monkeypatch.setattr(providers.settings, "feeling_provider", "novelai")
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    yield
    routing.set_aux_text_provider(None)


def test_without_setting_everything_stays_on_novelai() -> None:
    with routing.aux_text_scope():
        assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI


def test_only_aux_calls_to_novelai_move() -> None:
    routing.set_aux_text_provider("openrouter")
    # 印の無い呼び出し(本文)は NovelAI のまま
    assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI
    with routing.aux_text_scope():
        assert route_text_provider(Provider.NOVELAI) is Provider.OPENROUTER
        # もともと NovelAI 以外へ送る生成は変えない
        assert route_text_provider(Provider.SELFHOST) is Provider.SELFHOST
    assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI


def test_unconfigured_choice_does_not_reroute(monkeypatch) -> None:
    routing.set_aux_text_provider("openrouter")
    # 雛形のままのキーは未設定と見なし、勝手に別の送り先へは回さない
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "your_api_key_here")
    assert providers.aux_text_provider_options() == []
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI


def test_selfhost_needs_explicit_base_url(monkeypatch) -> None:
    assert "selfhost" not in providers.aux_text_provider_options()
    monkeypatch.setenv("LITELLM_BASE_URL", "http://127.0.0.1:4000")
    assert providers.aux_text_provider_options() == ["openrouter", "selfhost"]
    routing.set_aux_text_provider("selfhost")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.SELFHOST


@pytest.mark.asyncio
async def test_decorator_marks_only_the_call_inside() -> None:
    @routing.aux_text_generation
    async def planner() -> bool:
        return routing.in_aux_text_scope()

    assert await planner() is True
    assert routing.in_aux_text_scope() is False


class _Answer(BaseModel):
    value: int


@pytest.mark.asyncio
async def test_json_repair_is_an_aux_call() -> None:
    seen: list[bool] = []

    async def generate(_system: str, _user: str) -> str:
        seen.append(routing.in_aux_text_scope())
        return "not json" if len(seen) == 1 else '{"value": 1}'

    # 補助を別のプロバイダーへ移していれば、修復はそちらへ送られる
    routing.set_aux_text_provider("openrouter")
    result = await generate_validated(
        _Answer, generate=generate, system_prompt="s", user_prompt="u"
    )
    assert result.value == 1
    # 1 回目(本文側)は印なし、修復だけ補助の生成
    assert seen == [False, True]


@pytest.mark.asyncio
async def test_json_repair_is_skipped_when_it_would_go_to_novelai() -> None:
    calls: list[str] = []

    async def generate(_system: str, user: str) -> str:
        calls.append(user)
        return "not json"

    # NovelAI だけの構成: 修復は 1 回の操作の 2 回目の NovelAI の生成になるので送らない
    with pytest.raises(StructuredOutputError):
        await generate_validated(
            _Answer, generate=generate, system_prompt="s", user_prompt="u"
        )
    assert calls == ["u"]


class _FakeClient:
    def __init__(self, name: str, calls: list[str]) -> None:
        self._name = name
        self._calls = calls

    async def generate(self, *_args, **_kwargs):
        self._calls.append(self._name)
        return SimpleNamespace(content="tag", cost_usd=0.001)

    async def generate_text(self, *_args, **_kwargs):
        self._calls.append(self._name)
        return SimpleNamespace(content="tag", cost_usd=None)


def _patch_clients(monkeypatch, service: LLMService) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(
        service, "_client_for", lambda provider: _FakeClient(str(provider), calls)
    )
    monkeypatch.setattr(
        service, "_get_novelai_client", lambda: _FakeClient("novelai-direct", calls)
    )
    return calls


@pytest.mark.asyncio
async def test_llm_service_sends_aux_calls_to_the_chosen_provider(monkeypatch) -> None:
    service = LLMService()
    calls = _patch_clients(monkeypatch, service)
    routing.set_aux_text_provider("openrouter")

    await service.generate_feeling("s", "u")
    with routing.aux_text_scope():
        await service.generate_text("s", "u")
    # タグへの変換は印が無くても補助の生成
    await service.generate_novelai_image_prompt("ショートヘア")
    assert calls == ["novelai", "openrouter", "openrouter"]

    routing.set_aux_text_provider(None)
    calls.clear()
    await service.generate_novelai_image_prompt("ショートヘア")
    assert calls == ["novelai-direct"]


async def test_setting_persists_and_applies(isolated_db) -> None:
    current = await settings_service.get_user_settings()
    assert current["aux_text_provider"] == "default"

    updated = await settings_service.update_user_settings(
        aux_text_provider="openrouter"
    )
    assert updated["aux_text_provider"] == "openrouter"
    assert routing.aux_text_provider_setting() == "openrouter"

    # 設定の無い送り先は保存できない
    with pytest.raises(ValueError):
        await settings_service.update_user_settings(aux_text_provider="selfhost")
    assert (await settings_service.get_user_settings())[
        "aux_text_provider"
    ] == "openrouter"

    # 起動時の読み込みで保存値が戻る
    routing.set_aux_text_provider(None)
    await settings_service.load_generation_settings()
    assert routing.aux_text_provider_setting() == "openrouter"

    updated = await settings_service.update_user_settings(aux_text_provider="default")
    assert updated["aux_text_provider"] == "default"
    assert routing.aux_text_provider_setting() is None


def test_blocked_modes_follow_provider_setting_and_previous_behavior(
    monkeypatch,
) -> None:
    from gateway.services import novelai_generation_guard as guard

    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    try:
        # NovelAI だけ: 補助も本文も NovelAI なので、複数回呼ぶモードを全部止める
        # (キャラチャットは 1 回の操作で 1 回に作り直したので止めない)
        assert providers.novelai_text_blocked_modes() == [
            "game",
            "adventure",
            "memory",
            "salon",
            "hakoniwa",
        ]
        # 補助を OpenRouter へ移すと、本文が 1 回のモードは使える
        routing.set_aux_text_provider("openrouter")
        assert providers.novelai_text_blocked_modes() == [
            "salon",
            "hakoniwa",
        ]
        # 本文も NovelAI 以外なら、何も止めない
        monkeypatch.setattr(providers.settings, "feeling_provider", "openrouter")
        assert providers.novelai_text_blocked_modes() == []
        # 以前の動きを ON にすると何も止めない
        guard.set_novelai_auto_generation(True)
        assert providers.novelai_text_blocked_modes() == []
    finally:
        guard.set_novelai_auto_generation(False)


def test_nothing_is_blocked_without_novelai_text(monkeypatch) -> None:
    monkeypatch.setattr(providers.settings, "image_provider", "selfhost")
    monkeypatch.setattr(providers.settings, "feeling_provider", "selfhost")
    assert providers.novelai_text_blocked_modes() == []
