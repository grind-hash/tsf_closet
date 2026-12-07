"""箱庭の立ち絵の描き直しで、いまの姿の画像を参照として添える件。

NovelAI 以外(OpenRouter など)では、画像を添えないとタグだけから描かれ、
元の立ち絵と絵柄が変わってしまう。NovelAI はタグだけで描く。
"""

from __future__ import annotations

import importlib
from io import BytesIO

import pytest
from PIL import Image

images_module = importlib.import_module("gateway.services.hakoniwa_images")

WORLD_ID = "0123456789abcdef"


def _png(color: str = "white") -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8), color).save(output, format="PNG")
    return output.getvalue()


@pytest.fixture
def world_root(tmp_path, monkeypatch):
    monkeypatch.setattr(images_module, "hakoniwa_root", lambda: tmp_path / "hakoniwa")
    return tmp_path


def test_reference_reads_a_generated_look_from_the_world_folder(world_root):
    filename = images_module.save_image(WORLD_ID, "tf_aoi", _png("red"))

    data = images_module.look_reference_bytes(
        WORLD_ID, {"id": "aoi"}, {"kind": "transform", "file": filename}
    )

    assert data is not None
    with Image.open(BytesIO(data)) as image:
        assert image.format == "PNG"
        assert image.getpixel((0, 0))[:3] == (255, 0, 0)


def test_reference_reads_the_bundled_portrait_of_a_preset_resident(
    world_root, monkeypatch
):
    assets = world_root / "assets"
    assets.mkdir()
    (assets / "avatar_aoi_dress.png").write_bytes(_png("blue"))
    monkeypatch.setattr(images_module, "_bundled_asset_dirs", lambda: (assets,))
    resident = {"id": "aoi", "source": "preset", "preset_id": "aoi"}

    data = images_module.look_reference_bytes(
        WORLD_ID, resident, images_module.base_look(resident, dress=True)
    )

    assert data == _png("blue")


def test_reference_is_none_when_the_image_is_missing(world_root):
    assert (
        images_module.look_reference_bytes(
            WORLD_ID, {"id": "aoi"}, {"kind": "transform", "file": "tf_gone.png"}
        )
        is None
    )
    assert (
        images_module.look_reference_bytes(
            WORLD_ID, {"id": "aoi"}, {"kind": "base", "file": None}
        )
        is None
    )


@pytest.mark.parametrize(
    ("provider", "expected"),
    [("openrouter", b"reference"), ("selfhost", b"reference"), ("novelai", None)],
)
async def test_avatar_sends_the_reference_except_to_novelai(
    monkeypatch, provider, expected
):
    received: dict[str, object] = {}

    async def fake_portrait(**kwargs):
        received.update(kwargs)
        return _png()

    monkeypatch.setattr(images_module, "resolve_image_provider", lambda: provider)
    monkeypatch.setattr(images_module, "generate_portrait_bytes", fake_portrait)

    await images_module.generate_avatar_bytes(
        "1girl, long hair",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        reference_bytes=b"reference",
    )

    assert received["reference_bytes"] == expected
