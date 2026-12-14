"""services/nanogpt_client.py と nanogpt_usage.py: 送る項目・失敗の振り分け・台帳。"""

from __future__ import annotations

import base64
import logging
from io import BytesIO

import httpx
import pytest
from PIL import Image

from gateway.consts.nanogpt import (
    NANOGPT_MIN_MAX_TOKENS,
    NANOGPT_TEXT_FILTER_RETRIES,
    NANOGPT_TEXT_MODELS,
    NANOGPT_THINKING_EXTRA_TOKENS,
    find_image_model,
)
from gateway.services import nanogpt_client, nanogpt_config, nanogpt_usage, providers
from tests.support.nanogpt import (
    API_KEY,
    CHAT_PATH,
    IMAGE_PATH,
    USAGE_PATH,
    FakeNanoGPT,
    jpeg_bytes,
    usage_payload,
)

MESSAGES = [{"role": "user", "content": "こんにちは"}]

# 従量課金へ切り替わるため、送ってはいけない項目
_FORBIDDEN_KEYS = {
    "provider",
    "billing_mode",
    "cache_control",
    "negative_prompt",
    "reasoning",
    "reasoning_effort",
}


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeNanoGPT:
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", API_KEY)
    monkeypatch.setattr(providers.settings, "nanogpt_base_url", "https://nano.test")

    async def no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(nanogpt_client.asyncio, "sleep", no_sleep)
    return FakeNanoGPT().install(monkeypatch)


def _png(size: tuple[int, int] = (20, 30), *, alpha: bool = False) -> bytes:
    buffer = BytesIO()
    Image.new("RGBA" if alpha else "RGB", size, (10, 20, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.asyncio
async def test_chat_sends_only_allowed_fields_and_raises_small_max_tokens(
    fake: FakeNanoGPT,
) -> None:
    result = await nanogpt_client.chat(MESSAGES, max_tokens=256)

    assert result.content == "OK"
    assert result.model == "z-ai/glm-5.3"
    assert (result.prompt_tokens, result.completion_tokens) == (1000, 500)
    body = fake.bodies(CHAT_PATH)[0]
    assert set(body) == {"model", "messages", "max_tokens", "usage"}
    assert body["max_tokens"] == NANOGPT_MIN_MAX_TOKENS
    assert not (_FORBIDDEN_KEYS & set(body))
    headers = fake.requests[0].headers
    assert "x-provider" not in headers
    assert "x-billing-mode" not in headers


@pytest.mark.asyncio
async def test_temperature_is_sent_only_when_given(fake: FakeNanoGPT) -> None:
    await nanogpt_client.chat(MESSAGES, temperature=0.7)
    _ = [piece async for piece in nanogpt_client.chat_stream(MESSAGES, temperature=0.7)]
    _ = [piece async for piece in nanogpt_client.chat_stream(MESSAGES)]

    plain, stream, default_stream = fake.bodies(CHAT_PATH)
    assert plain["temperature"] == stream["temperature"] == 0.7
    # 省いたら送らない(提供元の既定)
    assert "temperature" not in default_stream
    assert not (_FORBIDDEN_KEYS & (set(plain) | set(stream)))


@pytest.mark.asyncio
async def test_chat_keeps_a_larger_max_tokens_and_uses_the_chosen_model(
    fake: FakeNanoGPT,
) -> None:
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.7")

    result = await nanogpt_client.chat(MESSAGES, max_tokens=8000)

    body = fake.bodies(CHAT_PATH)[0]
    assert body["model"] == "z-ai/glm-4.7"
    assert body["max_tokens"] == 8000
    assert result.model == "z-ai/glm-4.7"


@pytest.mark.asyncio
async def test_thinking_model_gets_room_for_its_reasoning(fake: FakeNanoGPT) -> None:
    nanogpt_config.set_nanogpt_config(text_model="xiaomi/mimo-v2.6-pro")

    await nanogpt_client.chat(MESSAGES, max_tokens=256)
    _ = [piece async for piece in nanogpt_client.chat_stream(MESSAGES, max_tokens=6000)]

    plain, stream = fake.bodies(CHAT_PATH)
    assert plain["model"] == stream["model"] == "xiaomi/mimo-v2.6-pro"
    assert plain["max_tokens"] == (
        NANOGPT_MIN_MAX_TOKENS + NANOGPT_THINKING_EXTRA_TOKENS
    )
    assert stream["max_tokens"] == 6000 + NANOGPT_THINKING_EXTRA_TOKENS
    # 思考を止める指定は送らない
    assert not (_FORBIDDEN_KEYS & (set(plain) | set(stream)))


@pytest.mark.asyncio
async def test_only_thinking_models_get_the_extra_room(fake: FakeNanoGPT) -> None:
    for model in NANOGPT_TEXT_MODELS:
        if model.thinks:
            continue
        fake.requests.clear()
        nanogpt_config.set_nanogpt_config(text_model=model.id)

        await nanogpt_client.chat(MESSAGES, max_tokens=256)

        body = fake.bodies(CHAT_PATH)[0]
        assert (body["model"], body["max_tokens"]) == (model.id, NANOGPT_MIN_MAX_TOKENS)


def test_picture_reading_stays_on_the_vision_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(providers.settings, "nanogpt_vision_model", "z-ai/glm-5.4")
    # 画像を読めても、成人向けの絵で確かめていないモデルには読ませない
    for model_id in ("google/gemma-4-31b-it", "xiaomi/mimo-v2.6-pro"):
        nanogpt_config.set_nanogpt_config(text_model=model_id)
        assert nanogpt_config.nanogpt_text_model().id == model_id
        assert nanogpt_config.nanogpt_vision_model_id() == "z-ai/glm-5.4"


@pytest.mark.asyncio
async def test_chat_strips_think_blocks_and_rejects_empty(fake: FakeNanoGPT) -> None:
    fake.chat_content = "<think>考え中</think>\n本文"
    assert (await nanogpt_client.chat(MESSAGES)).content == "本文"

    fake.chat_content = ""
    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)
    assert excinfo.value.kind == "empty"


@pytest.mark.asyncio
async def test_chat_without_key_fails_before_sending(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", "your_api_key_here")

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)

    assert excinfo.value.kind == "not_configured"
    assert fake.requests == []


@pytest.mark.asyncio
async def test_rate_limit_is_retried_once(fake: FakeNanoGPT) -> None:
    fake.errors = [(429, {"error": {"message": "Too many requests"}}, {})]

    result = await nanogpt_client.chat(MESSAGES)

    assert result.content == "OK"
    assert fake.count(CHAT_PATH) == 2


@pytest.mark.asyncio
async def test_second_rate_limit_and_long_retry_after_fail(fake: FakeNanoGPT) -> None:
    limited = (429, {"error": {"message": "Too many requests"}}, {})
    fake.errors = [limited, limited]
    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)
    assert excinfo.value.kind == "rate_limited"
    assert fake.count(CHAT_PATH) == 2

    fake.requests.clear()
    fake.errors = [
        (429, {"error": {"message": "Too many requests"}}, {"Retry-After": "600"})
    ]
    with pytest.raises(nanogpt_client.NanoGPTError):
        await nanogpt_client.chat(MESSAGES)
    assert fake.count(CHAT_PATH) == 1


@pytest.mark.parametrize(
    ("status", "message", "kind"),
    [
        (401, "Invalid API key", "unauthorized"),
        (403, "Forbidden", "unauthorized"),
        (402, "Payment required", "quota_text"),
        (429, "Weekly limit reached for input tokens", "quota_text"),
        (403, "Subscription allowance exhausted", "quota_text"),
        (400, "Invalid value", "http"),
        (500, "Server error", "http"),
    ],
)
@pytest.mark.asyncio
async def test_http_errors_are_classified(
    fake: FakeNanoGPT, status: int, message: str, kind: str
) -> None:
    fake.errors = [(status, {"error": {"message": message}}, {})]

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)

    assert excinfo.value.kind == kind
    assert excinfo.value.status == status
    # 枠切れはやり直さない
    assert fake.count(CHAT_PATH) == 1
    assert API_KEY not in nanogpt_client.failure_message(excinfo.value)


@pytest.mark.asyncio
async def test_transport_errors_are_classified(fake: FakeNanoGPT) -> None:
    fake.connect_error = httpx.ReadTimeout("slow")
    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)
    assert excinfo.value.kind == "timeout"

    fake.connect_error = httpx.ConnectError("down")
    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)
    assert excinfo.value.kind == "unreachable"


@pytest.mark.asyncio
async def test_stream_yields_content_and_reports_usage(fake: FakeNanoGPT) -> None:
    fake.chat_usage = {"prompt_tokens": 200, "completion_tokens": 50, "cost": 0.25}
    charged: list[float | None] = []

    pieces = [
        piece
        async for piece in nanogpt_client.chat_stream(
            MESSAGES, max_tokens=1024, on_usage=charged.append
        )
    ]

    assert pieces == ["こん", "にちは"]
    assert charged == [0.25]
    body = fake.bodies(CHAT_PATH)[0]
    assert body["stream"] is True
    assert body["stream_options"] == {"include_usage": True}
    assert body["max_tokens"] == NANOGPT_MIN_MAX_TOKENS
    assert not (_FORBIDDEN_KEYS & set(body))
    ledger = nanogpt_usage.ledger_snapshot()
    assert ledger["text_requests"] == 1
    assert ledger["charged_usd"] == pytest.approx(0.25)


@pytest.mark.asyncio
async def test_chat_retries_when_a_content_filter_stops_the_text(
    fake: FakeNanoGPT,
) -> None:
    fake.chat_finish_reasons = ["content_filter"]
    fake.chat_contents = ["途中まで書いたところで", "最後まで書けた。"]
    fake.chat_usage = {"prompt_tokens": 100, "completion_tokens": 40, "cost": 0.5}

    result = await nanogpt_client.chat(MESSAGES)

    assert result.content == "最後まで書けた。"
    assert fake.count(CHAT_PATH) == 2
    # 止められた回のぶんも、使った量と料金に数える
    assert result.prompt_tokens == 200
    assert result.completion_tokens == 80
    assert result.charged_usd == pytest.approx(1.0)
    assert nanogpt_usage.ledger_snapshot()["text_requests"] == 2


@pytest.mark.asyncio
async def test_chat_gives_up_when_the_content_filter_keeps_stopping_it(
    fake: FakeNanoGPT,
) -> None:
    attempts = 1 + NANOGPT_TEXT_FILTER_RETRIES
    fake.chat_finish_reasons = ["content_filter"] * attempts
    fake.chat_content = "途中まで書いたところで"

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.chat(MESSAGES)

    # 途中までの文章は返さない
    assert excinfo.value.kind == "text_filtered"
    assert fake.count(CHAT_PATH) == attempts
    assert "内容フィルター" in nanogpt_client.failure_message(excinfo.value)


@pytest.mark.asyncio
async def test_chat_cut_at_max_tokens_is_returned_with_a_warning(
    fake: FakeNanoGPT, caplog: pytest.LogCaptureFixture
) -> None:
    fake.chat_finish_reasons = ["length"]
    fake.chat_content = "上限まで書いた"

    with caplog.at_level(logging.WARNING, logger=nanogpt_client.__name__):
        result = await nanogpt_client.chat(MESSAGES)

    assert result.content == "上限まで書いた"
    assert fake.count(CHAT_PATH) == 1
    assert "reached max_tokens" in caplog.text


@pytest.mark.asyncio
async def test_stream_stopped_by_a_content_filter_raises_after_its_pieces(
    fake: FakeNanoGPT,
) -> None:
    fake.chat_finish_reasons = ["content_filter"]
    fake.chat_usage = {"prompt_tokens": 200, "completion_tokens": 50, "cost": 0.25}
    charged: list[float | None] = []
    pieces: list[str] = []

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        async for piece in nanogpt_client.chat_stream(
            MESSAGES, on_usage=charged.append
        ):
            pieces.append(piece)

    assert excinfo.value.kind == "text_filtered"
    assert pieces == ["こん", "にちは"]
    # 止められた回も使った量に数える。やり直すかどうかは受け側が決める
    assert charged == [0.25]
    assert fake.count(CHAT_PATH) == 1


@pytest.mark.asyncio
async def test_stream_without_a_terminal_marker_keeps_its_pieces(
    fake: FakeNanoGPT, caplog: pytest.LogCaptureFixture
) -> None:
    fake.chat_finish_reasons = [None]
    fake.stream_done = False

    with caplog.at_level(logging.WARNING, logger=nanogpt_client.__name__):
        pieces = [piece async for piece in nanogpt_client.chat_stream(MESSAGES)]

    assert pieces == ["こん", "にちは"]
    assert "without a terminal marker" in caplog.text


@pytest.mark.asyncio
async def test_stream_that_ends_normally_logs_no_warning(
    fake: FakeNanoGPT, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=nanogpt_client.__name__):
        pieces = [piece async for piece in nanogpt_client.chat_stream(MESSAGES)]

    assert pieces == ["こん", "にちは"]
    assert caplog.text == ""


@pytest.mark.asyncio
async def test_stream_without_any_content_is_reported_as_empty(
    fake: FakeNanoGPT,
) -> None:
    # 思考するモデルが、考えるだけで出力の上限を使い切った形(本文が 1 字も届かない)
    fake.stream_pieces = []
    fake.chat_finish_reasons = ["length"]
    fake.chat_usage = {"prompt_tokens": 200, "completion_tokens": 8192, "cost": 0.0}
    charged: list[float | None] = []

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        async for _ in nanogpt_client.chat_stream(MESSAGES, on_usage=charged.append):
            pass

    assert excinfo.value.kind == "empty"
    assert "本文を返しませんでした" in nanogpt_client.failure_message(excinfo.value)
    # 本文が無くても、使った量は数える
    assert charged == [0.0]
    assert fake.count(CHAT_PATH) == 1


@pytest.mark.asyncio
async def test_stream_error_before_content_is_classified(fake: FakeNanoGPT) -> None:
    fake.errors = [(402, {"error": {"message": "Insufficient balance"}}, {})]

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        async for _ in nanogpt_client.chat_stream(MESSAGES):
            pass

    assert excinfo.value.kind == "quota_text"


@pytest.mark.asyncio
async def test_ledger_reference_cost_uses_model_prices(fake: FakeNanoGPT) -> None:
    # 既定の glm-5.3: 入力 $0.6 / 出力 $1.1 (100 万トークンあたり)
    await nanogpt_client.chat(MESSAGES)

    ledger = nanogpt_usage.ledger_snapshot()
    assert ledger["reference_usd"] == pytest.approx((1000 * 0.6 + 500 * 1.1) / 1e6)
    assert ledger["charged_usd"] == 0
    assert ledger["text_requests"] == 1
    assert "revision" not in ledger


@pytest.mark.asyncio
async def test_catalog_overrides_prices_and_multiplier(fake: FakeNanoGPT) -> None:
    fake.models = [
        {
            "id": "z-ai/glm-5.4",
            "pricing": {"prompt": 2.0, "completion": 6.0},
            "subscription": {"included": True, "inputTokenMultiplier": 3},
        },
        {"id": "unknown/model", "pricing": {"prompt": 9, "completion": 9}},
    ]
    fake.image_models = [
        {"id": "chroma", "pricing": {"per_image": {"1024x1024": 0.03, "auto": 0.05}}}
    ]

    assert await nanogpt_usage.refresh_catalog() is True

    assert nanogpt_usage.text_pricing("z-ai/glm-5.4") == (2.0, 6.0, 3)
    # 一覧に無いモデルは定数の値
    assert nanogpt_usage.text_pricing("z-ai/glm-4.6") == (0.55, 2.2, 1)
    assert nanogpt_usage.image_pricing("chroma") == 0.05
    entries = {item["id"]: item for item in nanogpt_usage.text_model_entries()}
    assert entries["z-ai/glm-5.4"]["input_multiplier"] == 3
    assert "unknown/model" not in entries


@pytest.mark.asyncio
async def test_chroma_image_sends_no_seed_and_returns_png(fake: FakeNanoGPT) -> None:
    result = await nanogpt_client.generate_image(
        prompt="1girl, smile", size="portrait", seed=123, source_image=_png()
    )

    body = fake.bodies(IMAGE_PATH)[0]
    assert body == {
        "model": "chroma",
        "prompt": "1girl, smile",
        "n": 1,
        "size": "1024x1536",
        "response_format": "b64_json",
    }
    assert result.images[0][:8] == b"\x89PNG\r\n\x1a\n"
    assert result.model == "chroma"
    ledger = nanogpt_usage.ledger_snapshot()
    assert ledger["images"] == 1
    assert ledger["reference_usd"] == pytest.approx(0.0255)


@pytest.mark.asyncio
async def test_seed_and_size_follow_the_model(fake: FakeNanoGPT) -> None:
    nanogpt_config.set_nanogpt_config(image_model="z-image-turbo")

    await nanogpt_client.generate_image(prompt="x" * 2000, size="landscape", seed=7)

    body = fake.bodies(IMAGE_PATH)[0]
    assert body["model"] == "z-image-turbo"
    assert body["size"] == "1536*1024"
    assert body["seed"] == 7
    # プロンプトはモデルの上限まで
    assert len(body["prompt"]) == 1200


@pytest.mark.asyncio
async def test_edit_model_sends_the_source_as_a_small_jpeg(fake: FakeNanoGPT) -> None:
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")

    await nanogpt_client.generate_image(
        prompt="Change the dress to red.",
        size=None,
        seed=5,
        source_image=_png((3000, 2000), alpha=True),
    )

    body = fake.bodies(IMAGE_PATH)[0]
    assert body["size"] == "768x1024"
    assert "seed" not in body
    header, encoded = body["imageDataUrl"].split(",", 1)
    assert header == "data:image/jpeg;base64"
    with Image.open(BytesIO(base64.b64decode(encoded))) as image:
        assert image.format == "JPEG"
        assert max(image.size) == 1536


@pytest.mark.asyncio
async def test_image_returned_as_url_is_downloaded(fake: FakeNanoGPT) -> None:
    fake.image_item = {"url": "https://files.example/image.jpg"}
    fake.image_cost = 0.02

    result = await nanogpt_client.generate_image(prompt="tree")

    assert result.images[0][:8] == b"\x89PNG\r\n\x1a\n"
    assert result.charged_usd == pytest.approx(0.02)
    assert nanogpt_usage.ledger_snapshot()["charged_usd"] == pytest.approx(0.02)

    fake.image_item = {"url": "http://files.example/image.jpg"}
    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.generate_image(prompt="tree")
    assert excinfo.value.kind == "invalid_response"


@pytest.mark.asyncio
async def test_image_is_not_sent_when_the_daily_allowance_is_used_up(
    fake: FakeNanoGPT,
) -> None:
    fake.usage = usage_payload(images_used=100)

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.generate_image(prompt="tree")

    assert excinfo.value.kind == "quota_image"
    assert fake.count(IMAGE_PATH) == 0


@pytest.mark.asyncio
async def test_image_is_sent_when_the_key_may_overflow_to_balance(
    fake: FakeNanoGPT,
) -> None:
    fake.usage = usage_payload(images_used=100, billing_mode="subscription_first")

    await nanogpt_client.generate_image(prompt="tree")

    assert fake.count(IMAGE_PATH) == 1


@pytest.mark.asyncio
async def test_image_quota_error_from_the_server_is_classified(
    fake: FakeNanoGPT,
) -> None:
    fake.errors = [(429, {"error": {"message": "Daily limit reached"}}, {})]

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.generate_image(prompt="tree")

    assert excinfo.value.kind == "quota_image"
    assert fake.count(IMAGE_PATH) == 1


@pytest.mark.asyncio
async def test_image_content_filter_rejection_is_classified(
    fake: FakeNanoGPT,
) -> None:
    detail = (
        "Content flagged as potentially sensitive. Please try different prompts "
        "or images. You have not been charged for this request."
    )
    fake.errors = [(400, {"error": {"message": detail}}, {})]

    with pytest.raises(nanogpt_client.NanoGPTError) as excinfo:
        await nanogpt_client.generate_image(prompt="tree")

    assert excinfo.value.kind == "content_flagged"
    message = nanogpt_client.failure_message(excinfo.value)
    assert "内容フィルター" in message
    assert "Content flagged" in message
    # 断られた生成は枚数に数えない
    assert nanogpt_usage.ledger_snapshot()["images"] == 0


@pytest.mark.asyncio
async def test_usage_is_normalized_and_cached(fake: FakeNanoGPT) -> None:
    usage = await nanogpt_usage.get_usage()

    assert usage["configured"] is True
    assert usage["active"] is True
    assert usage["subscription_only"] is True
    assert usage["degraded"] is False
    assert usage["error"] is None
    assert usage["weekly_input_tokens"] == {
        "used": 10494,
        "limit": 60000000,
        "remaining": 59989506,
        "reset_at": 1797206400000,
    }
    assert usage["daily_images"] == {
        "used": 8,
        "limit": 100,
        "remaining": 92,
        "reset_at": 1796688000000,
    }
    assert usage["ledger"]["boot_id"]

    # 生成が無ければ読み直さない
    await nanogpt_usage.get_usage()
    await nanogpt_usage.get_usage(force=True)
    assert fake.count(USAGE_PATH) == 1


@pytest.mark.asyncio
async def test_usage_is_refetched_after_a_generation(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = {"now": 1000.0}
    monkeypatch.setattr(nanogpt_usage.time, "monotonic", lambda: clock["now"])
    await nanogpt_usage.get_usage()
    await nanogpt_client.chat(MESSAGES)

    # 生成の直後は、最短の間隔が空くまで前回の値
    await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 1

    clock["now"] += 6
    fake.usage = usage_payload(tokens_used=20000)
    usage = await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 2
    assert usage["weekly_input_tokens"]["used"] == 20000

    # 生成が無くても、時間が経てば読み直す
    clock["now"] += 301
    await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 3


@pytest.mark.asyncio
async def test_usage_counts_generations_until_the_next_refetch(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = {"now": 1000.0}
    monkeypatch.setattr(nanogpt_usage.time, "monotonic", lambda: clock["now"])
    before = await nanogpt_usage.get_usage()
    await nanogpt_client.chat(MESSAGES)
    nanogpt_usage.record_image("chroma", 2, None)

    # 最短の間隔が空くまでは問い合わせ直さず、手元で数えた分を引く
    usage = await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 1
    assert usage["daily_images"]["remaining"] == before["daily_images"]["remaining"] - 2
    assert usage["daily_images"]["used"] == before["daily_images"]["used"] + 2
    multiplier = nanogpt_usage.text_pricing(nanogpt_config.nanogpt_text_model().id)[2]
    assert (
        usage["weekly_input_tokens"]["used"]
        == before["weekly_input_tokens"]["used"]
        + fake.chat_usage["prompt_tokens"] * multiplier
    )
    assert "weighted_input_tokens" not in usage["ledger"]

    # 問い合わせ直したら NanoGPT の値に戻す(二重に引かない)
    clock["now"] += 6
    fake.usage = usage_payload(images_used=10)
    usage = await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 2
    assert usage["daily_images"]["remaining"] == 90


@pytest.mark.asyncio
async def test_usage_is_refetched_after_the_quota_reset_time(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    reset_at_ms = fake.usage["dailyImages"]["resetAt"]
    clock = {"now": 1000.0, "wall": reset_at_ms / 1000 - 60}
    monkeypatch.setattr(nanogpt_usage.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(nanogpt_usage.time, "time", lambda: clock["wall"])
    fake.usage = usage_payload(images_used=100)
    usage = await nanogpt_usage.get_usage()
    assert usage["daily_images"]["remaining"] == 0

    # リセットの時刻の前は、時間が経つまで前回の値
    clock["now"] += 30
    clock["wall"] += 30
    await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 1

    # リセットの時刻を過ぎたら読み直す(枠が戻ったあとも止めたままにしない)
    clock["now"] += 40
    clock["wall"] += 40
    payload = usage_payload(images_used=0)
    payload["dailyImages"]["resetAt"] = reset_at_ms + 86_400_000
    payload["weeklyInputTokens"]["resetAt"] = reset_at_ms + 7 * 86_400_000
    fake.usage = payload
    usage = await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 2
    assert usage["daily_images"]["remaining"] == 100

    # 読み直したあとは、次のリセットまで繰り返さない
    clock["now"] += 30
    clock["wall"] += 30
    await nanogpt_usage.get_usage()
    assert fake.count(USAGE_PATH) == 2


@pytest.mark.asyncio
async def test_usage_failure_keeps_the_previous_values(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = {"now": 1000.0}
    monkeypatch.setattr(nanogpt_usage.time, "monotonic", lambda: clock["now"])
    await nanogpt_usage.get_usage()
    fake.usage_status = 503
    clock["now"] += 301

    usage = await nanogpt_usage.get_usage()

    assert usage["error"] == "http"
    assert usage["daily_images"]["remaining"] == 92


@pytest.mark.asyncio
async def test_usage_failure_is_reported_until_the_next_successful_fetch(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = {"now": 1000.0}
    monkeypatch.setattr(nanogpt_usage.time, "monotonic", lambda: clock["now"])
    await nanogpt_usage.get_usage()
    fake.usage_status = 503
    clock["now"] += 10
    failed = await nanogpt_usage.get_usage(force=True)
    assert failed["error"] == "http"
    assert fake.count(USAGE_PATH) == 2

    # 間隔を空けるあいだは問い合わせ直さないが、前回の値を新しい値として返さない
    clock["now"] += 1
    usage = await nanogpt_usage.get_usage(force=True)
    assert fake.count(USAGE_PATH) == 2
    assert usage["error"] == "http"
    assert usage["daily_images"]["remaining"] == 92

    # 読めたら失敗の印を外す
    fake.usage_status = 200
    clock["now"] += 6
    usage = await nanogpt_usage.get_usage(force=True)
    assert fake.count(USAGE_PATH) == 3
    assert usage["error"] is None


@pytest.mark.asyncio
async def test_usage_without_key_and_with_missing_counters(
    fake: FakeNanoGPT, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake.usage = {"active": True, "dailyImages": None, "degraded": True}
    usage = await nanogpt_usage.get_usage()
    assert usage["degraded"] is True
    assert usage["daily_images"] is None
    assert usage["subscription_only"] is None
    # 枠が読めないときは止めない
    assert nanogpt_usage.image_quota_exhausted(usage) is False

    nanogpt_usage.reset_state()
    monkeypatch.setattr(providers.settings, "nanogpt_api_key", "")
    usage = await nanogpt_usage.get_usage()
    assert usage["configured"] is False
    assert fake.count(USAGE_PATH) == 1


def test_config_falls_back_to_defaults_and_picks_the_vision_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert nanogpt_config.nanogpt_text_model().id == "z-ai/glm-5.3"
    assert nanogpt_config.nanogpt_image_model().id == "chroma"
    assert nanogpt_config.nanogpt_image_model_edits() is False

    nanogpt_config.set_nanogpt_config(text_model="bogus", image_model="qwen-image")
    assert nanogpt_config.nanogpt_text_model().id == "z-ai/glm-5.3"
    assert nanogpt_config.nanogpt_image_model_edits() is True

    # 画像を読めない文章モデルのときは、絵を読むモデルを別に使う
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.6")
    assert nanogpt_config.nanogpt_vision_model_id() == "z-ai/glm-5.4"
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-5.4")
    monkeypatch.setattr(providers.settings, "nanogpt_vision_model", "z-ai/glm-4.6v")
    assert nanogpt_config.nanogpt_vision_model_id() == "z-ai/glm-5.4"

    hidream = find_image_model("hidream")
    assert nanogpt_config.nanogpt_image_size("landscape", hidream) == "1248x832"
    assert nanogpt_config.nanogpt_image_size("wide", hidream) == "832x1248"


def test_vision_content_carries_a_downscaled_jpeg() -> None:
    content = nanogpt_client.vision_user_content("describe", _png((2000, 1000)))

    assert content[0] == {"type": "text", "text": "describe"}
    encoded = content[1]["image_url"]["url"].split(",", 1)[1]
    with Image.open(BytesIO(base64.b64decode(encoded))) as image:
        assert image.size == (768, 384)


def test_jpeg_fixture_is_a_jpeg() -> None:
    assert jpeg_bytes()[:2] == b"\xff\xd8"
