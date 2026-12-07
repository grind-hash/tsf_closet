"""通常プレイ以外のモード(立ち絵・表情・箱庭)と衣装の参照の NanoGPT の経路。

絵を文章だけから描くモデルには編集元・参照画像を送らず、タグだけで描く。
描き変えのできるモデル(Qwen Image)は、OpenRouter と同じ編集の流れに乗る。
Adventure の経路は test_adventure_service.py で確かめる。
"""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from gateway.services import game_service as gs_module
from gateway.services import hakoniwa_images, nanogpt_config, portrait_generation
from gateway.services.game_service import GameService
from gateway.settings.config import settings as app_settings


@pytest.fixture
def generate_image(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    monkeypatch.setattr(app_settings, "image_provider", "nanogpt")
    mock = AsyncMock(
        return_value=SimpleNamespace(images=[b"image"], cost_usd=None, seed=None)
    )
    monkeypatch.setattr(portrait_generation.image_service, "generate_image", mock)
    return mock


async def test_portrait_is_drawn_from_tags_when_the_model_cannot_edit(
    generate_image: AsyncMock,
) -> None:
    await portrait_generation.generate_portrait_bytes(
        tags="1girl, silver hair",
        nsfw_mode=False,
        provider="nanogpt",
        image_model=None,
        reference_bytes=b"reference",
        seed=5,
    )

    prompt = generate_image.await_args.args[0]
    kwargs = generate_image.await_args.kwargs
    assert prompt.startswith("1girl, silver hair, ")
    assert "attached image" not in prompt
    assert kwargs["image_bytes"] is None
    assert kwargs["provider_override"] == "nanogpt"
    assert (kwargs["seed"], kwargs["size_override"]) == (5, "portrait")


async def test_portrait_edits_the_reference_with_an_edit_model(
    generate_image: AsyncMock,
) -> None:
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")

    await portrait_generation.generate_portrait_bytes(
        tags="1girl, silver hair",
        nsfw_mode=False,
        provider="nanogpt",
        image_model=None,
        reference_bytes=b"reference",
    )
    assert generate_image.await_args.args[0].startswith("Redraw the exact character")
    assert generate_image.await_args.kwargs["image_bytes"] == b"reference"

    # 参照が無ければ、描き変えのできるモデルでもタグだけで描く
    await portrait_generation.generate_portrait_bytes(
        tags="1girl, silver hair",
        nsfw_mode=False,
        provider="nanogpt",
        image_model=None,
        reference_bytes=None,
    )
    assert generate_image.await_args.args[0].startswith("1girl, silver hair")
    assert generate_image.await_args.kwargs["image_bytes"] is None


async def test_expression_always_edits_the_current_portrait(
    generate_image: AsyncMock,
) -> None:
    await portrait_generation.generate_expression_bytes(
        tags="1girl, silver hair",
        expression_tags="smile",
        expression_description="a gentle smile",
        reference_bytes=b"portrait",
        nsfw_mode=False,
        provider="nanogpt",
        image_model=None,
        i2i_strength=0.5,
    )

    kwargs = generate_image.await_args.kwargs
    assert "Change only the facial expression" in generate_image.await_args.args[0]
    assert kwargs["image_bytes"] == b"portrait"
    # 選んだモデル(既定の Chroma)が描き変えられなくても、描き変え用のモデルで行う
    assert kwargs["nanogpt_edit"] is True


async def test_hakoniwa_scene_keeps_residents_in_separate_frames(
    generate_image: AsyncMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hakoniwa_images.image_service, "generate_image", generate_image)
    request = {
        "prompt": "2girls, park",
        "characters": [{"prompt": "1girl, black hair", "position": (0.3, 0.5)}],
        "flat_prompt": "2girls, park, 1girl, black hair",
    }

    await hakoniwa_images.generate_scene_bytes(
        request, image_model="nai-diffusion-5-full", nsfw_mode=False
    )

    kwargs = generate_image.await_args.kwargs
    assert generate_image.await_args.args[0] == "2girls, park"
    assert kwargs["characters"] == request["characters"]
    assert kwargs["provider_override"] == "nanogpt"
    assert kwargs["size_override"] == "landscape"
    assert "negative_prompt" not in kwargs


async def test_hakoniwa_avatar_ignores_the_reference_on_text_only_models(
    generate_image: AsyncMock,
) -> None:
    # 返った絵は 1 人だけを中央に置き直す処理を通るので、本物の PNG を返す
    picture = BytesIO()
    Image.new("RGB", (64, 96), (255, 255, 255)).save(picture, format="PNG")
    generate_image.return_value = SimpleNamespace(
        images=[picture.getvalue()], cost_usd=None, seed=None
    )

    await hakoniwa_images.generate_avatar_bytes(
        "1girl, silver hair",
        image_model="nai-diffusion-5-full",
        nsfw_mode=False,
        reference_bytes=b"not-an-image",
    )

    assert generate_image.await_args.kwargs["image_bytes"] is None
    assert "single character" in generate_image.await_args.args[0]


async def test_costume_reference_is_named_in_the_edit_instruction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_settings, "image_provider", "nanogpt")
    service = GameService()
    edit_image = AsyncMock(
        return_value=SimpleNamespace(
            images=[b"image"], cost_usd=None, seed=None, provider="nanogpt"
        )
    )
    monkeypatch.setattr(service._image_service, "edit_image", edit_image)

    await service._generate_image(b"current", "Change the dress.", b"costume")
    assert edit_image.await_args.kwargs["prompt"].startswith("Change the dress. Take")
    assert "second image" in edit_image.await_args.kwargs["prompt"]

    await service._generate_image(b"current", "Change the dress.")
    assert edit_image.await_args.kwargs["prompt"] == "Change the dress."

    # ほかのプロバイダーの指示文は変えない
    monkeypatch.setattr(app_settings, "image_provider", "openrouter")
    await service._generate_image(b"current", "Change the dress.", b"costume")
    assert edit_image.await_args.kwargs["prompt"] == "Change the dress."
    assert gs_module.resolve_image_provider() == "openrouter"
