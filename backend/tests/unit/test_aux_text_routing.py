"""補助の文章生成の送り先(設定画面「補助の文章生成」)のテスト。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel
from sqlalchemy import text

from gateway.services import aux_text_routing as routing
from gateway.services import lmstudio_config, providers, secret_box
from gateway.services.llm_json import StructuredOutputError, generate_validated
from gateway.services.llm_service import LLMService
from gateway.services.lmstudio_config import LMStudioConfigError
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


def test_nanogpt_text_setup_keeps_novelai_for_pictures_only(monkeypatch) -> None:
    # 絵だけ NovelAI で描く構成(文章は NanoGPT)。画像が NovelAI のために NovelAI の
    # 文章 API へ向かう補助の生成(絵のタグづくり・判定)も NanoGPT で行う
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    monkeypatch.setattr(providers.settings, "image_description_provider", "novelai")
    monkeypatch.setattr(providers.settings, "feeling_provider", "nanogpt")

    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NANOGPT
    with routing.aux_text_scope():
        assert route_text_provider(Provider.NOVELAI) is Provider.NANOGPT
    # 「補助の文章生成」で別の送り先を選んでいても、文章の送り先に従う
    routing.set_aux_text_provider("openrouter")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NANOGPT
    # 印の無い NovelAI の文章生成(Prompt Expander)は NovelAI のまま
    assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI

    # NovelAI へ文章を送らないので、文章の制限は無く、絵だけ 1 クリック 1 枚
    assert providers.novelai_text_in_use() is False
    assert providers.novelai_main_text_limited() is False
    assert providers.novelai_aux_text_limited() is False
    assert providers.novelai_tag_text_limited() is False
    assert providers.novelai_judge_text_limited() is False
    assert providers.novelai_text_blocked_modes() == []
    assert providers.drawing_needs_click() is True
    assert providers.image_prompt_chain_enabled() is True
    assert providers.nanogpt_in_use() is True


def test_other_text_providers_keep_the_tag_text_on_novelai(monkeypatch) -> None:
    # 文章が OpenRouter・自分のサーバーで絵が NovelAI の構成は、これまでどおり
    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    monkeypatch.setattr(providers.settings, "image_description_provider", "novelai")
    for text_provider in ("openrouter", "selfhost"):
        monkeypatch.setattr(providers.settings, "feeling_provider", text_provider)
        assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
        assert providers.novelai_text_in_use() is True
        assert providers.novelai_tag_text_limited() is True


def test_selfhost_needs_explicit_base_url(monkeypatch) -> None:
    assert "selfhost" not in providers.aux_text_provider_options()
    monkeypatch.setenv("LITELLM_BASE_URL", "http://127.0.0.1:4000")
    assert providers.aux_text_provider_options() == ["openrouter", "selfhost"]
    routing.set_aux_text_provider("selfhost")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.SELFHOST


def test_lmstudio_reroutes_only_after_setup(monkeypatch) -> None:
    routing.set_aux_text_provider("lmstudio")
    # 選んだだけ(準備の前)では補助も NovelAI のまま
    assert "lmstudio" not in providers.aux_text_provider_options()
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI

    # 別の PC で URL が未入力なら、モデルがあっても設定済みにならない
    lmstudio_config.set_lmstudio_config(mode="remote", model="google/gemma-4-e4b")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI

    lmstudio_config.set_lmstudio_config(mode="local", model="google/gemma-4-e4b")
    monkeypatch.setenv("LITELLM_BASE_URL", "http://127.0.0.1:4000")
    assert providers.aux_text_provider_options() == [
        "openrouter",
        "lmstudio",
        "selfhost",
    ]
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.LMSTUDIO
    # 印の無い呼び出し(本文)は NovelAI のまま
    assert route_text_provider(Provider.NOVELAI) is Provider.NOVELAI


def test_lmstudio_setup_alone_does_not_reroute() -> None:
    # 準備が済んでいても、送り先に選んでいなければ使わない
    lmstudio_config.set_lmstudio_config(mode="local", model="google/gemma-4-e4b")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
    routing.set_aux_text_provider("openrouter")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.OPENROUTER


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

    # 選べない値は保存できない
    with pytest.raises(ValueError):
        await settings_service.update_user_settings(aux_text_provider="novelai")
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


@pytest.mark.parametrize("provider", ["openrouter", "selfhost"])
async def test_config_file_providers_can_be_chosen_before_setup(
    isolated_db, monkeypatch, provider: str
) -> None:
    """設定ファイルに書く前でも選んでおける。書くまでは補助も NovelAI で行う。"""
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "")
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    monkeypatch.setattr(providers.settings, "feeling_provider", "novelai")
    assert provider not in providers.aux_text_provider_options()

    updated = await settings_service.update_user_settings(aux_text_provider=provider)

    assert updated["aux_text_provider"] == provider
    assert routing.aux_text_provider_setting() == provider
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
    # 回していないあいだは、NovelAI の文章の方針も「NovelAI のまま」と同じに扱う
    assert providers.novelai_aux_text_limited() == _limited_with_default()


def _limited_with_default() -> bool:
    previous = routing.aux_text_provider_setting()
    routing.set_aux_text_provider(None)
    try:
        return providers.novelai_aux_text_limited()
    finally:
        routing.set_aux_text_provider(previous)


def test_details_show_models_without_the_api_key(monkeypatch) -> None:
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "sk-or-secret")
    monkeypatch.setattr(providers.settings, "openrouter_llm_model", "x-ai/grok-4.3")
    monkeypatch.setattr(providers.settings, "litellm_base_url", "http://127.0.0.1:4000")
    monkeypatch.setattr(providers.settings, "litellm_llm_model", "model-a")
    monkeypatch.setattr(providers.settings, "litellm_feeling_model", "model-a")

    details = providers.aux_text_provider_details()

    assert details["openrouter"] == {"models": ["x-ai/grok-4.3"]}
    # 同じモデルは 1 つにまとめる
    assert details["selfhost"] == {
        "base_url": "http://127.0.0.1:4000",
        "models": ["model-a"],
    }
    assert "sk-or-secret" not in str(details)


async def test_lmstudio_can_be_chosen_before_setup(isolated_db) -> None:
    updated = await settings_service.update_user_settings(aux_text_provider="lmstudio")
    assert updated["aux_text_provider"] == "lmstudio"
    assert routing.aux_text_provider_setting() == "lmstudio"
    # 準備が済むまでは補助も NovelAI へ向く
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI

    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")
    assert route_text_provider(Provider.NOVELAI, aux=True) is Provider.LMSTUDIO


def _stored_lmstudio_api_key(db) -> str | None:
    with db.sync_factory() as session:
        return session.execute(text("SELECT lmstudio_api_key FROM users")).scalar_one()


async def test_lmstudio_settings_persist_without_exposing_the_token(
    isolated_db,
) -> None:
    current = await settings_service.get_user_settings()
    assert current["lmstudio_mode"] == "local"
    assert current["lmstudio_base_url"] == ""
    assert current["lmstudio_model"] == ""
    assert current["lmstudio_api_key_set"] is False

    updated = await settings_service.update_user_settings(
        lmstudio_mode="remote",
        lmstudio_base_url="192.168.11.112:1234/v1/",
        lmstudio_api_key="  sk-lm-secret-token  ",
    )
    # URL は保存する形に直る。トークンは有無だけ返す
    assert updated["lmstudio_mode"] == "remote"
    assert updated["lmstudio_base_url"] == "http://192.168.11.112:1234"
    assert updated["lmstudio_api_key_set"] is True
    assert "sk-lm-secret-token" not in str(updated)
    assert "lmstudio_api_key" not in updated
    assert lmstudio_config.lmstudio_api_key() == "sk-lm-secret-token"
    assert lmstudio_config.lmstudio_base_url() == "http://192.168.11.112:1234"
    # DB には暗号化した形で入る(空白を除いた値を暗号化する)
    stored = _stored_lmstudio_api_key(isolated_db)
    assert secret_box.is_encrypted(stored)
    assert "sk-lm-secret-token" not in stored
    assert secret_box.decrypt_secret(stored) == "sk-lm-secret-token"

    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")
    assert lmstudio_config.lmstudio_text_configured() is True

    # 起動時の読み込みで、つなぎ先とトークンが戻る
    lmstudio_config.set_lmstudio_config()
    await settings_service.load_generation_settings()
    assert lmstudio_config.lmstudio_config() == lmstudio_config.LMStudioConfig(
        mode="remote",
        base_url="http://192.168.11.112:1234",
        model="google/gemma-4-e4b",
        api_key="sk-lm-secret-token",
    )

    # 関係のない設定の保存では変わらない
    await settings_service.update_user_settings(language="en")
    assert lmstudio_config.lmstudio_text_configured() is True

    # 空文字でトークンを消せる
    cleared = await settings_service.update_user_settings(lmstudio_api_key="")
    assert cleared["lmstudio_api_key_set"] is False
    assert lmstudio_config.lmstudio_api_key() == ""
    assert _stored_lmstudio_api_key(isolated_db) is None


async def test_plain_token_saved_before_encryption_is_encrypted_at_startup(
    isolated_db,
) -> None:
    await settings_service.update_user_settings(lmstudio_api_key="sk-lm-old-token")
    # 暗号化を入れる前の版が保存した平文に戻す
    with isolated_db.sync_factory() as session:
        session.execute(text("UPDATE users SET lmstudio_api_key = 'sk-lm-old-token'"))
        session.commit()
    lmstudio_config.set_lmstudio_config()

    await settings_service.load_generation_settings()

    # 平文のままでも読めて、保存値は暗号化した形へ直る
    assert lmstudio_config.lmstudio_api_key() == "sk-lm-old-token"
    stored = _stored_lmstudio_api_key(isolated_db)
    assert secret_box.is_encrypted(stored)
    assert secret_box.decrypt_secret(stored) == "sk-lm-old-token"
    current = await settings_service.get_user_settings()
    assert current["lmstudio_api_key_set"] is True

    # 次の起動では、そのまま読める
    lmstudio_config.set_lmstudio_config()
    await settings_service.load_generation_settings()
    assert lmstudio_config.lmstudio_api_key() == "sk-lm-old-token"
    assert _stored_lmstudio_api_key(isolated_db) == stored


async def test_token_is_unset_when_the_key_file_is_lost(isolated_db) -> None:
    await settings_service.update_user_settings(lmstudio_api_key="sk-lm-secret-token")
    # DB だけを写し、鍵ファイルを持ってこなかった場合
    (isolated_db.path.parent / secret_box.SECRET_KEY_FILE_NAME).unlink()
    lmstudio_config.set_lmstudio_config()

    await settings_service.load_generation_settings()

    assert lmstudio_config.lmstudio_api_key() == ""
    assert lmstudio_config.lmstudio_api_key_source() == "none"
    current = await settings_service.get_user_settings()
    assert current["lmstudio_api_key_set"] is False

    # 入れ直せば、新しい鍵ファイルで保存される
    updated = await settings_service.update_user_settings(
        lmstudio_api_key="sk-lm-new-token"
    )
    assert updated["lmstudio_api_key_set"] is True
    assert lmstudio_config.lmstudio_api_key() == "sk-lm-new-token"


async def test_nsfw_mode_is_mirrored_for_the_lmstudio_adult_content_note(
    isolated_db,
) -> None:
    assert lmstudio_config.lmstudio_adult_content() is False

    await settings_service.update_user_settings(nsfw_mode=True)
    assert lmstudio_config.lmstudio_adult_content() is True

    # つなぎ先の保存では変わらない
    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")
    assert lmstudio_config.lmstudio_adult_content() is True

    # 起動時の読み込みで保存値が戻る
    lmstudio_config.set_lmstudio_adult_content(False)
    await settings_service.load_generation_settings()
    assert lmstudio_config.lmstudio_adult_content() is True

    await settings_service.update_user_settings(nsfw_mode=False)
    assert lmstudio_config.lmstudio_adult_content() is False


async def test_changing_the_destination_clears_the_prepared_model(
    isolated_db,
) -> None:
    await settings_service.update_user_settings(
        lmstudio_mode="remote", lmstudio_base_url="http://192.168.11.112:1234"
    )
    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")

    # 同じ URL の保存(表記ちがい)では消さない
    same = await settings_service.update_user_settings(
        lmstudio_mode="remote", lmstudio_base_url="http://192.168.11.112:1234/"
    )
    assert same["lmstudio_model"] == "google/gemma-4-e4b"

    # URL を変えたら準備し直し
    moved = await settings_service.update_user_settings(
        lmstudio_base_url="http://192.168.11.113:1234"
    )
    assert moved["lmstudio_model"] == ""
    assert lmstudio_config.lmstudio_text_configured() is False

    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")
    # 場所を変えても準備し直し
    switched = await settings_service.update_user_settings(lmstudio_mode="local")
    assert switched["lmstudio_model"] == ""
    # 別の PC の URL は残す(戻したときに入れ直さずに済む)
    assert switched["lmstudio_base_url"] == "http://192.168.11.113:1234"

    await settings_service.update_user_settings(lmstudio_model="google/gemma-4-e4b")
    # 「この PC」のあいだは、URL を書き換えてもつなぎ先は変わらないので消さない
    kept = await settings_service.update_user_settings(
        lmstudio_base_url="http://192.168.11.114:1234"
    )
    assert kept["lmstudio_model"] == "google/gemma-4-e4b"


async def test_invalid_lmstudio_url_is_not_saved(isolated_db) -> None:
    await settings_service.update_user_settings(
        lmstudio_mode="remote", lmstudio_base_url="http://192.168.11.112:1234"
    )
    with pytest.raises(LMStudioConfigError) as raised:
        await settings_service.update_user_settings(
            lmstudio_base_url="https://api.example.com/v1", language="en"
        )
    assert raised.value.code == "lmstudio_url_not_local"

    current = await settings_service.get_user_settings()
    assert current["lmstudio_base_url"] == "http://192.168.11.112:1234"
    # 同じ要求のほかの項目も保存しない
    assert current["language"] == "ja"
    assert lmstudio_config.lmstudio_base_url() == "http://192.168.11.112:1234"


@pytest.mark.usefixtures("previous_behavior_available")
def test_blocked_modes_follow_provider_setting_and_previous_behavior(
    monkeypatch,
) -> None:
    from gateway.services import novelai_generation_guard as guard

    monkeypatch.setattr(providers.settings, "image_provider", "novelai")
    try:
        # NovelAI だけ: まとめて何回も文章を作る好みメモリの生成だけを止める
        # (キャラチャット・通常プレイ・TSFシナリオ・サロン経営・箱庭は 1 回の操作で
        # 1 回に作り直したので止めない)
        assert providers.novelai_text_blocked_modes() == ["memory"]
        # 補助を OpenRouter へ移すと、何も止めない
        routing.set_aux_text_provider("openrouter")
        assert providers.novelai_text_blocked_modes() == []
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
