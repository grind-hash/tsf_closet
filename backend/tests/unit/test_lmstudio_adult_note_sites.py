"""成人向けの文(LMSTUDIO_ADULT_CONTENT_NOTE)を足す対象の生成が、スコープで囲まれていること。

文を実際に足すのは LM Studio へ送るときだけ(test_llm_dispatch.py で確かめている)。
ここでは、画像用のタグへ変換する各生成が lmstudio_adult_note_scope の中で行われ、
抜けたあとは対象でなくなることを確かめる。
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from gateway.services import aux_text_routing, lmstudio_config
from gateway.services import character_chat_service as chat_module
from gateway.services import game_service as game_module
from gateway.services import hakoniwa_generation as hakoniwa
from gateway.services.character_chat_service import CharacterChatService
from gateway.services.game_service import GameService
from gateway.services.llm_service import LLMService


@pytest.fixture
def wanted() -> list[bool]:
    """生成のたびに「成人向けの文を足す対象か」を記録する入れ物。設定は ON にしておく。"""
    lmstudio_config.set_lmstudio_adult_content(True)
    return []


def _assert_scoped(wanted: list[bool], calls: int = 1) -> None:
    assert wanted == [True] * calls
    # 抜けたあとの生成は対象にならない
    assert lmstudio_config.lmstudio_adult_note_wanted() is False


@pytest.mark.asyncio
async def test_normal_play_tag_conversion_is_scoped(monkeypatch, wanted) -> None:
    service = LLMService()

    class _Client:
        async def generate(self, system_prompt, user_prompt, **_kwargs):
            wanted.append(lmstudio_config.lmstudio_adult_note_wanted())
            return SimpleNamespace(content="1girl, maid", cost_usd=None)

    monkeypatch.setattr(service, "_client_for", lambda _provider: _Client())
    lmstudio_config.set_lmstudio_config(mode="local", model="google/gemma-4-e4b")
    aux_text_routing.set_aux_text_provider("lmstudio")
    try:
        await service.generate_novelai_image_prompt("メイド服", nsfw_mode=True)
    finally:
        aux_text_routing.set_aux_text_provider(None)

    _assert_scoped(wanted)


@pytest.mark.asyncio
async def test_normal_play_edit_prompts_are_scoped(monkeypatch, wanted) -> None:
    async def generate_text(**_kwargs):
        wanted.append(lmstudio_config.lmstudio_adult_note_wanted())
        return SimpleNamespace(content="tags", provider="lmstudio", cost_usd=None)

    monkeypatch.setattr(game_module.llm_service, "generate_text", generate_text)
    service = GameService()

    await service._generate_image_only_edit_prompt("メイド服", "current look")
    await service._generate_reality_edit_prompt(
        "メイド服", "current look", use_memory=False
    )

    _assert_scoped(wanted, calls=2)


@pytest.mark.asyncio
async def test_character_chat_appearance_change_is_scoped(
    isolated_db, monkeypatch, wanted
) -> None:
    async def generate_text(system, user, **_kwargs):
        wanted.append(lmstudio_config.lmstudio_adult_note_wanted())
        return json.dumps(
            {
                "identity_tags": "1girl, long hair",
                "clothing_tags": "maid outfit",
                "description": "メイド服に着替えた",
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(chat_module, "_generate_text", generate_text)

    await CharacterChatService()._resolve_appearance_change(
        {"identity_tags": "1girl, long hair", "clothing_tags": "uniform"},
        "メイド服に着替えて",
        text_model=None,
        language="ja",
    )

    _assert_scoped(wanted)


@pytest.mark.asyncio
async def test_hakoniwa_scene_tags_are_scoped(monkeypatch, wanted) -> None:
    async def generate_text(system, user, *, novelai_model, max_tokens=1400):
        wanted.append(lmstudio_config.lmstudio_adult_note_wanted())
        return '{"tags": "sitting, indoors", "attire": {}, "outfits": {}}'

    monkeypatch.setattr(hakoniwa, "_generate_text", generate_text)

    tags = await hakoniwa.convert_scene_to_tags(
        {"participants": ["a"], "title": "t", "narration": "n", "lines": []},
        {"a": "葵"},
        "リビング",
        novelai_model=None,
    )

    assert tags is not None
    _assert_scoped(wanted)
