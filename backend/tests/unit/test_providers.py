"""services/providers.py: プロバイダー判定の正規化と設定への追従。"""

from __future__ import annotations

import json

from gateway.services import nanogpt_config
from gateway.services.providers import (
    JEV_TARGETS,
    KNOWN_PROVIDERS,
    DecisionTransport,
    Provider,
    cost_tracking_enabled,
    image_edit_supported,
    image_prompt_chain_enabled,
    jev_judge_enabled,
    jev_live,
    nanogpt_image_in_use,
    nanogpt_in_use,
    nanogpt_text_configured,
    nanogpt_text_in_use,
    normalize_provider,
    resolve_decision_transport,
    resolve_image_description_provider,
    resolve_image_provider,
    resolve_text_provider,
)
from gateway.settings.config import settings


def test_known_values_are_accepted_case_insensitively() -> None:
    assert KNOWN_PROVIDERS == ("selfhost", "openrouter", "novelai", "nanogpt")
    assert normalize_provider("NanoGPT") is Provider.NANOGPT
    assert normalize_provider("NovelAI") is Provider.NOVELAI
    assert normalize_provider(" openrouter ") is Provider.OPENROUTER
    assert normalize_provider(Provider.SELFHOST) is Provider.SELFHOST


def test_unknown_or_empty_values_fall_back_to_default() -> None:
    assert normalize_provider("comfyui") is Provider.SELFHOST
    assert normalize_provider("") is Provider.SELFHOST
    assert normalize_provider(None) is Provider.SELFHOST
    assert normalize_provider("openai", default=Provider.NOVELAI) is Provider.NOVELAI


def test_resolvers_follow_settings_and_prefer_overrides(monkeypatch) -> None:
    monkeypatch.setattr(settings, "image_provider", "OpenRouter")
    monkeypatch.setattr(settings, "feeling_provider", "novelai")
    monkeypatch.setattr(settings, "image_description_provider", "bogus")

    assert resolve_image_provider() is Provider.OPENROUTER
    assert resolve_text_provider() is Provider.NOVELAI
    assert resolve_image_description_provider() is Provider.SELFHOST

    assert resolve_image_provider("novelai") is Provider.NOVELAI
    assert resolve_text_provider("selfhost") is Provider.SELFHOST
    # 空の上書きは設定値へ戻る
    assert resolve_text_provider("") is Provider.NOVELAI


def test_provider_behaves_like_its_string_value() -> None:
    assert Provider.NOVELAI == "novelai"
    assert f"{Provider.NOVELAI}" == "novelai"
    assert json.dumps({"provider": Provider.NOVELAI}) == '{"provider": "novelai"}'
    assert Provider.NOVELAI in ("selfhost", "openrouter", "novelai")


def test_jev_is_not_part_of_the_generation_provider_axis() -> None:
    # Jev はテキストを生成せず chat/completions でも呼べないため Provider には入れない
    assert "jev" not in KNOWN_PROVIDERS
    assert normalize_provider("jev") is Provider.SELFHOST


def test_lmstudio_is_not_a_main_provider(monkeypatch) -> None:
    # LM Studio は補助の文章生成の送り先にだけ使う。環境変数では選べない
    assert Provider.LMSTUDIO == "lmstudio"
    assert "lmstudio" not in KNOWN_PROVIDERS
    assert normalize_provider("lmstudio") is Provider.SELFHOST
    assert normalize_provider(Provider.LMSTUDIO) is Provider.SELFHOST

    monkeypatch.setattr(settings, "feeling_provider", "lmstudio")
    monkeypatch.setattr(settings, "image_provider", "lmstudio")
    monkeypatch.setattr(settings, "image_description_provider", "lmstudio")
    assert resolve_text_provider() is Provider.SELFHOST
    assert resolve_image_provider() is Provider.SELFHOST
    assert resolve_image_description_provider() is Provider.SELFHOST


def test_decision_transport_normalizes_and_defaults_to_off(monkeypatch) -> None:
    monkeypatch.setattr(settings, "jev_provider", " OpenRouter ")
    assert resolve_decision_transport() is DecisionTransport.OPENROUTER

    monkeypatch.setattr(settings, "jev_provider", "typesafe")
    assert resolve_decision_transport() is DecisionTransport.TYPESAFE

    monkeypatch.setattr(settings, "jev_provider", "NanoGPT")
    assert resolve_decision_transport() is DecisionTransport.NANOGPT

    monkeypatch.setattr(settings, "jev_provider", "bogus")
    assert resolve_decision_transport() is DecisionTransport.OFF

    monkeypatch.setattr(settings, "jev_provider", "")
    assert resolve_decision_transport() is DecisionTransport.OFF


def test_api_key_alone_never_enables_jev(monkeypatch) -> None:
    # 開発者は複数プロバイダーのキーを .env に持つ。キーの存在は利用の根拠にしない
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-openrouter")
    monkeypatch.setattr(settings, "typesafe_api_key", "ts-key")
    monkeypatch.setattr(settings, "jev_provider", "off")
    assert jev_judge_enabled() is False

    monkeypatch.setattr(settings, "jev_provider", "openrouter")
    assert jev_judge_enabled() is True

    # 明示的に選んでも、その経路のキーが無ければ使わない
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    assert jev_judge_enabled() is False

    monkeypatch.setattr(settings, "jev_provider", "typesafe")
    assert jev_judge_enabled() is True
    monkeypatch.setattr(settings, "typesafe_api_key", "")
    assert jev_judge_enabled() is False

    # NanoGPT 経由は NANOGPT_API_KEY を使う。雛形のままの値は未設定として扱う
    monkeypatch.setattr(settings, "jev_provider", "nanogpt")
    assert jev_judge_enabled() is False
    monkeypatch.setattr(settings, "nanogpt_api_key", "your_api_key_here")
    assert jev_judge_enabled() is False
    monkeypatch.setattr(settings, "nanogpt_api_key", "sk-nano")
    assert jev_judge_enabled() is True
    # キーがあっても、選んでいなければ使わない
    monkeypatch.setattr(settings, "jev_provider", "off")
    assert jev_judge_enabled() is False


def test_live_targets_default_to_shadow(monkeypatch) -> None:
    monkeypatch.setattr(settings, "jev_live_targets", "")
    assert all(not jev_live(target) for target in JEV_TARGETS)

    monkeypatch.setattr(settings, "jev_live_targets", "all")
    assert all(jev_live(target) for target in JEV_TARGETS)

    monkeypatch.setattr(settings, "jev_live_targets", " congruence , tags ")
    assert jev_live("congruence") is True
    assert jev_live("tags") is True
    assert jev_live("chat_lookup") is False


def test_cost_tracking_includes_the_judge(monkeypatch) -> None:
    monkeypatch.setattr(settings, "image_provider", "novelai")
    monkeypatch.setattr(settings, "feeling_provider", "novelai")
    monkeypatch.setattr(settings, "image_description_provider", "selfhost")
    monkeypatch.setattr(settings, "jev_provider", "off")
    assert cost_tracking_enabled() is False

    # 生成はすべて NovelAI/selfhost でも、判定が OpenRouter なら課金が発生する
    monkeypatch.setattr(settings, "jev_provider", "openrouter")
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-openrouter")
    assert cost_tracking_enabled() is True

    monkeypatch.setattr(settings, "jev_provider", "off")
    monkeypatch.setattr(settings, "feeling_provider", "openrouter")
    assert cost_tracking_enabled() is True


def test_judge_on_nanogpt_shows_nanogpt_usage_not_the_turn_cost(monkeypatch) -> None:
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(settings, name, "novelai")
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-openrouter")
    monkeypatch.setattr(settings, "jev_provider", "nanogpt")

    # キーが無ければ判定は呼ばれないので、どちらにも数えない
    assert nanogpt_in_use() is False
    assert cost_tracking_enabled() is False

    # 生成がすべて NovelAI でも、判定は NanoGPT の入力トークンの枠を使う。
    # 利用量と請求額は NanoGPT の利用状況に出し、ターンごとの料金には載せない
    monkeypatch.setattr(settings, "nanogpt_api_key", "sk-nano")
    assert nanogpt_in_use() is True
    assert cost_tracking_enabled() is False

    # 判定がほかの経路なら、NanoGPT は使っていない
    monkeypatch.setattr(settings, "jev_provider", "openrouter")
    assert nanogpt_in_use() is False
    assert cost_tracking_enabled() is True


def test_nanogpt_is_configured_only_with_a_real_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "nanogpt_api_key", "")
    assert nanogpt_text_configured() is False
    # 配布用の雛形のままの値は未設定として扱う
    monkeypatch.setattr(settings, "nanogpt_api_key", "your_api_key_here")
    assert nanogpt_text_configured() is False
    monkeypatch.setattr(settings, "nanogpt_api_key", "sk-nano")
    assert nanogpt_text_configured() is True


def test_nanogpt_in_use_follows_every_generation_role(monkeypatch) -> None:
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(settings, name, "novelai")
    assert nanogpt_in_use() is False

    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(settings, name, "nanogpt")
        assert nanogpt_in_use() is True
        monkeypatch.setattr(settings, name, "novelai")


def test_nanogpt_image_in_use_follows_only_the_image_provider(monkeypatch) -> None:
    monkeypatch.setattr(settings, "image_provider", "novelai")
    for name in ("feeling_provider", "image_description_provider"):
        monkeypatch.setattr(settings, name, "nanogpt")
    assert nanogpt_in_use() is True
    assert nanogpt_image_in_use() is False

    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    assert nanogpt_image_in_use() is True


def test_nanogpt_text_in_use_follows_only_the_text_provider(monkeypatch) -> None:
    # 絵だけ NovelAI で描く構成も、文章は NanoGPT で生成している
    monkeypatch.setattr(settings, "image_provider", "novelai")
    monkeypatch.setattr(settings, "image_description_provider", "novelai")
    monkeypatch.setattr(settings, "feeling_provider", "nanogpt")
    assert nanogpt_text_in_use() is True
    assert nanogpt_image_in_use() is False

    # 文章が NovelAI なら、画像が NanoGPT でも数えない
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    monkeypatch.setattr(settings, "feeling_provider", "novelai")
    assert nanogpt_text_in_use() is False


def test_nanogpt_does_not_turn_on_the_openrouter_cost_tracking(monkeypatch) -> None:
    # 料金の集計は OpenRouter の請求額のためのもの。NanoGPT の換算額は別の台帳で持つ
    for name in ("image_provider", "feeling_provider", "image_description_provider"):
        monkeypatch.setattr(settings, name, "nanogpt")
    monkeypatch.setattr(settings, "jev_provider", "")

    assert cost_tracking_enabled() is False


def test_prompt_chain_follows_the_image_setup(monkeypatch) -> None:
    monkeypatch.setattr(settings, "image_provider", "novelai")
    monkeypatch.setattr(settings, "image_description_provider", "novelai")
    assert image_prompt_chain_enabled() is True
    assert image_edit_supported() is True

    # 画像の説明を別に持つ NovelAI・OpenRouter・セルフホストは、絵を説明させて描き変える
    monkeypatch.setattr(settings, "image_description_provider", "openrouter")
    assert image_prompt_chain_enabled() is False
    for provider in ("openrouter", "selfhost"):
        monkeypatch.setattr(settings, "image_provider", provider)
        assert image_prompt_chain_enabled() is False
        assert image_edit_supported() is True

    # NanoGPT は画像モデルしだい。描き変えられるのは Qwen Image だけ
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    for model in ("chroma", "z-image-turbo", "hidream"):
        nanogpt_config.set_nanogpt_config(image_model=model)
        assert image_prompt_chain_enabled() is True
        assert image_edit_supported() is False
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")
    assert image_prompt_chain_enabled() is False
    assert image_edit_supported() is True
