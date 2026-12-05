"""LM Studio への通信(生成・一覧・読み込み)のテスト。代役のサーバーを差し込む。"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from gateway.services import lmstudio_client as client
from gateway.services import lmstudio_config as config
from gateway.services.lmstudio_client import LMStudioClientError, strip_reasoning
from tests.support.lmstudio import GEMMA, FakeLMStudio, native_model

_MESSAGES = [{"role": "user", "content": "hello"}]
_REMOTE_URL = "http://192.168.11.112:1234"
_TOKEN = "sk-lm-secret-token"


@pytest.fixture
def server(monkeypatch) -> FakeLMStudio:
    config.set_lmstudio_config(mode="local", model=GEMMA)
    return FakeLMStudio().install(monkeypatch)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("plain", "plain"),
        ("<think>plan</think>answer", "answer"),
        ("<THINK>a</THINK>one<think>b</think> two", "one two"),
        # 閉じタグだけ(開きタグがテンプレート側で消えた形)は後ろを使う
        ("plan\n</think>\nanswer", "answer"),
        # 開きタグだけ(思考の途中で切れた形)は前を使う
        ("answer<think>unfinished", "answer"),
        ("<think>only thinking</think>", ""),
    ],
)
def test_strip_reasoning(text: str, expected: str) -> None:
    assert strip_reasoning(text) == expected


async def test_generate_sends_openai_style_request(server: FakeLMStudio) -> None:
    text, answered = await client.generate(_MESSAGES)

    assert (text, answered) == ("OK", GEMMA)
    assert server.paths() == ["GET /api/v1/models", "POST /v1/chat/completions"]
    body = server.bodies("/v1/chat/completions")[0]
    assert body == {
        "model": GEMMA,
        "messages": _MESSAGES,
        # 呼び出し側の小さい上限は使わず、既定の上限で送る
        "max_tokens": client.DEFAULT_MAX_TOKENS,
        "stream": False,
        "reasoning_effort": "none",
    }
    assert str(server.requests[-1].url) == "http://127.0.0.1:1234/v1/chat/completions"
    # プロキシの環境変数を使わない
    assert all(kwargs.get("trust_env") is False for kwargs in server.client_kwargs)


async def test_reasoning_is_left_alone_when_the_model_cannot_turn_it_off(
    server: FakeLMStudio,
) -> None:
    server.models = [native_model(contexts=(16384,), reasoning=False)]
    await client.generate(_MESSAGES)
    assert "reasoning_effort" not in server.bodies("/v1/chat/completions")[0]


async def test_generate_works_without_the_native_api(server: FakeLMStudio) -> None:
    server.native = False
    text, _ = await client.generate(_MESSAGES)

    assert text == "OK"
    # 情報が無いので、思考を止める指定も読み込みも行わない
    assert "reasoning_effort" not in server.bodies("/v1/chat/completions")[0]
    assert "POST /api/v1/models/load" not in server.paths()


async def test_list_models_keeps_only_text_models(server: FakeLMStudio) -> None:
    server.models = [
        native_model(contexts=(8192, 16384)),
        native_model("text-embedding-nomic", model_type="embedding"),
        native_model("qwen/qwen3-4b", reasoning=False, max_context_length=32768),
    ]
    models = await client.list_models()

    assert [model.id for model in models] == [GEMMA, "qwen/qwen3-4b"]
    gemma, qwen = models
    assert gemma.loaded and gemma.detailed and gemma.reasoning_can_disable
    assert [item.id for item in gemma.instances] == [GEMMA, f"{GEMMA}:2"]
    assert gemma.context_length == 16384
    assert gemma.size_bytes == 6_300_000_000
    assert not qwen.loaded and qwen.context_length is None
    assert qwen.max_context_length == 32768
    assert qwen.reasoning_can_disable is False


async def test_list_models_falls_back_to_openai_listing(server: FakeLMStudio) -> None:
    server.native = False
    models = await client.list_models()

    assert [(model.id, model.detailed) for model in models] == [(GEMMA, False)]
    assert server.paths() == ["GET /api/v1/models", "GET /v1/models"]


async def test_token_from_settings_then_environment(
    server: FakeLMStudio, monkeypatch
) -> None:
    await client.list_models()
    assert "Authorization" not in server.requests[-1].headers

    monkeypatch.setattr(config.settings, "lmstudio_api_key", "sk-env")
    await client.list_models()
    assert server.requests[-1].headers["Authorization"] == "Bearer sk-env"

    config.set_lmstudio_config(mode="local", model=GEMMA, api_key=_TOKEN)
    await client.list_models()
    assert server.requests[-1].headers["Authorization"] == f"Bearer {_TOKEN}"


async def test_wrong_token_is_unauthorized_without_leaking(
    server: FakeLMStudio,
) -> None:
    server.token = "sk-right"
    config.set_lmstudio_config(
        mode="remote", base_url=_REMOTE_URL, model=GEMMA, api_key=_TOKEN
    )
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)

    assert raised.value.kind == "unauthorized"
    assert raised.value.status == 401
    # エラー文につなぎ先とトークンを入れない
    assert _TOKEN not in str(raised.value)
    assert "192.168.11.112" not in str(raised.value)
    # 認証で止まったら生成は送らない
    assert "POST /v1/chat/completions" not in server.paths()


async def test_remote_without_url_is_not_configured(server: FakeLMStudio) -> None:
    config.set_lmstudio_config(mode="remote", model=GEMMA)
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert raised.value.kind == "not_configured"
    assert server.requests == []


async def test_missing_model_is_not_configured(server: FakeLMStudio) -> None:
    config.set_lmstudio_config(mode="local")
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert raised.value.kind == "not_configured"
    assert server.requests == []


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (httpx.ConnectError("refused"), "unreachable"),
        (httpx.ConnectTimeout("slow"), "unreachable"),
        (httpx.ReadTimeout("slow"), "timeout"),
    ],
)
async def test_connection_failures(
    server: FakeLMStudio, error: Exception, kind: str
) -> None:
    server.connect_error = error
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert raised.value.kind == kind
    assert "127.0.0.1" not in str(raised.value)


async def test_generation_timeout(server: FakeLMStudio) -> None:
    server.chat_error = httpx.ReadTimeout("slow")
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert raised.value.kind == "timeout"


async def test_server_error_keeps_status_and_short_detail(
    server: FakeLMStudio,
) -> None:
    server.chat_status = 500
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert (raised.value.kind, raised.value.status) == ("http", 500)
    assert "model crashed" in str(raised.value)


async def test_non_json_response(server: FakeLMStudio) -> None:
    server.raw_body = b"<html>not json</html>"
    with pytest.raises(LMStudioClientError) as raised:
        await client.list_models()
    assert raised.value.kind == "invalid_response"


@pytest.mark.parametrize("content", ["", None, "   ", "<think>only thinking</think>"])
async def test_empty_content_is_a_failure(
    server: FakeLMStudio, content: str | None
) -> None:
    # 思考の文(reasoning_content)は本文の代わりにしない
    server.chat_content = content
    with pytest.raises(LMStudioClientError) as raised:
        await client.generate(_MESSAGES)
    assert raised.value.kind == "empty"


async def test_think_block_is_removed_from_the_answer(server: FakeLMStudio) -> None:
    server.chat_content = '<think>\nplan\n</think>\n{"value": 1}'
    text, _ = await client.generate(_MESSAGES)
    assert text == '{"value": 1}'


async def test_unloaded_model_is_loaded_before_generating(
    server: FakeLMStudio,
) -> None:
    # LM Studio を起動し直したあと(モデルが外れている)
    server.models = [native_model()]
    await client.generate(_MESSAGES)

    assert server.paths() == [
        "GET /api/v1/models",
        "POST /api/v1/models/load",
        "POST /v1/chat/completions",
    ]
    assert server.bodies("/api/v1/models/load") == [
        {"model": GEMMA, "context_length": 16384}
    ]
    assert server.bodies("/v1/chat/completions")[0]["reasoning_effort"] == "none"


async def test_load_failure_before_generating_still_tries_the_request(
    server: FakeLMStudio,
) -> None:
    server.models = [native_model()]
    server.load_statuses = [500]
    text, _ = await client.generate(_MESSAGES)
    assert text == "OK"


async def test_small_context_instance_is_not_reloaded_by_generate(
    server: FakeLMStudio,
) -> None:
    server.models = [native_model(contexts=(4096,))]
    await client.generate(_MESSAGES)
    assert "POST /api/v1/models/load" not in server.paths()
    assert "POST /api/v1/models/unload" not in server.paths()


async def test_loaded_model_is_remembered_between_calls(
    server: FakeLMStudio,
) -> None:
    await client.generate(_MESSAGES)
    await client.generate(_MESSAGES)
    assert server.paths().count("GET /api/v1/models") == 1

    client.reset_cache()
    await client.generate(_MESSAGES)
    assert server.paths().count("GET /api/v1/models") == 2


async def test_cache_is_per_destination(server: FakeLMStudio) -> None:
    await client.generate(_MESSAGES)
    config.set_lmstudio_config(mode="remote", base_url=_REMOTE_URL, model=GEMMA)
    await client.generate(_MESSAGES)

    assert server.paths().count("GET /api/v1/models") == 2
    assert server.requests[-1].url.host == "192.168.11.112"


async def test_calls_to_the_same_model_run_one_at_a_time(
    server: FakeLMStudio,
) -> None:
    server.chat_delay = 0.02
    await asyncio.gather(*(client.generate(_MESSAGES) for _ in range(3)))

    assert server.max_active_chats == 1
    assert server.paths().count("POST /v1/chat/completions") == 3
    # 読み込みの確認も直列の中で行うので、一覧は 1 回で済む
    assert server.paths().count("GET /api/v1/models") == 1


async def test_parallel_calls_do_not_load_the_model_twice(
    server: FakeLMStudio,
) -> None:
    server.models = [native_model()]
    await asyncio.gather(*(client.generate(_MESSAGES) for _ in range(3)))
    assert server.paths().count("POST /api/v1/models/load") == 1


async def test_download_and_load_requests(server: FakeLMStudio) -> None:
    server.models = [native_model()]
    assert await client.start_download(GEMMA) == {"status": "already_downloaded"}
    assert server.bodies("/api/v1/models/download") == [{"model": GEMMA}]

    with pytest.raises(LMStudioClientError) as raised:
        await client.download_status("job-unknown")
    assert raised.value.kind == "not_found"

    loaded = await client.load_model(GEMMA, 8192)
    assert loaded["instance_id"] == GEMMA
    await client.unload_instance(GEMMA)
    assert server.models[0]["loaded_instances"] == []


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("unreachable", "サーバーが起動しているか"),
        ("timeout", "時間内に返りませんでした"),
        ("unauthorized", "トークンを確かめてください"),
        ("not_configured", "準備してください"),
    ],
)
def test_failure_message_tells_where_to_look(kind: str, expected: str) -> None:
    message = client.failure_message(LMStudioClientError(kind, "detail."))

    assert expected in message
    assert "補助の文章生成" in message
    # 原因の文は後ろに残す
    assert message.endswith("(detail.)")


def test_failure_message_for_other_kinds_keeps_the_cause() -> None:
    message = client.failure_message(
        LMStudioClientError("http", "LM Studio returned HTTP 500", status=500)
    )

    assert message == (
        "LM Studio での補助の文章生成に失敗しました。 (LM Studio returned HTTP 500)"
    )
