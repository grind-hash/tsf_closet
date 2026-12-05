"""本文を別の操作で書く手番の API(POST /api/game/history/{id}/feeling/stream ほか)。"""

from __future__ import annotations

import importlib
import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.routes.game_router import router
from gateway.schemas.session import PlayMemoryResponse
from gateway.services import game_service as gs_module
from gateway.services import play_memory_service as play_memory_module
from gateway.services import session_request_service as request_module
from gateway.services.game_service import StreamEvent
from gateway.services.llm_json import StructuredOutputError
from gateway.services.session_request_service import SessionRequestError

game_router = importlib.import_module("gateway.routes.game_router")


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def _sse(body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        name = data = None
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data = json.loads(line[5:].strip())
        if name and data is not None:
            events.append((name, data))
    return events


def test_feeling_stream_relays_the_turn_text_events(monkeypatch) -> None:
    seen: list[str] = []

    async def fake_stream(history_id: str):
        seen.append(history_id)
        yield StreamEvent(type="text", data={"chunk": "鏡の前で、"})
        yield StreamEvent(type="text", data={"chunk": "息をのんだ。"})
        yield StreamEvent(
            type="complete",
            data={"history_id": history_id, "feeling_text": "鏡の前で、息をのんだ。"},
        )

    monkeypatch.setattr(gs_module.game_service, "stream_turn_text", fake_stream)
    with _client() as client:
        response = client.post("/api/game/history/h1/feeling/stream")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _sse(response.text)
    assert [name for name, _ in events] == ["text", "text", "complete"]
    assert events[-1][1]["feeling_text"] == "鏡の前で、息をのんだ。"
    assert seen == ["h1"]


def _request_store(monkeypatch) -> None:
    async def get_user_settings():
        return {"language": "ja"}

    monkeypatch.setattr(
        game_router,
        "session_store",
        SimpleNamespace(get_user_settings=get_user_settings),
    )


def test_request_creation_reports_unusable_output_as_a_gateway_error(
    monkeypatch,
) -> None:
    _request_store(monkeypatch)

    async def unusable(*_args, **_kwargs):
        try:
            request_module.GeneratedRequest.model_validate({})
        except Exception as error:
            raise StructuredOutputError(
                "GeneratedRequest", error, error, raw="x", repaired=""
            ) from error

    monkeypatch.setattr(
        request_module.session_request_service, "create_request", unusable
    )
    with _client() as client:
        response = client.post("/api/game/sessions/s1/request", json={})

    # 以前は 500 だった。依頼の形にならなかったことを、押し直せる失敗として返す
    assert response.status_code == 502
    assert response.json()["detail"]["error"] == "generation_failed"


def test_request_creation_reports_the_single_call_failure(monkeypatch) -> None:
    _request_store(monkeypatch)

    async def failed(*_args, **_kwargs):
        raise SessionRequestError("generation_failed", "依頼を受け取れませんでした")

    monkeypatch.setattr(
        request_module.session_request_service, "create_request", failed
    )
    with _client() as client:
        response = client.post("/api/game/sessions/s1/request", json={})

    assert response.status_code == 502
    assert response.json()["detail"]["error"] == "generation_failed"


def test_play_memory_regeneration_returns_where_to_continue(monkeypatch) -> None:
    _request_store(monkeypatch)
    calls: list[int] = []

    async def regenerate(session_id: str, language: str, *, offset: int = 0):
        calls.append(offset)
        return PlayMemoryResponse(system_text="メモ"), 30, 12

    monkeypatch.setattr(
        play_memory_module.play_memory_service, "regenerate", regenerate
    )
    with _client() as client:
        first = client.post("/api/game/sessions/s1/play-memory/regenerate")
        again = client.post(
            "/api/game/sessions/s1/play-memory/regenerate", params={"offset": 30}
        )

    assert first.json()["regenerate_next_offset"] == 30
    assert first.json()["regenerate_remaining"] == 12
    assert again.status_code == 200
    assert calls == [0, 30]
