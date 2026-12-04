"""LM Studio のサーバーの代役(httpx.MockTransport で差し込む)。

テストは ``install`` で ``httpx.AsyncClient`` を差し替え、属性で応答を切り替える。
受けた要求は ``requests`` に残る。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

_REAL_ASYNC_CLIENT = httpx.AsyncClient

GEMMA = "google/gemma-4-e4b"


def native_model(
    key: str = GEMMA,
    *,
    contexts: tuple[int, ...] = (),
    max_context_length: int = 131072,
    reasoning: bool = True,
    model_type: str = "llm",
) -> dict[str, Any]:
    """/api/v1/models の 1 件。contexts は読み込み済みの実体のコンテキスト長。"""
    instances = [
        {
            "id": key if index == 0 else f"{key}:{index + 1}",
            "config": {"context_length": length},
        }
        for index, length in enumerate(contexts)
    ]
    item: dict[str, Any] = {
        "type": model_type,
        "key": key,
        "display_name": key.split("/")[-1],
        "loaded_instances": instances,
        "max_context_length": max_context_length,
        "size_bytes": 6_300_000_000,
    }
    if reasoning:
        item["capabilities"] = {
            "reasoning": {"allowed_options": ["off", "on"], "default": "on"}
        }
    return item


class FakeLMStudio:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.models: list[dict[str, Any]] = [native_model(contexts=(16384,))]
        # False にすると /api/v1/* が 404(独自の API が無い版)
        self.native = True
        # 設定すると認証が有効(違うトークンは 401)
        self.token: str | None = None
        self.chat_content: str | None = "OK"
        self.chat_status = 200
        self.chat_delay = 0.0
        self.chat_error: Exception | None = None
        self.connect_error: Exception | None = None
        self.raw_body: bytes | None = None
        # /api/v1/models/load の応答を順に返す(尽きたら 200)
        self.load_statuses: list[int] = []
        self.download_response: dict[str, Any] = {"status": "already_downloaded"}
        self.download_jobs: dict[str, dict[str, Any]] = {}
        self.active_chats = 0
        self.max_active_chats = 0

    def install(self, monkeypatch: pytest.MonkeyPatch) -> FakeLMStudio:
        self.client_kwargs: list[dict[str, Any]] = []

        def factory(*_args: Any, **kwargs: Any) -> httpx.AsyncClient:
            self.client_kwargs.append(kwargs)
            return _REAL_ASYNC_CLIENT(transport=httpx.MockTransport(self._handle))

        monkeypatch.setattr(httpx, "AsyncClient", factory)
        return self

    def paths(self) -> list[str]:
        return [f"{request.method} {request.url.path}" for request in self.requests]

    def bodies(self, path: str) -> list[dict[str, Any]]:
        return [
            json.loads(request.content)
            for request in self.requests
            if request.url.path == path
        ]

    def _find(self, key: str) -> dict[str, Any] | None:
        return next((item for item in self.models if item["key"] == key), None)

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.connect_error is not None:
            raise self.connect_error
        if (
            self.token is not None
            and request.headers.get("Authorization") != f"Bearer {self.token}"
        ):
            return httpx.Response(
                401,
                json={"error": {"message": "bad key", "code": "invalid_api_key"}},
            )
        if self.raw_body is not None:
            return httpx.Response(200, content=self.raw_body)

        path = request.url.path
        if path.startswith("/api/v1/") and not self.native:
            return httpx.Response(404, json={"error": "Unexpected endpoint"})
        if path == "/api/v1/models":
            return httpx.Response(200, json={"models": self.models})
        if path == "/v1/models":
            return httpx.Response(
                200, json={"data": [{"id": item["key"]} for item in self.models]}
            )
        if path == "/api/v1/models/download":
            return httpx.Response(200, json=self.download_response)
        if path.startswith("/api/v1/models/download/status/"):
            job = self.download_jobs.get(path.rsplit("/", 1)[-1])
            if job is None:
                return httpx.Response(
                    404, json={"error": {"message": "no job", "code": "job_not_found"}}
                )
            return httpx.Response(200, json=job)
        if path == "/api/v1/models/load":
            return self._load(json.loads(request.content))
        if path == "/api/v1/models/unload":
            return self._unload(json.loads(request.content))
        if path == "/v1/chat/completions":
            return await self._chat(json.loads(request.content))
        return httpx.Response(404, json={"error": "Unexpected endpoint"})

    def _load(self, body: dict[str, Any]) -> httpx.Response:
        status = self.load_statuses.pop(0) if self.load_statuses else 200
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "load failed"}})
        model = self._find(body["model"])
        if model is None:
            return httpx.Response(
                404, json={"error": {"message": "x", "code": "model_not_found"}}
            )
        count = len(model["loaded_instances"])
        instance_id = model["key"] if count == 0 else f"{model['key']}:{count + 1}"
        model["loaded_instances"].append(
            {"id": instance_id, "config": {"context_length": body["context_length"]}}
        )
        return httpx.Response(
            200, json={"instance_id": instance_id, "status": "loaded"}
        )

    def _unload(self, body: dict[str, Any]) -> httpx.Response:
        for model in self.models:
            kept = [
                item
                for item in model["loaded_instances"]
                if item["id"] != body["instance_id"]
            ]
            if len(kept) != len(model["loaded_instances"]):
                model["loaded_instances"] = kept
                return httpx.Response(200, json={"instance_id": body["instance_id"]})
        return httpx.Response(404, json={"error": {"message": "not loaded"}})

    async def _chat(self, body: dict[str, Any]) -> httpx.Response:
        self.active_chats += 1
        self.max_active_chats = max(self.max_active_chats, self.active_chats)
        try:
            if self.chat_delay:
                await asyncio.sleep(self.chat_delay)
            if self.chat_error is not None:
                raise self.chat_error
            if self.chat_status != 200:
                return httpx.Response(
                    self.chat_status, json={"error": {"message": "model crashed"}}
                )
            return httpx.Response(
                200,
                json={
                    "model": body["model"],
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": self.chat_content,
                                "reasoning_content": "thinking that must be ignored",
                            }
                        }
                    ],
                },
            )
        finally:
            self.active_chats -= 1
