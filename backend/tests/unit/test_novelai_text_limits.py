"""NovelAI の文章の制限(1 回の操作で 1 回まで)の判定と、テスト用の代役。"""

from __future__ import annotations

import pytest

from gateway.services import aux_text_routing as routing
from gateway.services import novelai_generation_guard as guard
from gateway.services import providers
from gateway.services.llm_service import LLMServiceError, llm_service
from gateway.services.providers import (
    drawing_needs_click,
    novelai_aux_text_limited,
    novelai_main_text_limited,
    novelai_tag_text_limited,
    override_text_limits,
    text_attempts,
)


def _limits() -> tuple[bool, bool, bool]:
    return (
        novelai_main_text_limited(),
        novelai_aux_text_limited(),
        novelai_tag_text_limited(),
    )


def test_nothing_is_limited_without_novelai() -> None:
    assert _limits() == (False, False, False)
    assert text_attempts(3) == 3
    assert text_attempts(3, aux=True) == 3
    assert drawing_needs_click() is False


def test_novelai_only_limits_everything(novelai_only) -> None:
    assert _limits() == (True, True, True)
    assert text_attempts(3) == 1
    assert text_attempts(3, aux=True) == 1


def test_moving_aux_text_lifts_the_aux_and_tag_limits(
    novelai_only, monkeypatch
) -> None:
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")
    routing.set_aux_text_provider("openrouter")

    # 本文は NovelAI のままなので、本文のやり直しは 1 回のまま
    assert _limits() == (True, False, False)
    assert text_attempts(3) == 1
    assert text_attempts(3, aux=True) == 3


def test_unconfigured_aux_choice_does_not_lift_the_limit(novelai_only) -> None:
    # 選んだ送り先の設定が無ければ補助も NovelAI へ向くので、制限は変わらない
    routing.set_aux_text_provider("openrouter")
    assert _limits() == (True, True, True)


def test_lmstudio_lifts_the_aux_limits_only_after_setup(novelai_only) -> None:
    from gateway.services import lmstudio_config

    routing.set_aux_text_provider("lmstudio")
    # 選んだだけでは変わらない
    assert _limits() == (True, True, True)
    assert providers.novelai_text_blocked_modes() == ["memory"]

    # 準備でモデルが決まると、補助とタグづくりの制限が外れる
    lmstudio_config.set_lmstudio_config(mode="local", model="google/gemma-4-e4b")
    assert _limits() == (True, False, False)
    assert text_attempts(3, aux=True) == 3
    assert providers.novelai_text_blocked_modes() == []


def test_tag_conversion_is_limited_even_when_text_is_elsewhere(
    novelai_only, monkeypatch
) -> None:
    # 文章は OpenRouter でも、画像が NovelAI ならタグへの変換は NovelAI の文章 API
    monkeypatch.setattr(providers.settings, "feeling_provider", "openrouter")
    assert _limits() == (False, False, True)

    monkeypatch.setattr(providers.settings, "image_description_provider", "selfhost")
    assert _limits() == (False, False, False)


def test_novelai_text_with_other_images_limits_text_only(
    novelai_only, monkeypatch
) -> None:
    monkeypatch.setattr(providers.settings, "image_provider", "selfhost")
    assert _limits() == (True, True, False)


@pytest.mark.usefixtures("previous_behavior_available")
def test_previous_behavior_lifts_every_limit(novelai_only) -> None:
    guard.set_novelai_auto_generation(True)
    assert _limits() == (False, False, False)
    assert text_attempts(3) == 3
    assert text_attempts(3, aux=True) == 3
    assert drawing_needs_click() is False


def test_drawing_needs_click_for_novelai_images_or_limited_tag_making(
    novelai_only, monkeypatch
) -> None:
    assert drawing_needs_click() is True

    # 画像が NovelAI 以外でも、タグづくりが NovelAI の文章へ向かうなら 1 枚ずつ
    monkeypatch.setattr(providers.settings, "image_provider", "selfhost")
    assert drawing_needs_click() is True

    # 補助を別のプロバイダーへ移せば、続けて描ける
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")
    routing.set_aux_text_provider("openrouter")
    assert drawing_needs_click() is False

    # 画像が NovelAI なら、補助を移していても 1 枚ずつ
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    assert drawing_needs_click() is True


def test_override_fixes_only_the_named_limits(novelai_only) -> None:
    with override_text_limits(aux=False):
        assert _limits() == (True, False, True)
        with override_text_limits(main=False):
            # 内側は外側の指定を引き継ぐ
            assert novelai_main_text_limited() is False
            assert novelai_aux_text_limited() is False
        assert _limits() == (True, False, True)
    assert _limits() == (True, True, True)


def test_override_can_turn_limits_on_without_novelai() -> None:
    with override_text_limits(main=True, aux=True, tag=True):
        assert _limits() == (True, True, True)
        assert text_attempts(3) == 1
    assert _limits() == (False, False, False)


async def test_fake_novelai_counts_every_send(
    novelai_only, novelai_text_attempts
) -> None:
    fake = novelai_text_attempts
    fake.queue("最初の返事", "二つ目の返事")

    first = await llm_service.generate_feeling("system 1", "user 1")
    chunks = [
        chunk
        async for chunk in llm_service.generate_feeling_stream("system 2", "user 2")
    ]
    third = await llm_service.generate_text("system 3", "user 3")

    assert first.content == "最初の返事"
    assert "".join(chunks) == "二つ目の返事"
    # 台本が尽きたら既定の返事
    assert third.content == "ok"
    assert fake.attempts == 3
    assert fake.prompts == [
        ("system 1", "user 1"),
        ("system 2", "user 2"),
        ("system 3", "user 3"),
    ]

    fake.reset()
    assert fake.attempts == 0
    assert fake.prompts == []


async def test_fake_novelai_streams_in_small_pieces(
    novelai_only, novelai_text_attempts
) -> None:
    fake = novelai_text_attempts
    fake.chunk_size = 3
    fake.queue("あいうえおかきく")

    chunks = [chunk async for chunk in llm_service.generate_feeling_stream("s", "u")]
    assert chunks == ["あいう", "えおか", "きく"]


async def test_fake_novelai_counts_tag_conversion_and_failures(
    novelai_only, novelai_text_attempts
) -> None:
    import httpx

    fake = novelai_text_attempts
    fake.queue("1girl, short hair", httpx.ReadTimeout("timeout"))

    tags = await llm_service.generate_novelai_image_prompt("ショートヘアにする")
    assert tags
    with pytest.raises(LLMServiceError):
        await llm_service.generate_feeling("s", "u")
    # 失敗した送信も 1 回として数える
    assert fake.attempts == 2


async def test_fake_novelai_refuses_other_destinations(
    novelai_only, novelai_text_attempts, monkeypatch
) -> None:
    monkeypatch.setattr(providers.settings, "feeling_provider", "openrouter")
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")

    with pytest.raises(AssertionError):
        await llm_service.generate_feeling("s", "u")
    assert novelai_text_attempts.attempts == 0


@pytest.mark.usefixtures("previous_behavior_available")
def test_settings_api_reports_the_limits(novelai_only, monkeypatch) -> None:
    import importlib

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from tests.support.stubs import StubSettingsService

    # gateway.routes は同名の APIRouter を公開しているため、モジュールは名前で読み込む
    settings_router = importlib.import_module("gateway.routes.settings_router")
    app = FastAPI()
    app.include_router(settings_router.router, prefix="/api")
    monkeypatch.setattr(
        settings_router,
        "settings_service",
        StubSettingsService(
            {"nsfw_mode": False, "difficulty": "normal", "language": "ja"}
        ),
    )

    with TestClient(app) as client:
        limited = client.get("/api/settings/user").json()
        # 補助を別のプロバイダーへ移すと、補助の制限だけ外れる
        monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-test")
        routing.set_aux_text_provider("openrouter")
        aux_moved = client.put("/api/settings/user", json={"language": "ja"}).json()
        guard.set_novelai_auto_generation(True)
        previous = client.get("/api/settings/user").json()

    assert limited["novelai_main_text_limited"] is True
    assert limited["novelai_aux_text_limited"] is True
    assert aux_moved["novelai_main_text_limited"] is True
    assert aux_moved["novelai_aux_text_limited"] is False
    assert previous["novelai_main_text_limited"] is False
    assert previous["novelai_aux_text_limited"] is False
