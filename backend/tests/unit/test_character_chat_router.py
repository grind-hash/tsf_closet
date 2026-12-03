"""キャラチャットのルーター: HTTP / SSE への変換とエラーコードの写し。"""

from __future__ import annotations

import importlib
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.consts.character_chat import (
    APP_GUIDE_DETAIL_ITEM_MAX,
    APP_GUIDE_MAX_ITEMS,
)
from gateway.services.character_chat_service import CharacterChatError

router_module = importlib.import_module("gateway.routes.character_chat_router")


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router_module.router, prefix="/api")
    return TestClient(app)


def test_create_requires_a_source(client: TestClient) -> None:
    response = client.post("/api/character-chat/threads", json={})
    assert response.status_code == 422


def test_thread_list_carries_prompt_preview_flag(
    client: TestClient, monkeypatch
) -> None:
    """一覧は ENABLE_PROMPT_PREVIEW を添える(開発者向け案内の出し分けに使う)。"""

    async def no_threads():
        return []

    monkeypatch.setattr(
        router_module.character_chat_service, "list_threads", no_threads
    )

    monkeypatch.setattr(router_module.settings, "enable_prompt_preview", False)
    body = client.get("/api/character-chat/threads").json()
    assert body == {"threads": [], "enable_prompt_preview": False}

    monkeypatch.setattr(router_module.settings, "enable_prompt_preview", True)
    assert client.get("/api/character-chat/threads").json() == {
        "threads": [],
        "enable_prompt_preview": True,
    }


def test_not_found_codes_map_to_404(client: TestClient, monkeypatch) -> None:
    async def missing(thread_id, **kwargs):
        raise CharacterChatError("thread_not_found", "無い")

    monkeypatch.setattr(router_module.character_chat_service, "get_thread", missing)
    response = client.get("/api/character-chat/threads/nope")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "thread_not_found"


def test_message_stream_emits_named_events(client: TestClient, monkeypatch) -> None:
    async def fake_stream(*, thread_id, content, **kwargs):
        assert thread_id == "t1"
        assert content == "やあ"
        yield {"event": "status", "data": {"phase": "plan"}}
        yield {"event": "chat_chunk", "data": {"chunk": "こんにちは"}}
        yield {"event": "complete", "data": {}}

    monkeypatch.setattr(
        router_module.character_chat_service, "stream_message", fake_stream
    )
    with client.stream(
        "POST",
        "/api/character-chat/threads/t1/messages/stream",
        json={"content": "やあ"},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "event: status" in body
    assert '{"phase": "plan"}' in body
    assert "こんにちは" in body
    assert "event: complete" in body


def test_message_stream_converts_service_error(client: TestClient, monkeypatch) -> None:
    async def broken(*, thread_id, content, **kwargs):
        raise CharacterChatError("invalid_model_output", "解析できません")
        yield  # pragma: no cover - ジェネレータにするため

    monkeypatch.setattr(router_module.character_chat_service, "stream_message", broken)
    with client.stream(
        "POST",
        "/api/character-chat/threads/t1/messages/stream",
        json={"content": "やあ"},
    ) as response:
        body = "".join(response.iter_text())
    line = next(line for line in body.splitlines() if line.startswith("data:"))
    payload = json.loads(line[len("data:") :])
    assert payload["code"] == "invalid_model_output"
    assert payload["phase"] == "chat"
    assert payload["retryable"] is True


def test_message_rejects_empty_content(client: TestClient) -> None:
    response = client.post(
        "/api/character-chat/threads/t1/messages/stream", json={"content": ""}
    )
    assert response.status_code == 422


def test_message_stream_forwards_real_world_flags(
    client: TestClient, monkeypatch
) -> None:
    """設定画面のトグル(Web 検索・天気)、おすすめのプレイの依頼、返答の読み上げ有無、
    遊び方ガイドの文面を送信ごとにサービスへ渡す。省略時は OFF / 空。"""
    received: list[dict] = []

    async def fake_stream(*, thread_id, content, **kwargs):
        received.append(kwargs)
        yield {"event": "complete", "data": {}}

    monkeypatch.setattr(
        router_module.character_chat_service, "stream_message", fake_stream
    )
    for body in (
        {"content": "やあ"},
        {"content": "やあ", "use_web_search": True},
        {"content": "おすすめのプレイを教えて", "request_play_proposal": True},
        {"content": "やあ", "read_aloud": True},
        {
            "content": "サロンって何？",
            "app_guide": [
                {
                    "id": "salon",
                    "title": "サロン経営",
                    "desc": "12週のあいだサロンを経営します。",
                    "available": False,
                }
            ],
        },
    ):
        with client.stream(
            "POST", "/api/character-chat/threads/t1/messages/stream", json=body
        ) as response:
            assert response.status_code == 200
            "".join(response.iter_text())
    assert received == [
        {
            "use_web_search": False,
            "use_weather": False,
            "request_play_proposal": False,
            "read_aloud": False,
            "app_guide": [],
        },
        {
            "use_web_search": True,
            "use_weather": False,
            "request_play_proposal": False,
            "read_aloud": False,
            "app_guide": [],
        },
        {
            "use_web_search": False,
            "use_weather": False,
            "request_play_proposal": True,
            "read_aloud": False,
            "app_guide": [],
        },
        {
            "use_web_search": False,
            "use_weather": False,
            "request_play_proposal": False,
            "read_aloud": True,
            "app_guide": [],
        },
        {
            "use_web_search": False,
            "use_weather": False,
            "request_play_proposal": False,
            "read_aloud": False,
            "app_guide": [
                {
                    "id": "salon",
                    "title": "サロン経営",
                    "desc": "12週のあいだサロンを経営します。",
                    "note": None,
                    "details": [],
                    "available": False,
                }
            ],
        },
    ]


def test_message_rejects_too_many_app_guide_items(client: TestClient) -> None:
    """遊び方ガイドの項目数には上限がある(プロンプトの肥大を防ぐ)。"""
    feature = {"id": "f", "title": "機能", "desc": "説明"}
    response = client.post(
        "/api/character-chat/threads/t1/messages/stream",
        json={"content": "やあ", "app_guide": [feature] * (APP_GUIDE_MAX_ITEMS + 1)},
    )
    assert response.status_code == 422


def test_message_accepts_guide_details_within_limits(
    client: TestClient, monkeypatch
) -> None:
    """「くわしく見る」の細かい仕様は見出しごとに受け取り、項目の長さには上限がある。"""

    async def fake_stream(*, thread_id, content, **kwargs):
        yield {"event": "complete", "data": {}}

    monkeypatch.setattr(
        router_module.character_chat_service, "stream_message", fake_stream
    )
    feature = {
        "id": "hakoniwa",
        "title": "箱庭",
        "desc": "説明",
        "details": [{"heading": "掟", "items": ["掟は3枚まで"]}],
    }
    with client.stream(
        "POST",
        "/api/character-chat/threads/t1/messages/stream",
        json={"content": "やあ", "app_guide": [feature]},
    ) as response:
        assert response.status_code == 200
        "".join(response.iter_text())

    too_long = {
        **feature,
        "details": [
            {"heading": "掟", "items": ["あ" * (APP_GUIDE_DETAIL_ITEM_MAX + 1)]}
        ],
    }
    response = client.post(
        "/api/character-chat/threads/t1/messages/stream",
        json={"content": "やあ", "app_guide": [too_long]},
    )
    assert response.status_code == 422


def test_portrait_stream_reports_unexpected_exceptions(
    client: TestClient, monkeypatch
) -> None:
    async def broken(thread_id, **kwargs):
        raise RuntimeError("provider down")
        yield  # pragma: no cover

    monkeypatch.setattr(
        router_module.character_chat_service, "stream_portrait_regeneration", broken
    )
    with client.stream(
        "POST", "/api/character-chat/threads/t1/portrait/stream"
    ) as response:
        body = "".join(response.iter_text())
    line = next(line for line in body.splitlines() if line.startswith("data:"))
    payload = json.loads(line[len("data:") :])
    assert payload["code"] == "internal_error"
    assert payload["message"] == "provider down"
    assert payload["phase"] == "portrait"


def test_adventure_thread_endpoint_maps_run_not_found(
    client: TestClient, monkeypatch
) -> None:
    async def missing(run_id):
        raise CharacterChatError("run_not_found", "無い")

    monkeypatch.setattr(
        router_module.character_chat_service, "get_or_create_adventure_thread", missing
    )
    response = client.post("/api/character-chat/threads/adventure/nope")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "run_not_found"


def test_adventure_appearance_endpoint_validates_mode(
    client: TestClient, monkeypatch
) -> None:
    calls: list[str] = []

    async def fake(thread_id, *, mode):
        calls.append(mode)
        return {"id": thread_id}

    monkeypatch.setattr(
        router_module.character_chat_service, "set_adventure_appearance", fake
    )
    ok = client.post(
        "/api/character-chat/threads/t1/appearance/adventure", json={"mode": "scene"}
    )
    assert ok.status_code == 200 and calls == ["scene"]
    bad = client.post(
        "/api/character-chat/threads/t1/appearance/adventure", json={"mode": "x"}
    )
    assert bad.status_code == 422


def test_portrait_stream_accepts_optional_options(
    client: TestClient, monkeypatch
) -> None:
    seen: list[tuple[str, bool]] = []

    async def fake(thread_id, *, reference, use_precise_reference):
        seen.append((reference, use_precise_reference))
        yield {"event": "complete", "data": {}}

    monkeypatch.setattr(
        router_module.character_chat_service, "stream_portrait_regeneration", fake
    )
    with client.stream("POST", "/api/character-chat/threads/t1/portrait/stream"):
        pass
    with client.stream(
        "POST",
        "/api/character-chat/threads/t1/portrait/stream",
        json={"reference": "scene", "use_precise_reference": True},
    ):
        pass
    assert seen == [("current", False), ("scene", True)]


def test_avatar_endpoint_validates_mode_and_forwards(
    client: TestClient, monkeypatch
) -> None:
    calls: list[tuple[str, str | None, str | None]] = []

    async def fake(thread_id, *, mode, avatar_id, live2d_costume):
        calls.append((mode, avatar_id, live2d_costume))
        return {"id": thread_id, "avatar": {"mode": mode}}

    monkeypatch.setattr(router_module.character_chat_service, "set_avatar", fake)
    ok = client.put(
        "/api/character-chat/threads/t1/avatar",
        json={"mode": "model", "avatar_id": "av-1"},
    )
    assert ok.status_code == 200 and calls == [("model", "av-1", None)]
    none = client.put("/api/character-chat/threads/t1/avatar", json={"mode": "none"})
    assert none.status_code == 200 and calls[-1] == ("none", None, None)
    # Live2D は衣装も一緒に渡す
    costume = client.put(
        "/api/character-chat/threads/t1/avatar",
        json={"mode": "live2d", "live2d_costume": "bunny"},
    )
    assert costume.status_code == 200 and calls[-1] == ("live2d", None, "bunny")
    bad = client.put("/api/character-chat/threads/t1/avatar", json={"mode": "x"})
    assert bad.status_code == 422


def test_base_avatar_file_route(client: TestClient, monkeypatch, tmp_path) -> None:
    def missing():
        raise CharacterChatError("avatar_not_found", "無い")

    monkeypatch.setattr(
        router_module.character_chat_service, "base_avatar_path", missing
    )
    assert client.get("/api/character-chat/avatar/base").status_code == 404

    bundled = tmp_path / "serena.vrm"
    bundled.write_bytes(b"glTF-test")
    monkeypatch.setattr(
        router_module.character_chat_service, "base_avatar_path", lambda: bundled
    )
    response = client.get("/api/character-chat/avatar/base")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("model/gltf-binary")
    assert response.content == b"glTF-test"


def test_summary_endpoint_returns_the_result_and_maps_errors(
    client: TestClient, monkeypatch
) -> None:
    async def summarize(thread_id: str) -> dict:
        assert thread_id == "t1"
        return {
            "updated": True,
            "summary_text": "これまでの話題: あいさつ",
            "summary_due": False,
            "cost_usd": 0.0,
        }

    monkeypatch.setattr(
        router_module.character_chat_service, "summarize_thread", summarize
    )
    response = client.post("/api/character-chat/threads/t1/summary")
    assert response.status_code == 200
    assert response.json()["summary_text"] == "これまでの話題: あいさつ"

    async def failing(thread_id: str) -> dict:
        raise CharacterChatError("summary_failed", "会話の要約を作れませんでした")

    monkeypatch.setattr(
        router_module.character_chat_service, "summarize_thread", failing
    )
    response = client.post("/api/character-chat/threads/t1/summary")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "summary_failed"

    async def missing(thread_id: str) -> dict:
        raise CharacterChatError("thread_not_found", "無い")

    monkeypatch.setattr(
        router_module.character_chat_service, "summarize_thread", missing
    )
    assert client.post("/api/character-chat/threads/t1/summary").status_code == 404
