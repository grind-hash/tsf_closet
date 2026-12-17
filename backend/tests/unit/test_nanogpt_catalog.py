"""NanoGPT のモデル一覧の全件と、一覧から選んだモデル(確認済みの一覧に無いモデル)。"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.consts.nanogpt import (
    NANOGPT_CUSTOM_MODELS_MAX,
    NANOGPT_MIN_MAX_TOKENS,
    NANOGPT_THINKING_EXTRA_TOKENS,
    NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS,
)
from gateway.routes.nanogpt_router import router as nanogpt_router
from gateway.routes.settings_router import router as settings_router
from gateway.services import (
    nanogpt_catalog,
    nanogpt_client,
    nanogpt_config,
    nanogpt_usage,
    providers,
)
from gateway.services.settings_service import settings_service
from tests.support.nanogpt import (
    ALL_IMAGE_MODELS_PATH,
    API_KEY,
    IMAGE_PATH,
    PAID_MODELS_PATH,
    FakeNanoGPT,
    usage_payload,
)

# 実機の一覧(2026-12-13)の形に合わせた項目
KIMI = {
    "id": "moonshotai/kimi-k2.6",
    "name": "Kimi K2.6",
    "pricing": {"prompt": 0.6, "completion": 2.5},
    "capabilities": {"vision": True, "reasoning": True},
    "subscription": {"included": True, "inputTokenMultiplier": 2},
}
PAID_TEXT = {
    "id": "vendor/paid-model",
    "name": "Paid Model",
    "pricing": {"prompt": 3.0, "completion": 15.0},
    "capabilities": {"reasoning": False},
}
SEEDREAM = {
    "id": "seedream-lite",
    "name": "Seedream Lite",
    "architecture": {"input_modalities": ["text", "image"]},
    "pricing": {
        "per_image": {"1024*1536": 0.03, "1536*1024": 0.03, "1024*1024": 0.02},
    },
    "supported_parameters": {
        "max_prompt_characters": 2000,
        "resolutions": ["1024x1024", "1024x1536", "1536x1024", "2048x2048"],
    },
    "tags": ["text-to-image", "image-edit"],
}
# 大きさを段階("1k" など)と縦横比で決めるモデル(Nano Banana・GPT Image の形)
BANANA = {
    "id": "banana-lite",
    "name": "Banana Lite",
    "architecture": {"input_modalities": ["text", "image"]},
    "pricing": {"per_image": {"1k": 0.08, "2k": 0.12, "4k": 0.16}},
    "supported_parameters": {
        "max_prompt_characters": None,
        "resolutions": ["1k", "2k", "4k"],
        "aspect_ratio": ["auto", "1:1", "3:2", "2:3", "3:4", "4:3", "9:16", "16:9"],
    },
    "tags": ["text-to-image", "image-edit", "4k"],
}
AUTO_ONLY = {
    "id": "auto-only",
    "name": "Auto Only",
    "architecture": {"input_modalities": ["text"]},
    "pricing": {"per_image": {"auto": 0.04}},
    "supported_parameters": {"resolutions": ["auto", "2k", "16:9"]},
}


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeNanoGPT:
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    monkeypatch.setattr(providers.settings, "nanogpt_base_url", "https://nano.test")
    fake = FakeNanoGPT().install(monkeypatch)
    fake.models = [KIMI]
    fake.paid_models = [PAID_TEXT]
    fake.all_image_models = [SEEDREAM, AUTO_ONLY]
    return fake


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(nanogpt_router, prefix="/api")
    app.include_router(settings_router, prefix="/api")
    return TestClient(app)


# ── 大きさの導き方 ──


def test_sizes_prefer_two_to_three_within_the_pixel_budget() -> None:
    sizes = nanogpt_catalog.derive_image_sizes(
        [
            "auto",
            "512x768",
            "768x1024",
            "1024x1536",
            "576x1024",
            "1536x1024",
            "1024x768",
            "1024x1024",
            "1536x1536",
            "2k",
        ]
    )

    assert sizes == {
        "portrait": "1024x1536",
        "landscape": "1536x1024",
        "square": "1024x1024",
    }


def test_sizes_keep_the_separator_of_the_list() -> None:
    sizes = nanogpt_catalog.derive_image_sizes(
        ["720*1280", "1024*1536", "1536*1024", "1024*1024"]
    )

    assert sizes == {
        "portrait": "1024*1536",
        "landscape": "1536*1024",
        "square": "1024*1024",
    }


def test_sizes_take_the_nearest_ratio_when_two_to_three_is_missing() -> None:
    """Qwen Image の一覧(3:4 と 9:16 だけ)では、2:3 に近い 3:4 を選ぶ。"""
    sizes = nanogpt_catalog.derive_image_sizes(
        ["1024x1024", "512x512", "768x1024", "576x1024", "1024x768", "1024x576"]
    )

    assert sizes == {
        "portrait": "768x1024",
        "landscape": "1024x768",
        "square": "1024x1024",
    }


def test_sizes_above_the_side_limit_fall_back_to_the_smallest() -> None:
    sizes = nanogpt_catalog.derive_image_sizes(
        ["1920x1920", "2048x2048", "1664x2496", "2048x3072", "2496x1664", "3072x2048"]
    )

    assert sizes == {
        "portrait": "1664x2496",
        "landscape": "2496x1664",
        "square": "1920x1920",
    }


@pytest.mark.parametrize(
    "resolutions",
    [
        None,
        [],
        ["auto", "2k", "16:9", "square_hd"],
        ["1024x1024", "1024x1536"],  # 横長が無い
    ],
)
def test_sizes_need_all_three_shapes(resolutions: object) -> None:
    assert nanogpt_catalog.derive_image_sizes(resolutions) is None


RATIOS = ["auto", "1:1", "3:2", "2:3", "3:4", "4:3", "9:16", "16:9"]


def test_tiers_take_the_smallest_tier_and_the_two_to_three_ratios() -> None:
    derived = nanogpt_catalog.derive_aspect_sizes(["4k", "1k", "2k"], RATIOS)

    # size はどのプリセットも同じ段階で、向きは縦横比で伝える
    assert derived == (
        {"portrait": "1k", "landscape": "1k", "square": "1k"},
        {"portrait": "2:3", "landscape": "3:2", "square": "1:1"},
    )


def test_tiers_keep_the_spelling_of_the_list_and_fall_back_to_auto() -> None:
    def tier(resolutions: list[str]) -> str | None:
        derived = nanogpt_catalog.derive_aspect_sizes(resolutions, RATIOS)
        return derived[0]["portrait"] if derived else None

    # 一覧の書き方のまま送る。段階でない書き方(1080p など)は見ない
    assert tier(["1080p", "2K", "4K"]) == "2K"
    assert tier(["2k", "1.5k"]) == "1.5k"
    # 段階が無ければ auto
    assert tier(["auto"]) == "auto"
    # 上限を超える段階しか無いモデルは、auto があっても選ばない
    assert tier(["4k", "8k"]) is None
    assert tier(["4k", "auto"]) is None
    assert tier(["1mp", "4mp"]) is None


def test_ratios_take_the_nearest_when_two_to_three_is_missing() -> None:
    derived = nanogpt_catalog.derive_aspect_sizes(
        ["1k"], ["1:1", "3:4", "4:3", "9:16", "16:9", "wide"]
    )

    assert derived is not None
    assert derived[1] == {"portrait": "3:4", "landscape": "4:3", "square": "1:1"}


@pytest.mark.parametrize(
    ("resolutions", "ratios"),
    [
        (["1k"], ["2:3", "3:2"]),  # 正方形が無い
        (["1k"], ["1:1", "2:3"]),  # 横長が無い
        (["1k"], ["auto"]),
        (["1k"], None),
        (None, RATIOS),
    ],
)
def test_tiers_need_all_three_ratios(resolutions: object, ratios: object) -> None:
    assert nanogpt_catalog.derive_aspect_sizes(resolutions, ratios) is None


def test_image_price_reads_the_price_of_the_chosen_tier() -> None:
    per_image = {"1k": 0.08, "2k": 0.12, "4k": 0.16}

    # 選んだ段階の単価を出す(上の段階の単価は見ない)。大文字・小文字の違いは同じ段階
    assert nanogpt_catalog.image_price(per_image, dict.fromkeys(["p", "l"], "1k")) == (
        0.08
    )
    assert nanogpt_catalog.image_price(per_image, {"portrait": "2K"}) == 0.12
    assert nanogpt_catalog.image_price({"auto": 0.039}, {"portrait": "auto"}) == 0.039


def test_image_price_is_the_highest_of_the_chosen_sizes() -> None:
    per_image = {"1024*1024": 0.02, "1024*1536": 0.03, "4096*4096": 0.4, "auto": 0.5}
    sizes = {"portrait": "1024x1536", "landscape": "1536x1024", "square": "1024x1024"}

    # 区切り文字が違っても大きさで引く。選ばない大きさ(4096)と auto の単価は見ない
    assert nanogpt_catalog.image_price(per_image, sizes) == 0.03
    # 大きさごとに引けなければ、一覧の最大
    assert nanogpt_catalog.image_price({"auto": 0.04}, sizes) == 0.04
    assert nanogpt_catalog.image_price(None, sizes) == 0.0


# ── 一覧の解釈 ──


def test_text_models_merge_the_paid_list() -> None:
    models = nanogpt_catalog.parse_text_models(
        [
            KIMI,
            {"id": "no-price", "name": "No Price", "pricing": {}},
            {
                "id": "paused",
                "pricing": {"prompt": 1, "completion": 1},
                "available": False,
            },
        ],
        [PAID_TEXT, {**KIMI, "name": "duplicate"}],
    )

    assert list(models) == ["moonshotai/kimi-k2.6", "no-price", "vendor/paid-model"]
    kimi = models["moonshotai/kimi-k2.6"]
    assert (kimi.label, kimi.included, kimi.input_multiplier) == ("Kimi K2.6", True, 2)
    assert (kimi.prompt_usd, kimi.completion_usd, kimi.reasoning) == (0.6, 2.5, True)
    assert kimi.unsupported is None
    # 対象外の一覧から来たモデルは、subscription の項目が無くても対象外
    assert models["vendor/paid-model"].included is False
    assert models["no-price"].unsupported == nanogpt_catalog.UNSUPPORTED_PRICE


def test_image_models_report_why_they_cannot_be_chosen() -> None:
    def item(model_id: str, **fields: Any) -> dict[str, Any]:
        return {**SEEDREAM, "id": model_id, **fields}

    models = nanogpt_catalog.parse_image_models(
        [
            SEEDREAM,
            AUTO_ONLY,
            item("upscaler", architecture={"input_modalities": ["image"]}),
            item("edit-only", tags=["image-edit", "fal"]),
            item("vector", tags=["text-to-vector", "svg"]),
            item("no-price", pricing={}),
            item("no-tags", tags=None),
            BANANA,
            {**BANANA, "id": "banana-edit", "name": "Banana Edit", "tags": None},
            {
                **BANANA,
                "id": "banana-ultra",
                "supported_parameters": {
                    "resolutions": ["4k", "8k"],
                    "aspect_ratio": RATIOS,
                },
            },
        ],
        {"seedream-lite"},
    )

    seedream = models["seedream-lite"]
    assert seedream.unsupported is None
    assert seedream.included is True
    assert seedream.sizes == {
        "portrait": "1024x1536",
        "landscape": "1536x1024",
        "square": "1024x1024",
    }
    assert (seedream.usd_per_image, seedream.max_prompt_chars) == (0.03, 2000)
    assert {model_id: model.unsupported for model_id, model in models.items()} == {
        "seedream-lite": None,
        "auto-only": nanogpt_catalog.UNSUPPORTED_SIZES,
        "upscaler": nanogpt_catalog.UNSUPPORTED_NEEDS_IMAGE,
        "edit-only": nanogpt_catalog.UNSUPPORTED_NEEDS_IMAGE,
        "vector": nanogpt_catalog.UNSUPPORTED_VECTOR,
        "no-price": nanogpt_catalog.UNSUPPORTED_PRICE,
        # タグが無いモデルは見分けられないので選べる
        "no-tags": None,
        "banana-lite": None,
        # タグが無くても、名前が「… Edit」なら描き変え用として外す
        "banana-edit": nanogpt_catalog.UNSUPPORTED_NEEDS_IMAGE,
        # 4k 以上しか無いモデルは選べない
        "banana-ultra": nanogpt_catalog.UNSUPPORTED_SIZES,
    }
    banana = models["banana-lite"]
    assert banana.sizes == {"portrait": "1k", "landscape": "1k", "square": "1k"}
    assert banana.aspect_ratios == {
        "portrait": "2:3",
        "landscape": "3:2",
        "square": "1:1",
    }
    # 単価は選んだ段階(1k)のもの
    assert banana.usd_per_image == 0.08
    assert seedream.aspect_ratios is None
    assert models["auto-only"].included is False
    assert models["auto-only"].max_prompt_chars == NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS


# ── 自分で選んだモデルの控え ──


def test_custom_models_round_trip_and_drop_verified_ids() -> None:
    kimi = nanogpt_catalog.custom_text_model(
        nanogpt_catalog.parse_text_models([KIMI], [])["moonshotai/kimi-k2.6"]
    )
    seedream = nanogpt_catalog.custom_image_model(
        nanogpt_catalog.parse_image_models([SEEDREAM], set())["seedream-lite"]
    )
    custom = nanogpt_config.with_custom_image_model(
        nanogpt_config.with_custom_text_model(
            nanogpt_config.NanoGPTCustomModels(), kimi
        ),
        seedream,
    )

    dumped = nanogpt_config.dump_custom_models(custom)
    restored = nanogpt_config.parse_custom_models(dumped)

    assert restored == custom
    # 画素数で大きさを決めるモデルの控えには、縦横比の項目を足さない
    assert dumped is not None and "aspect_ratios" not in dumped
    # 確かめていないモデルは、絵を読む生成・seed・描き変えに使わない
    assert (kimi.vision, kimi.thinks) == (False, True)
    assert (seedream.seed, seedream.edit, seedream.prompt_style) == (False, False, None)
    # 確認済みの一覧に入った ID と、読めない項目は捨てる
    dirty = nanogpt_config.parse_custom_models(
        {
            "text": [{"id": "z-ai/glm-5.3"}, {"id": ""}, "broken", {"id": "x/y"}],
            "image": [{"id": "chroma"}, {"id": "no-sizes"}],
        }
    )
    assert [model.id for model in dirty.text] == ["x/y"]
    assert dirty.image == ()
    assert nanogpt_config.parse_custom_models("{broken") == (
        nanogpt_config.NanoGPTCustomModels()
    )
    assert (
        nanogpt_config.dump_custom_models(nanogpt_config.NanoGPTCustomModels()) is None
    )


def test_custom_models_keep_the_aspect_ratios() -> None:
    banana = nanogpt_catalog.custom_image_model(
        nanogpt_catalog.parse_image_models([BANANA], set())["banana-lite"]
    )
    custom = nanogpt_config.with_custom_image_model(
        nanogpt_config.NanoGPTCustomModels(), banana
    )

    restored = nanogpt_config.parse_custom_models(
        nanogpt_config.dump_custom_models(custom)
    )

    assert restored == custom
    model = restored.image[0]
    assert nanogpt_config.nanogpt_image_size("landscape", model) == "1k"
    assert nanogpt_config.nanogpt_image_aspect_ratio("landscape", model) == "3:2"
    # 知らないプリセット名は縦長
    assert nanogpt_config.nanogpt_image_aspect_ratio("wide", model) == "2:3"
    # 縦横比が 3 つそろっていない控えは、縦横比を送らない
    broken = nanogpt_config.parse_custom_models(
        {
            "image": [
                {
                    "id": "banana-lite",
                    "sizes": dict(model.sizes),
                    "aspect_ratios": {"portrait": "2:3"},
                }
            ]
        }
    )
    assert broken.image[0].aspect_ratios == {}
    assert nanogpt_config.nanogpt_image_aspect_ratio("portrait", broken.image[0]) is (
        None
    )


def test_custom_models_keep_the_newest() -> None:
    custom = nanogpt_config.NanoGPTCustomModels()
    for index in range(NANOGPT_CUSTOM_MODELS_MAX + 2):
        custom = nanogpt_config.with_custom_text_model(
            custom,
            nanogpt_catalog.custom_text_model(
                nanogpt_catalog.parse_text_models(
                    [{**KIMI, "id": f"vendor/model-{index}"}], []
                )[f"vendor/model-{index}"]
            ),
        )
    # 選び直したモデルは先頭へ戻る
    custom = nanogpt_config.with_custom_text_model(custom, custom.text[3])

    ids = [model.id for model in custom.text]
    assert len(ids) == NANOGPT_CUSTOM_MODELS_MAX
    assert ids[0] == "vendor/model-6"
    assert "vendor/model-0" not in ids and "vendor/model-1" not in ids


def test_unknown_selection_falls_back_to_the_default_model() -> None:
    nanogpt_config.set_nanogpt_config(text_model="gone/model", image_model="gone")

    assert nanogpt_config.nanogpt_text_model().id == "z-ai/glm-5.3"
    assert nanogpt_config.nanogpt_image_model().id == "chroma"


# ── 保存 ──


async def test_picked_models_are_saved_and_used(isolated_db, fake: FakeNanoGPT) -> None:
    # 対象外の画像モデルを選ぶので、従量課金のキーにする
    fake.usage = usage_payload(billing_mode="payg_only")
    updated = await settings_service.update_user_settings(
        nanogpt_text_model="moonshotai/kimi-k2.6", nanogpt_image_model="seedream-lite"
    )

    assert updated["nanogpt_text_model"] == "moonshotai/kimi-k2.6"
    assert updated["nanogpt_image_model"] == "seedream-lite"
    text = nanogpt_config.nanogpt_text_model()
    assert (text.id, text.label, text.vision) == (
        "moonshotai/kimi-k2.6",
        "Kimi K2.6",
        False,
    )
    # 思考するモデルは、出力の上限を広げて送る
    assert nanogpt_client._max_tokens(None, text.id) == (
        NANOGPT_MIN_MAX_TOKENS + NANOGPT_THINKING_EXTRA_TOKENS
    )
    # 絵を読む生成は、確かめたモデルのまま
    assert nanogpt_config.nanogpt_vision_model_id() == "z-ai/glm-5.4"
    image = nanogpt_config.nanogpt_image_model()
    assert nanogpt_config.nanogpt_image_size("portrait") == "1024x1536"
    assert (image.seed, image.edit, image.max_prompt_chars) == (False, False, 2000)
    # 描き変えは、描き変え用のモデルで行う
    assert nanogpt_config.nanogpt_edit_image_model().id == "qwen-image"

    # 参考額は一覧の単価で積む
    nanogpt_usage.record_text("moonshotai/kimi-k2.6", 1_000_000, 0, None)
    nanogpt_usage.record_image("seedream-lite", 2, None)
    assert nanogpt_usage.ledger_snapshot()["reference_usd"] == pytest.approx(0.66)

    # 起動時の読み込みで、一覧を読み直さなくても控えから戻る
    nanogpt_config.set_nanogpt_config()
    nanogpt_usage.reset_state()
    fake.requests.clear()
    await settings_service.load_generation_settings()
    assert fake.requests == []
    assert nanogpt_config.nanogpt_text_model().id == "moonshotai/kimi-k2.6"
    assert nanogpt_config.nanogpt_image_size("square") == "1024x1024"
    assert nanogpt_usage.text_pricing("moonshotai/kimi-k2.6") == (0.6, 2.5, 2)
    assert nanogpt_usage.image_pricing("seedream-lite") == 0.03


async def test_tier_model_sends_the_tier_and_the_aspect_ratio(
    isolated_db, fake: FakeNanoGPT
) -> None:
    fake.all_image_models = [SEEDREAM, BANANA]
    fake.usage = usage_payload(billing_mode="payg_only")
    await settings_service.update_user_settings(nanogpt_image_model="banana-lite")

    await nanogpt_client.generate_image(prompt="tree", size="landscape", seed=5)

    # 向きは縦横比で伝える。seed は、受け付けるかを確かめていないので送らない
    assert fake.bodies(IMAGE_PATH)[0] == {
        "model": "banana-lite",
        "prompt": "tree",
        "n": 1,
        "size": "1k",
        "aspect_ratio": "3:2",
        "response_format": "b64_json",
    }
    assert nanogpt_usage.image_pricing("banana-lite") == 0.08

    # 起動時の読み込みで、一覧を読み直さなくても控えから戻る
    nanogpt_config.set_nanogpt_config()
    nanogpt_usage.reset_state()
    await settings_service.load_generation_settings()
    assert nanogpt_config.nanogpt_image_aspect_ratio("portrait") == "2:3"


async def test_models_api_lists_picked_models_after_the_verified(
    isolated_db, fake: FakeNanoGPT
) -> None:
    fake.usage = usage_payload(billing_mode="payg_only")
    await settings_service.update_user_settings(
        nanogpt_text_model="moonshotai/kimi-k2.6", nanogpt_image_model="seedream-lite"
    )
    # 確認済みへ戻しても、選んだモデルは一覧に残る
    await settings_service.update_user_settings(
        nanogpt_text_model="z-ai/glm-5.3", nanogpt_image_model="chroma"
    )

    with _client() as client:
        models = client.get("/api/nanogpt/models?catalog=false").json()

    text = models["text_models"]
    assert [entry["id"] for entry in text][-1] == "moonshotai/kimi-k2.6"
    assert [entry["verified"] for entry in text] == [True] * (len(text) - 1) + [False]
    assert text[-1]["label"] == "Kimi K2.6"
    assert (text[-1]["prompt_usd"], text[-1]["input_multiplier"]) == (0.6, 2)
    image = models["image_models"][-1]
    assert (image["id"], image["verified"], image["edit"]) == (
        "seedream-lite",
        False,
        False,
    )
    assert image["usd_per_image"] == 0.03


async def test_picked_models_can_be_removed_unless_in_use(
    isolated_db, fake: FakeNanoGPT
) -> None:
    fake.usage = usage_payload(billing_mode="payg_only")
    for model_id in ("vendor/paid-model", "moonshotai/kimi-k2.6"):
        await settings_service.update_user_settings(nanogpt_text_model=model_id)
    await settings_service.update_user_settings(nanogpt_image_model="seedream-lite")
    await settings_service.update_user_settings(nanogpt_image_model="chroma")
    fake.requests.clear()

    def remove(client: TestClient, kind: str, model_id: str) -> httpx.Response:
        return client.delete(
            "/api/nanogpt/models/custom", params={"kind": kind, "model_id": model_id}
        )

    def picked(body: dict[str, Any], kind: str) -> list[str]:
        return [row["id"] for row in body[f"{kind}_models"] if not row["verified"]]

    with _client() as client:
        # 生成に使っているモデルは消せない
        in_use = remove(client, "text", "moonshotai/kimi-k2.6")
        assert in_use.status_code == 409
        assert in_use.json()["detail"]["code"] == "in_use"

        # 種類が違えば、同じ ID でも消さない
        other_kind = remove(client, "image", "vendor/paid-model")
        assert picked(other_kind.json(), "text") == [
            "moonshotai/kimi-k2.6",
            "vendor/paid-model",
        ]

        removed = remove(client, "text", "vendor/paid-model")
        assert removed.status_code == 200
        assert picked(removed.json(), "text") == ["moonshotai/kimi-k2.6"]
        assert picked(removed.json(), "image") == ["seedream-lite"]
        # 確認済みのモデルは残る
        assert any(row["id"] == "z-ai/glm-5.3" for row in removed.json()["text_models"])

        # もう無いモデルを消しても失敗にしない
        assert remove(client, "text", "vendor/paid-model").status_code == 200
        assert picked(remove(client, "image", "seedream-lite").json(), "image") == []
        assert remove(client, "video", "x").status_code == 422

    # 消すのに NanoGPT へは問い合わせない。選んでいるモデルはそのまま
    assert fake.requests == []
    assert nanogpt_config.nanogpt_text_model().id == "moonshotai/kimi-k2.6"

    # 起動し直しても戻らない
    nanogpt_config.set_nanogpt_config()
    await settings_service.load_generation_settings()
    custom = nanogpt_config.custom_models()
    assert [model.id for model in custom.text] == ["moonshotai/kimi-k2.6"]
    assert custom.image == ()


async def test_usage_tells_whether_the_selected_image_model_uses_the_allowance(
    isolated_db, fake: FakeNanoGPT
) -> None:
    # 従量課金専用のキーでも、対象の画像モデルは 1 日の枠を使う。対象外のモデルは残高から支払う
    fake.usage = usage_payload(billing_mode="payg_only")
    with _client() as client:
        assert client.get("/api/nanogpt/usage").json()["image_model_included"] is True

    await settings_service.update_user_settings(nanogpt_image_model="seedream-lite")
    with _client() as client:
        usage = client.get("/api/nanogpt/usage").json()
        models = client.get("/api/nanogpt/models?catalog=false").json()

    assert usage["image_model_included"] is False
    included = {entry["id"]: entry["included"] for entry in models["image_models"]}
    assert included["chroma"] is True
    assert included["seedream-lite"] is False

    # 一覧を読めていないあいだは、確認済みのモデルだけを対象として扱う
    nanogpt_catalog.reset_state()
    assert nanogpt_usage.image_model_included("chroma") is True
    assert nanogpt_usage.image_model_included("seedream-lite") is False


async def test_models_that_cannot_be_used_are_not_saved(
    isolated_db, fake: FakeNanoGPT
) -> None:
    with pytest.raises(ValueError, match="Unknown NanoGPT text model"):
        await settings_service.update_user_settings(nanogpt_text_model="gpt-9")
    with pytest.raises(ValueError, match="sizes"):
        await settings_service.update_user_settings(nanogpt_image_model="auto-only")
    # サブスクリプション専用のキーでは、対象外のモデルを選べない
    with pytest.raises(ValueError, match="not_included"):
        await settings_service.update_user_settings(
            nanogpt_text_model="vendor/paid-model"
        )
    with pytest.raises(ValueError, match="not_included"):
        await settings_service.update_user_settings(nanogpt_image_model="seedream-lite")

    current = await settings_service.get_user_settings()
    assert current["nanogpt_text_model"] == "z-ai/glm-5.3"
    assert current["nanogpt_image_model"] == "chroma"
    assert nanogpt_config.custom_models() == nanogpt_config.NanoGPTCustomModels()


def _save_error_code(body: dict[str, str]) -> str:
    with _client() as client:
        response = client.put("/api/settings/user", json=body)
    assert response.status_code == 400
    return response.json()["detail"]["code"]


async def test_settings_api_tells_why_a_model_cannot_be_chosen(
    isolated_db, fake: FakeNanoGPT
) -> None:
    assert _save_error_code({"nanogpt_text_model": "vendor/paid-model"}) == (
        "not_included"
    )
    assert _save_error_code({"nanogpt_image_model": "seedream-lite"}) == "not_included"
    assert _save_error_code({"nanogpt_image_model": "auto-only"}) == "sizes"
    assert _save_error_code({"nanogpt_image_model": "gone"}) == "not_found"

    # サブスクリプション専用のキーでは、対象外の文章モデルは一覧そのものに載らない
    nanogpt_usage.reset_state()
    fake.paid_models = []
    assert _save_error_code({"nanogpt_text_model": "vendor/paid-model"}) == (
        "not_included"
    )

    # 全件が載るキーで見つからなければ、対象外とは言わない
    nanogpt_usage.reset_state()
    fake.usage = usage_payload(billing_mode="payg_only")
    assert _save_error_code({"nanogpt_text_model": "vendor/paid-model"}) == "not_found"

    nanogpt_usage.reset_state()
    fake.connect_error = httpx.ConnectError("offline")
    assert _save_error_code({"nanogpt_text_model": "vendor/paid-model"}) == (
        "list_unavailable"
    )


async def test_models_api_tells_which_picked_models_are_outside_the_subscription(
    isolated_db, fake: FakeNanoGPT
) -> None:
    fake.usage = usage_payload(billing_mode="payg_only")
    fake.all_image_models = [SEEDREAM, BANANA]
    # 対象の画像モデル
    fake.image_models = [BANANA]
    for text_id in ("moonshotai/kimi-k2.6", "vendor/paid-model"):
        await settings_service.update_user_settings(nanogpt_text_model=text_id)
    for image_id in ("banana-lite", "seedream-lite"):
        await settings_service.update_user_settings(nanogpt_image_model=image_id)

    def picked(path: str) -> dict[str, bool | None]:
        with _client() as client:
            models = client.get(path).json()
        return {
            entry["id"]: entry["included"]
            for entry in (*models["text_models"], *models["image_models"])
            if not entry["verified"]
        }

    # 起動し直した直後で、まだ一覧を読んでいない: 対象外とは決めつけない
    nanogpt_usage.reset_state()
    fake.usage = usage_payload(billing_mode="subscription_only")
    fake.paid_models = []
    assert set(picked("/api/nanogpt/models?catalog=false").values()) == {None}

    # 設定画面が読む一覧だけで(全件を読まなくても)対象かどうかが分かる
    assert picked("/api/nanogpt/models") == {
        "moonshotai/kimi-k2.6": True,
        "vendor/paid-model": False,
        "banana-lite": True,
        "seedream-lite": False,
    }
    assert fake.count(PAID_MODELS_PATH) == 1


async def test_pay_as_you_go_key_can_pick_models_outside_the_subscription(
    isolated_db, fake: FakeNanoGPT
) -> None:
    fake.usage = usage_payload(billing_mode="payg_only")

    updated = await settings_service.update_user_settings(
        nanogpt_text_model="vendor/paid-model"
    )

    assert updated["nanogpt_text_model"] == "vendor/paid-model"
    assert nanogpt_config.nanogpt_text_model().thinks is False


async def test_picked_model_can_be_chosen_again_without_the_list(
    isolated_db, fake: FakeNanoGPT
) -> None:
    await settings_service.update_user_settings(
        nanogpt_text_model="moonshotai/kimi-k2.6"
    )
    await settings_service.update_user_settings(nanogpt_text_model="z-ai/glm-5.3")
    nanogpt_usage.reset_state()
    fake.connect_error = httpx.ConnectError("offline")

    updated = await settings_service.update_user_settings(
        nanogpt_text_model="moonshotai/kimi-k2.6"
    )
    assert updated["nanogpt_text_model"] == "moonshotai/kimi-k2.6"
    # 控えの無いモデルは、一覧を読めないと選べない
    with pytest.raises(ValueError, match="Unknown NanoGPT text model"):
        await settings_service.update_user_settings(
            nanogpt_text_model="vendor/paid-model"
        )


# ── 一覧の API ──


def test_catalog_api_lists_verified_first_then_the_rest(fake: FakeNanoGPT) -> None:
    with _client() as client:
        text = client.get("/api/nanogpt/catalog?kind=text").json()
        image = client.get("/api/nanogpt/catalog?kind=image").json()

    assert text["failed"] is False and text["fetched_at"] is not None
    assert text["image_models"] == []
    rows = {row["id"]: row for row in text["text_models"]}
    assert list(rows)[0] == "z-ai/glm-5.4"
    assert rows["z-ai/glm-5.3"]["verified"] is True
    kimi = rows["moonshotai/kimi-k2.6"]
    assert (kimi["verified"], kimi["selectable"], kimi["included"]) == (
        False,
        True,
        True,
    )
    assert (kimi["prompt_usd"], kimi["completion_usd"]) == (0.6, 2.5)
    # サブスクリプション専用のキー(既定の応答)では、対象外は選べない
    assert rows["vendor/paid-model"]["selectable"] is False
    assert rows["vendor/paid-model"]["reason"] == "not_included"

    images = {row["id"]: row for row in image["image_models"]}
    assert list(images)[:4] == ["chroma", "z-image-turbo", "qwen-image", "hidream"]
    assert images["auto-only"]["reason"] == "sizes"
    assert images["seedream-lite"]["reason"] == "not_included"
    # 一覧は 1 回読めば、種類を変えても読み直さない
    assert fake.count(PAID_MODELS_PATH) == 1
    assert fake.count(ALL_IMAGE_MODELS_PATH) == 1


def test_catalog_api_for_a_pay_as_you_go_key(fake: FakeNanoGPT) -> None:
    fake.usage = usage_payload(billing_mode="payg_only")

    with _client() as client:
        usage = client.get("/api/nanogpt/usage").json()
        text = client.get("/api/nanogpt/catalog?kind=text").json()
        image = client.get("/api/nanogpt/catalog?kind=image&refresh=true").json()

    assert (usage["payg_only"], usage["subscription_only"]) == (True, False)
    rows = {row["id"]: row for row in text["text_models"]}
    assert rows["vendor/paid-model"]["selectable"] is True
    images = {row["id"]: row for row in image["image_models"]}
    assert images["seedream-lite"]["selectable"] is True
    assert images["seedream-lite"]["usd_per_image"] == 0.03
    # refresh は読み直す
    assert fake.count(ALL_IMAGE_MODELS_PATH) == 2


def test_catalog_api_without_the_list_returns_the_verified_models(
    fake: FakeNanoGPT,
) -> None:
    fake.connect_error = httpx.ConnectError("offline")

    with _client() as client:
        text = client.get("/api/nanogpt/catalog?kind=text").json()

    assert text["failed"] is True and text["fetched_at"] is None
    assert [row["verified"] for row in text["text_models"]] == [True] * 8


def test_subscription_key_reports_it_is_not_pay_as_you_go(fake: FakeNanoGPT) -> None:
    usage = nanogpt_usage.normalize_usage(usage_payload())

    assert (usage["subscription_only"], usage["payg_only"]) == (True, False)
    assert nanogpt_usage.normalize_usage({})["payg_only"] is None
