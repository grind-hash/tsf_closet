"""LLMService のプロバイダー振り分け（_client_for / _vision_or_edit_client_for）の特性テスト。"""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from PIL import Image

from gateway.consts.lmstudio import LMSTUDIO_ADULT_CONTENT_NOTE
from gateway.consts.nanogpt import NANOGPT_TEXT_TEMPERATURE
from gateway.services import aux_text_routing, lmstudio_config, nanogpt_config
from gateway.services.llm_service import (
    LLMResult,
    LLMService,
    LLMServiceError,
    LLMTextFilteredError,
    filtered_text_raises,
)
from gateway.settings.config import settings
from tests.support.lmstudio import GEMMA, FakeLMStudio
from tests.support.nanogpt import API_KEY as NANOGPT_KEY
from tests.support.nanogpt import CHAT_PATH as NANOGPT_CHAT_PATH
from tests.support.nanogpt import FakeNanoGPT


def _stream_recorder(chunks: list[str], calls: list[dict]):
    async def _stream(system_prompt, user_prompt, **kwargs):
        calls.append({"system": system_prompt, "user": user_prompt, **kwargs})
        for chunk in chunks:
            yield chunk

    return _stream


@pytest.fixture
def service(monkeypatch):
    openrouter_stream_calls: list[dict] = []
    novelai_stream_calls: list[dict] = []
    litellm_stream_calls: list[dict] = []
    fakes = SimpleNamespace(
        openrouter=SimpleNamespace(
            describe_image=AsyncMock(
                return_value=LLMResult(content="or-vision", provider="openrouter")
            ),
            generate_text=AsyncMock(
                return_value=LLMResult(content="or-text", provider="openrouter")
            ),
            generate_text_stream=_stream_recorder(["o", "r"], openrouter_stream_calls),
            stream_calls=openrouter_stream_calls,
        ),
        novelai=SimpleNamespace(
            generate_text=AsyncMock(
                return_value=LLMResult(content="nai-text", provider="novelai")
            ),
            generate_text_stream=_stream_recorder(["n", "a"], novelai_stream_calls),
            stream_calls=novelai_stream_calls,
        ),
        litellm=SimpleNamespace(
            describe_image=AsyncMock(return_value="ll-vision"),
            generate_feeling=AsyncMock(return_value="ll-feeling"),
            generate_text=AsyncMock(return_value="ll-text"),
            generate_feeling_stream=_stream_recorder(["l", "l"], litellm_stream_calls),
            generate_image_edit_prompt=AsyncMock(return_value="ll-edit"),
            stream_calls=litellm_stream_calls,
        ),
    )
    svc = LLMService()
    monkeypatch.setattr(svc, "_get_openrouter_client", lambda: fakes.openrouter)
    monkeypatch.setattr(svc, "_get_novelai_client", lambda: fakes.novelai)
    monkeypatch.setattr(svc, "_get_litellm_client", lambda: fakes.litellm)
    monkeypatch.setattr(settings, "feeling_provider", "selfhost")
    monkeypatch.setattr(settings, "image_description_provider", "selfhost")
    return svc, fakes


async def test_feeling_and_text_use_the_matching_litellm_model(service) -> None:
    svc, fakes = service

    feeling = await svc.generate_feeling("sys", "user")
    text = await svc.generate_text("sys", "user")

    assert (feeling.content, feeling.provider, feeling.model) == (
        "ll-feeling",
        "selfhost",
        settings.litellm_feeling_model,
    )
    assert (text.content, text.model) == ("ll-text", settings.litellm_llm_model)
    fakes.litellm.generate_feeling.assert_awaited_once_with("sys", "user")
    fakes.litellm.generate_text.assert_awaited_once_with("sys", "user")


async def test_novelai_receives_model_override_and_optional_max_tokens(service) -> None:
    svc, fakes = service

    await svc.generate_feeling(
        "sys", "user", provider_override="novelai", novelai_model_override="glm-4-6"
    )
    await svc.generate_feeling(
        "sys", "user", provider_override="novelai", max_tokens=64
    )
    await svc.generate_text("sys", "user", provider_override="novelai")

    calls = [c.kwargs for c in fakes.novelai.generate_text.await_args_list]
    assert calls[0] == {"model_override": "glm-4-6"}
    assert calls[1] == {"model_override": None, "max_tokens": 64}
    assert calls[2] == {"model_override": None}


async def test_openrouter_uses_generate_text_for_every_purpose(service) -> None:
    svc, fakes = service

    feeling = await svc.generate_feeling("sys", "user", provider_override="openrouter")
    text = await svc.generate_text("sys", "user", provider_override="OpenRouter")

    assert feeling.provider == text.provider == "openrouter"
    assert fakes.openrouter.generate_text.await_count == 2


async def test_unknown_provider_falls_back_to_selfhost(service) -> None:
    svc, fakes = service

    result = await svc.generate_text("sys", "user", provider_override="comfyui")

    assert result.provider == "selfhost"
    fakes.litellm.generate_text.assert_awaited_once()


@pytest.fixture
def lmstudio_aux(service, monkeypatch):
    """本文は NovelAI、補助の送り先に準備済みの LM Studio を選んだ構成。"""
    monkeypatch.setattr(settings, "feeling_provider", "novelai")
    lmstudio_config.set_lmstudio_config(mode="local", model=GEMMA)
    aux_text_routing.set_aux_text_provider("lmstudio")
    yield FakeLMStudio().install(monkeypatch)
    aux_text_routing.set_aux_text_provider(None)


async def test_aux_calls_go_to_lmstudio_and_main_text_stays(
    service, lmstudio_aux
) -> None:
    svc, fakes = service

    with aux_text_routing.aux_text_scope():
        aux = await svc.generate_feeling("sys", "user", max_tokens=64)
    main = await svc.generate_feeling("sys", "user")

    assert (aux.content, aux.provider, aux.model) == ("OK", "lmstudio", GEMMA)
    assert aux.cost_usd is None
    body = lmstudio_aux.bodies("/v1/chat/completions")[0]
    assert body["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "user"},
    ]
    # 呼び出し側の小さい上限(NovelAI 向け)は送らない
    assert body["max_tokens"] > 64
    # 本文は NovelAI のまま。LiteLLM へは落ちない
    assert main.provider == "novelai"
    fakes.novelai.generate_text.assert_awaited_once()
    fakes.litellm.generate_text.assert_not_awaited()
    fakes.litellm.generate_feeling.assert_not_awaited()


async def test_adult_content_note_is_added_only_in_its_scope_while_the_setting_is_on(
    service, lmstudio_aux
) -> None:
    svc, fakes = service

    with aux_text_routing.aux_text_scope():
        # 設定が OFF なら、囲んでも足さない
        with lmstudio_config.lmstudio_adult_note_scope():
            await svc.generate_feeling("sys", "user")
        lmstudio_config.set_lmstudio_adult_content(True)
        # 設定が ON でも、囲んでいない生成には足さない
        await svc.generate_feeling("sys", "user")
        with lmstudio_config.lmstudio_adult_note_scope():
            await svc.generate_feeling("sys", "user")
        await svc.generate_feeling("sys", "user")
    # 本文(NovelAI へ送る)は、囲んでも変えない
    with lmstudio_config.lmstudio_adult_note_scope():
        await svc.generate_feeling("sys", "user")

    off, outside, noted, after = lmstudio_aux.bodies("/v1/chat/completions")
    for body in (off, outside, after):
        assert body["messages"][0] == {"role": "system", "content": "sys"}
    # 元の指示のあとに足す(元の指示の決まりを先に読ませる)
    assert noted["messages"] == [
        {"role": "system", "content": f"sys\n{LMSTUDIO_ADULT_CONTENT_NOTE}"},
        {"role": "user", "content": "user"},
    ]
    # 指示の側の歯止めを先に立て、未成年には当てはめない
    assert "unless a rule above forbids it" in LMSTUDIO_ADULT_CONTENT_NOTE
    assert "Never for minors" in LMSTUDIO_ADULT_CONTENT_NOTE
    # NovelAI へ送る本文の指示は変えない
    fakes.novelai.generate_text.assert_awaited_once()
    assert "Adult content" not in str(fakes.novelai.generate_text.await_args)


async def test_lmstudio_failure_is_an_llm_service_error_without_fallback(
    service, lmstudio_aux
) -> None:
    svc, fakes = service
    lmstudio_aux.connect_error = httpx.ConnectError("refused")

    with (
        aux_text_routing.aux_text_scope(),
        pytest.raises(LLMServiceError, match="サーバーが起動しているか"),
    ):
        await svc.generate_text("sys", "user")

    # 選んでいない送り先(NovelAI・LiteLLM・OpenRouter)へは回さない
    fakes.novelai.generate_text.assert_not_awaited()
    fakes.litellm.generate_text.assert_not_awaited()
    fakes.openrouter.generate_text.assert_not_awaited()


async def test_lmstudio_cannot_be_forced_as_a_main_provider(
    service, lmstudio_aux
) -> None:
    svc, fakes = service

    result = await svc.generate_text("sys", "user", provider_override="lmstudio")

    # 上書きに書いても選べる値ではないので、既定(セルフホスト)として扱う
    assert result.provider == "selfhost"
    assert lmstudio_aux.requests == []


async def test_vision_and_edit_prompt_have_no_novelai_path(service) -> None:
    svc, fakes = service

    vision = await svc.describe_image(b"img", "describe", provider_override="novelai")
    edit = await svc.generate_image_edit_prompt(
        instruction="赤いドレス",
        current_description="白いシャツ",
        provider_override="novelai",
        nsfw_mode=False,
    )

    assert (vision.content, vision.provider, vision.model) == (
        "ll-vision",
        "selfhost",
        settings.litellm_llava_model,
    )
    assert (edit.content, edit.provider) == ("ll-edit", "selfhost")
    edit_kwargs = fakes.litellm.generate_image_edit_prompt.await_args.kwargs
    assert edit_kwargs["provider"] == "novelai"
    assert edit_kwargs["instruction"] == "赤いドレス"


async def test_openrouter_edit_prompt_is_built_from_the_shared_prompt_builders(
    service,
) -> None:
    svc, fakes = service

    await svc.generate_image_edit_prompt(
        instruction="赤いドレス",
        current_description="白いシャツ",
        provider_override="openrouter",
        extra_system_suffix="\nSUFFIX",
    )

    system_prompt, user_prompt = fakes.openrouter.generate_text.await_args.args
    assert system_prompt.endswith("SUFFIX")
    assert "赤いドレス" in user_prompt


async def test_stream_passes_provider_specific_arguments(service) -> None:
    svc, fakes = service
    history = [{"role": "user", "content": "before"}]

    def on_usage(cost):
        return None

    assert [
        c
        async for c in svc.generate_feeling_stream(
            "sys",
            "user",
            provider_override="openrouter",
            usage_callback=on_usage,
            history=history,
        )
    ] == ["o", "r"]
    assert fakes.openrouter.stream_calls[0] == {
        "system": "sys",
        "user": "user",
        "usage_callback": on_usage,
        "history": history,
    }

    assert [
        c
        async for c in svc.generate_feeling_stream(
            "sys",
            "user",
            provider_override="novelai",
            novelai_model_override="glm-4-6",
            max_tokens=32,
            history=history,
        )
    ] == ["n", "a"]
    assert fakes.novelai.stream_calls[0] == {
        "system": "sys",
        "user": "user",
        "model_override": "glm-4-6",
        "history": history,
        "max_tokens": 32,
    }

    assert [c async for c in svc.generate_feeling_stream("sys", "user")] == [
        "l",
        "l",
    ]
    assert fakes.litellm.stream_calls[0] == {
        "system": "sys",
        "user": "user",
        "history": None,
    }


@pytest.fixture
def nanogpt(service, monkeypatch):
    """文章も絵の説明も NanoGPT の構成。"""
    monkeypatch.setattr(settings, "feeling_provider", "nanogpt")
    monkeypatch.setattr(settings, "image_description_provider", "nanogpt")
    monkeypatch.setattr(settings, "nanogpt_api_key", NANOGPT_KEY)
    monkeypatch.setattr(settings, "nanogpt_base_url", "https://nano.test")
    return FakeNanoGPT().install(monkeypatch)


def _assert_only_nanogpt_was_called(fakes) -> None:
    fakes.novelai.generate_text.assert_not_awaited()
    fakes.openrouter.generate_text.assert_not_awaited()
    fakes.openrouter.describe_image.assert_not_awaited()
    fakes.litellm.generate_text.assert_not_awaited()
    fakes.litellm.generate_feeling.assert_not_awaited()
    fakes.litellm.describe_image.assert_not_awaited()
    fakes.litellm.generate_image_edit_prompt.assert_not_awaited()


async def test_nanogpt_serves_every_text_purpose_with_the_chosen_model(
    service, nanogpt
) -> None:
    svc, fakes = service
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.7")

    # NovelAI 向けのモデル名と小さい max_tokens は使わない
    feeling = await svc.generate_feeling(
        "sys", "user", novelai_model_override="glm-4-6", max_tokens=64
    )
    text = await svc.generate_text("sys", "user", novelai_model_override="xialong-v1")

    assert (feeling.provider, feeling.model) == ("nanogpt", "z-ai/glm-4.7")
    assert (text.content, text.provider) == ("OK", "nanogpt")
    # 枠内の料金 0 は「料金なし」として返す
    assert feeling.cost_usd is None
    assert feeling.usage.prompt_tokens == 1000
    bodies = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert [body["model"] for body in bodies] == ["z-ai/glm-4.7", "z-ai/glm-4.7"]
    assert all(body["max_tokens"] >= 4096 for body in bodies)
    assert bodies[0]["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "user"},
    ]
    # 文の途中で英語や中国語へ切り替わるのを抑える
    assert [body["temperature"] for body in bodies] == [NANOGPT_TEXT_TEMPERATURE] * 2
    _assert_only_nanogpt_was_called(fakes)


async def test_nanogpt_text_replaces_simplified_characters(service, nanogpt) -> None:
    svc, _fakes = service
    # 后 は日本語でも使う字なので置き換えない
    nanogpt.chat_content = "镜の中の自分に视线を向ける。皇后"
    nanogpt.stream_pieces = ["镜の", "中"]

    feeling = await svc.generate_feeling("sys", "user")
    text = await svc.generate_text("sys", "user")
    chunks = [chunk async for chunk in svc.generate_feeling_stream("sys", "user")]

    assert feeling.content == "鏡の中の自分に視線を向ける。皇后"
    assert text.content == feeling.content
    assert chunks == ["鏡の", "中"]


async def test_nanogpt_stream_stopped_by_a_content_filter_ends_with_what_arrived(
    service, nanogpt
) -> None:
    svc, _fakes = service
    nanogpt.chat_finish_reasons = ["content_filter"]

    # 作り直しの合図を画面へ送れない受け側では、届いた分までを本文にする
    chunks = [chunk async for chunk in svc.generate_feeling_stream("sys", "user")]

    assert chunks == ["こん", "にちは"]


async def test_nanogpt_stream_stop_reaches_receivers_that_can_rewrite(
    service, nanogpt
) -> None:
    svc, _fakes = service
    nanogpt.chat_finish_reasons = ["content_filter"]
    chunks: list[str] = []

    with filtered_text_raises(), pytest.raises(LLMTextFilteredError) as excinfo:
        async for chunk in svc.generate_feeling_stream("sys", "user"):
            chunks.append(chunk)

    # 届いた分を流し終えてから伝わる
    assert chunks == ["こん", "にちは"]
    assert "内容フィルター" in str(excinfo.value)


async def test_nanogpt_text_that_keeps_being_stopped_fails_as_filtered(
    service, nanogpt
) -> None:
    svc, _fakes = service
    nanogpt.chat_finish_reasons = ["content_filter"] * 3

    with pytest.raises(LLMTextFilteredError) as excinfo:
        await svc.generate_feeling("sys", "user")

    # 生成の受け側は、これまでどおり LLMServiceError として受けられる
    assert isinstance(excinfo.value, LLMServiceError)
    assert "内容フィルター" in str(excinfo.value)
    assert nanogpt.count(NANOGPT_CHAT_PATH) == 3


async def test_nanogpt_reads_images_with_the_vision_model(service, nanogpt) -> None:
    svc, fakes = service
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.6")
    source = BytesIO()
    Image.new("RGB", (40, 60), (1, 2, 3)).save(source, format="PNG")

    vision = await svc.describe_image(source.getvalue(), "describe")
    edit = await svc.generate_image_edit_prompt(
        instruction="赤いドレス",
        current_description="白いシャツ",
        extra_system_suffix="\nSUFFIX",
    )

    assert (vision.provider, vision.model) == ("nanogpt", "z-ai/glm-5.4")
    assert edit.provider == "nanogpt"
    vision_body, edit_body = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert vision_body["model"] == "z-ai/glm-5.4"
    parts = vision_body["messages"][0]["content"]
    assert parts[0] == {"type": "text", "text": "describe"}
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    # 編集指示は絵を添えないので、選んだ文章モデルのまま
    assert edit_body["model"] == "z-ai/glm-4.6"
    assert edit_body["messages"][0]["content"].endswith("SUFFIX")
    assert "赤いドレス" in edit_body["messages"][1]["content"]
    # 絵を読む生成と編集指示には temperature を送らない(提供元の既定のまま)
    assert "temperature" not in vision_body
    assert "temperature" not in edit_body
    _assert_only_nanogpt_was_called(fakes)


async def test_nanogpt_stream_carries_history_and_reports_the_charge(
    service, nanogpt
) -> None:
    svc, fakes = service
    charged: list[float | None] = []

    chunks = [
        chunk
        async for chunk in svc.generate_feeling_stream(
            "sys",
            "user",
            novelai_model_override="glm-4-6",
            max_tokens=128,
            usage_callback=charged.append,
            history=[{"role": "assistant", "content": "前の返事"}],
        )
    ]

    assert chunks == ["こん", "にちは"]
    assert charged == [0.0]
    body = nanogpt.bodies(NANOGPT_CHAT_PATH)[0]
    assert body["model"] == "z-ai/glm-5.4"
    assert body["temperature"] == NANOGPT_TEXT_TEMPERATURE
    assert [message["role"] for message in body["messages"]] == [
        "system",
        "assistant",
        "user",
    ]
    assert fakes.novelai.stream_calls == []
    assert fakes.litellm.stream_calls == []


async def test_nanogpt_failure_is_an_llm_service_error_without_fallback(
    service, nanogpt
) -> None:
    svc, fakes = service
    nanogpt.errors = [(402, {"error": {"message": "Insufficient balance"}}, {})]

    with pytest.raises(LLMServiceError, match="NanoGPT"):
        await svc.generate_text("sys", "user")

    nanogpt.errors = [(401, {"error": {"message": "Invalid API key"}}, {})]
    with pytest.raises(LLMServiceError, match="NanoGPT"):
        async for _ in svc.generate_feeling_stream("sys", "user"):
            pass

    _assert_only_nanogpt_was_called(fakes)
    assert fakes.litellm.stream_calls == []


def _png_bytes() -> bytes:
    source = BytesIO()
    Image.new("RGB", (40, 60), (1, 2, 3)).save(source, format="PNG")
    return source.getvalue()


async def test_nanogpt_image_prompt_is_built_from_the_current_picture(
    service, nanogpt, monkeypatch
) -> None:
    svc, fakes = service
    # 文章が別のプロバイダーでも、NanoGPT の画像向けのプロンプトは NanoGPT で作る
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    monkeypatch.setattr(settings, "feeling_provider", "novelai")
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.7")
    nanogpt.chat_content = '  {"character": "1girl", "scene": "cafe"}  '

    generated = await svc.generate_novelai_image_prompt(
        instruction="赤いドレス",
        previous_prompt="1girl, white shirt",
        novelai_model_override="glm-4-6",
        image_bytes=_png_bytes(),
    )

    assert generated == '{"character": "1girl", "scene": "cafe"}'
    [body] = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert body["model"] == "z-ai/glm-5.4"
    system, user = body["messages"]
    assert "It never sees the previous picture" in system["content"]
    assert "trust the image" in system["content"]
    assert "1girl, white shirt" in user["content"][0]["text"]
    assert user["content"][1]["image_url"]["url"].startswith("data:image/jpeg")
    _assert_only_nanogpt_was_called(fakes)


async def test_nanogpt_image_prompt_without_a_picture_uses_the_text_model(
    service, nanogpt, monkeypatch
) -> None:
    svc, fakes = service
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.7")

    await svc.generate_novelai_image_prompt(instruction="赤いドレス")

    [body] = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert body["model"] == "z-ai/glm-4.7"
    system, user = body["messages"]
    assert "It never sees the previous picture" in system["content"]
    assert "trust the image" not in system["content"]
    assert isinstance(user["content"], str)


async def test_novelai_picture_prompt_is_written_by_nanogpt_without_the_picture(
    service, nanogpt, monkeypatch
) -> None:
    svc, fakes = service
    # 絵だけ NovelAI で描く構成(文章は NanoGPT)。絵のタグづくりも NanoGPT で行い、
    # NovelAI の文章 API へは送らない。いまの絵は読ませない
    monkeypatch.setattr(settings, "image_provider", "novelai")
    monkeypatch.setattr(settings, "image_description_provider", "novelai")
    nanogpt_config.set_nanogpt_config(text_model="z-ai/glm-4.7")
    nanogpt.chat_content = "  1girl, red dress  "

    generated = await svc.generate_novelai_image_prompt(
        instruction="赤いドレス",
        previous_prompt="1girl, white shirt",
        novelai_model_override="glm-4-6",
        image_bytes=_png_bytes(),
    )

    assert generated == "1girl, red dress"
    [body] = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert body["model"] == "z-ai/glm-4.7"
    system, user = body["messages"]
    # NovelAI 向けのタグづくりの指示のまま(NanoGPT の画像向けの規則は足さない)
    assert "It never sees the previous picture" not in system["content"]
    assert "trust the image" not in system["content"]
    assert isinstance(user["content"], str)
    assert "1girl, white shirt" in user["content"]
    _assert_only_nanogpt_was_called(fakes)


async def test_nanogpt_image_prompt_retries_once_without_the_picture(
    service, nanogpt, monkeypatch
) -> None:
    svc, fakes = service
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    nanogpt.errors = [(500, {"error": {"message": "vision failed"}}, {})]

    generated = await svc.generate_novelai_image_prompt(
        instruction="赤いドレス", image_bytes=_png_bytes()
    )

    assert generated == "OK"
    first, second = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert isinstance(first["messages"][1]["content"], list)
    assert isinstance(second["messages"][1]["content"], str)

    # 壊れた画像は添えずに作る
    nanogpt.requests.clear()
    await svc.generate_novelai_image_prompt(instruction="赤", image_bytes=b"broken")
    [body] = nanogpt.bodies(NANOGPT_CHAT_PATH)
    assert isinstance(body["messages"][1]["content"], str)
    _assert_only_nanogpt_was_called(fakes)


async def test_nanogpt_image_prompt_does_not_retry_when_the_allowance_is_gone(
    service, nanogpt, monkeypatch
) -> None:
    svc, fakes = service
    monkeypatch.setattr(settings, "image_provider", "nanogpt")
    nanogpt.errors = [(402, {"error": {"message": "Insufficient balance"}}, {})]

    with pytest.raises(LLMServiceError, match="NanoGPT"):
        await svc.generate_novelai_image_prompt(
            instruction="赤いドレス", image_bytes=_png_bytes()
        )

    assert nanogpt.count(NANOGPT_CHAT_PATH) == 1
