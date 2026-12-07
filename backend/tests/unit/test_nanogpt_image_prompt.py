"""services/nanogpt_image_prompt.py と、画像サービスの NanoGPT の経路。"""

from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image

from gateway.consts.nanogpt import find_image_model
from gateway.services import nanogpt_config, providers
from gateway.services.image_generation import (
    ImageGenerationService,
    NanoGPTImageError,
)
from gateway.services.nanogpt_image_prompt import (
    build_nanogpt_image_prompt,
    strip_novelai_syntax,
)
from tests.support.nanogpt import API_KEY, IMAGE_PATH, FakeNanoGPT

CHROMA = find_image_model("chroma")
ZIMAGE = find_image_model("z-image-turbo")
QWEN = find_image_model("qwen-image")


def test_novelai_only_syntax_is_removed() -> None:
    assert strip_novelai_syntax("1.5::red dress, frills::, smile") == (
        "red dress, frills, smile"
    )
    # 負の重みは「消す」指定なので、中身ごと落とす
    assert strip_novelai_syntax("smile, -2::hat::, {{blush}}, [frown]") == (
        "smile, , blush, frown"
    )
    assert strip_novelai_syntax("2::male with breasts") == "male with breasts"


def test_single_character_is_joined_with_the_scene() -> None:
    prompt = build_nanogpt_image_prompt(
        "cafe interior, very aesthetic, best quality, nsfw",
        [{"prompt": "1girl, 1.3::silver hair::, maid dress", "position": (0.5, 0.5)}],
        CHROMA,
    )

    assert prompt == (
        "anime style illustration, 1woman, silver hair, maid dress, cafe interior, nsfw"
    )


def test_flat_prompt_keeps_its_own_style_and_drops_duplicates() -> None:
    prompt = build_nanogpt_image_prompt(
        "photorealistic, 1girl, smile, Smile, masterpiece", None, CHROMA
    )

    assert prompt == "photorealistic, 1woman, smile"


def test_count_tags_are_sent_as_adult_words() -> None:
    # 自然文として読むモデルでは boy / girl が未成年と読まれるため、成人の語で送る
    prompt = build_nanogpt_image_prompt(
        "1boy, 2Girls, multiple boys, 6+girls, 1other, anime", None, CHROMA
    )

    assert prompt == "1man, 2women, multiple men, 6+women, 1other, anime"


def test_only_count_tags_are_rewritten() -> None:
    # 人数タグ以外(語の一部・ほかのタグ)は書き換えない
    prompt = build_nanogpt_image_prompt(
        "anime, magical girl, tomboy, boy, girl, catgirl, 1boy's room", None, CHROMA
    )

    assert prompt == "anime, magical girl, tomboy, boy, girl, catgirl, 1boy's room"


def test_multiple_characters_are_placed_from_their_positions() -> None:
    prompt = build_nanogpt_image_prompt(
        "classroom, best quality",
        [
            {"prompt": "1girl, black hair", "position": (0.2, 0.5)},
            {"prompt": "1boy, blond hair", "position": (0.8, 0.5)},
            {"prompt": "  "},
        ],
        CHROMA,
    )

    assert prompt == (
        "anime style illustration, 2 characters in one picture, classroom. "
        "Character 1 (left): 1woman, black hair. "
        "Character 2 (right): 1man, blond hair"
    )


def test_characters_without_positions_are_spread_in_order() -> None:
    prompt = build_nanogpt_image_prompt(
        "park",
        [{"prompt": "1girl"}, {"prompt": "1boy"}, {"prompt": "1other"}],
        CHROMA,
    )

    assert "Character 1 (left): 1woman" in prompt
    assert "Character 2 (center): 1man" in prompt
    assert "Character 3 (right): 1other" in prompt


def test_long_prompts_drop_scene_tags_before_character_tags() -> None:
    scene = ", ".join(f"scene tag {index}" for index in range(200))
    character = ", ".join(f"look {index}" for index in range(60))

    prompt = build_nanogpt_image_prompt(scene, [{"prompt": character}], ZIMAGE)

    assert len(prompt) <= ZIMAGE.max_prompt_chars
    assert "look 59" in prompt
    assert "scene tag 0" in prompt
    assert "scene tag 199" not in prompt


def test_action_direction_prefixes_are_removed() -> None:
    prompt = build_nanogpt_image_prompt(
        "2girls, park",
        [
            {"prompt": "1girl, 2::black hair::, source#hug", "position": (0.3, 0.5)},
            {"prompt": "1girl, blond hair, target#hug", "position": (0.7, 0.5)},
        ],
        CHROMA,
    )

    assert "Character 1 (left): 1woman, black hair, hug" in prompt
    assert "Character 2 (right): 1woman, blond hair, hug" in prompt
    assert "#" not in prompt


def test_edit_instructions_are_kept_as_sentences() -> None:
    prompt = build_nanogpt_image_prompt(
        "Change the dress to a red kimono.\nKeep the face, {hair} and pose.",
        [{"prompt": "ignored"}],
        QWEN,
        editing=True,
    )

    assert prompt == "Change the dress to a red kimono. Keep the face, hair and pose."


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeNanoGPT:
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    monkeypatch.setattr(providers.settings, "nanogpt_base_url", "https://nano.test")
    return FakeNanoGPT().install(monkeypatch)


def _png(size: tuple[int, int]) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, (10, 20, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.asyncio
async def test_service_flattens_characters_and_ignores_novelai_only_inputs(
    fake: FakeNanoGPT,
) -> None:
    service = ImageGenerationService(provider="nanogpt")

    result = await service.edit_image(
        image_bytes=_png((1200, 800)),
        prompt="beach, very aesthetic",
        reference_image_bytes=_png((64, 64)),
        mask_bytes=b"mask",
        negative_prompt="bad hands",
        inpaint_strength=0.7,
        character_references=[{"image": "x"}],
        seed=11,
        characters=[{"prompt": "1girl, 1.2::bikini::", "position": (0.5, 0.5)}],
        novelai_model_override="nai-diffusion-5-full",
    )

    [body] = fake.bodies(IMAGE_PATH)
    # 描き変えのできないモデル: 元の絵は送らず、縦横だけ元の絵に合わせる
    assert body == {
        "model": "chroma",
        "prompt": "anime style illustration, 1woman, bikini, beach",
        "n": 1,
        "size": "1536x1024",
        "response_format": "b64_json",
    }
    assert result.provider == "nanogpt"
    assert result.model == "chroma"
    assert result.cost_usd is None
    # seed を受け付けないモデルでは、seed を残さない
    assert result.seed is None


@pytest.mark.asyncio
async def test_service_returns_the_seed_it_sent(fake: FakeNanoGPT) -> None:
    nanogpt_config.set_nanogpt_config(image_model="hidream")
    service = ImageGenerationService(provider="nanogpt")

    result = await service.generate_image("1girl", seed=11, size_override="square")

    [body] = fake.bodies(IMAGE_PATH)
    assert (body["seed"], body["size"]) == (11, "1024x1024")
    assert result.seed == 11


@pytest.mark.asyncio
async def test_service_edits_with_the_costume_reference_as_a_second_image(
    fake: FakeNanoGPT,
) -> None:
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")
    service = ImageGenerationService(provider="nanogpt")

    result = await service.edit_image(
        image_bytes=_png((800, 1200)),
        prompt="Change the outfit to the referenced dress.",
        reference_image_bytes=_png((64, 64)),
        seed=11,
    )

    [body] = fake.bodies(IMAGE_PATH)
    # 2 枚目の役割は呼び出し側が指示文に書く(ここでは足さない)
    assert body["prompt"] == "Change the outfit to the referenced dress."
    assert "imageDataUrl" not in body
    assert len(body["imageDataUrls"]) == 2
    assert all(
        url.startswith("data:image/jpeg;base64,") for url in body["imageDataUrls"]
    )
    assert body["size"] == "768x1024"
    assert "seed" not in body
    assert result.seed is None

    fake.requests.clear()
    await service.edit_image(image_bytes=_png((800, 1200)), prompt="Add a hat.")
    [body] = fake.bodies(IMAGE_PATH)
    assert body["prompt"] == "Add a hat."
    assert "imageDataUrls" not in body
    assert body["imageDataUrl"].startswith("data:image/jpeg;base64,")


@pytest.mark.asyncio
async def test_service_failure_carries_a_readable_message(fake: FakeNanoGPT) -> None:
    fake.errors = [(401, {"error": {"message": "Invalid API key"}}, {})]
    service = ImageGenerationService(provider="nanogpt")

    with pytest.raises(NanoGPTImageError, match="NanoGPT"):
        await service.generate_image("1girl")


@pytest.mark.asyncio
async def test_edit_only_generation_uses_the_edit_model(fake: FakeNanoGPT) -> None:
    # 既定の Chroma は描き変えられない。表情の差し替えなどは描き変え用のモデルで行う
    service = ImageGenerationService(provider="nanogpt")

    result = await service.generate_image(
        "Change only the facial expression to a smile.",
        image_bytes=_png((800, 1200)),
        size_override="portrait",
        nanogpt_edit=True,
    )

    [body] = fake.bodies(IMAGE_PATH)
    assert body["model"] == "qwen-image"
    assert body["prompt"] == "Change only the facial expression to a smile."
    assert body["imageDataUrl"].startswith("data:image/jpeg;base64,")
    assert result.model == "qwen-image"
