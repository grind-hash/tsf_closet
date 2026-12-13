"""NanoGPT のサーバーの代役(httpx.MockTransport で差し込む)。

テストは ``install`` で ``httpx.AsyncClient`` を差し替え、属性で応答を切り替える。
受けた要求は ``requests`` に残る。
"""

from __future__ import annotations

import base64
import json
from io import BytesIO
from typing import Any

import httpx
import pytest
from PIL import Image

_REAL_ASYNC_CLIENT = httpx.AsyncClient

API_KEY = "test-nanogpt-key"

CHAT_PATH = "/api/v1/chat/completions"
IMAGE_PATH = "/v1/images/generations"
USAGE_PATH = "/api/subscription/v1/usage"
MODELS_PATH = "/api/v1/models"
IMAGE_MODELS_PATH = "/api/subscription/v1/image-models"
PAID_MODELS_PATH = "/api/paid/v1/models"
ALL_IMAGE_MODELS_PATH = "/api/v1/image-models"


def jpeg_bytes(size: tuple[int, int] = (8, 12)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, (200, 120, 80)).save(buffer, format="JPEG")
    return buffer.getvalue()


def usage_payload(
    *,
    images_used: int = 8,
    tokens_used: int = 10494,
    billing_mode: str = "subscription_only",
) -> dict[str, Any]:
    """実機の /api/subscription/v1/usage の応答(2026-12-07)に合わせた形。"""
    return {
        "active": True,
        "limits": {
            "weeklyInputTokens": 60000000,
            "dailyInputTokens": None,
            "dailyImages": 100,
        },
        "allowOverage": False,
        "dailyImages": {
            "used": images_used,
            "remaining": 100 - images_used,
            "percentUsed": images_used / 100,
            "resetAt": 1796688000000,
        },
        "dailyInputTokens": None,
        "weeklyInputTokens": {
            "used": tokens_used,
            "remaining": 60000000 - tokens_used,
            "percentUsed": tokens_used / 60000000,
            "resetAt": 1797206400000,
        },
        "state": "active",
        "routing": {"billingMode": billing_mode},
    }


class FakeNanoGPT:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.chat_content: str | None = "OK"
        # 文章の応答を順に返す(尽きたら chat_content)
        self.chat_contents: list[str] = []
        # 文章の応答の終わり方(finish_reason)を順に返す(尽きたら "stop")。
        # None は、ストリームで終わりのチャンクを送らない(途中で切れた形)
        self.chat_finish_reasons: list[str | None] = []
        # ストリームの最後に [DONE] を送るか
        self.stream_done = True
        self.chat_usage: dict[str, Any] = {
            "prompt_tokens": 1000,
            "completion_tokens": 500,
            "cost": 0,
        }
        # 次の要求から順に返す (status, body, headers)。尽きたら通常の応答
        self.errors: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        self.stream_pieces: list[str] = ["こん", "にちは"]
        self.image_item: dict[str, Any] | None = None
        self.image_cost: float | None = None
        self.usage: dict[str, Any] = usage_payload()
        self.usage_status = 200
        self.models: list[dict[str, Any]] = []
        self.image_models: list[dict[str, Any]] = []
        # サブスクリプションの対象でない文章モデルと、画像モデルの全件
        self.paid_models: list[dict[str, Any]] = []
        self.all_image_models: list[dict[str, Any]] = []
        self.connect_error: Exception | None = None
        self.download_body: bytes = jpeg_bytes()

    def install(self, monkeypatch: pytest.MonkeyPatch) -> FakeNanoGPT:
        def factory(*_args: Any, **_kwargs: Any) -> httpx.AsyncClient:
            return _REAL_ASYNC_CLIENT(transport=httpx.MockTransport(self._handle))

        monkeypatch.setattr(httpx, "AsyncClient", factory)
        return self

    def paths(self) -> list[str]:
        return [f"{request.method} {request.url.path}" for request in self.requests]

    def bodies(self, path: str) -> list[dict[str, Any]]:
        return [
            json.loads(request.content)
            for request in self.requests
            if request.url.path == path and request.content
        ]

    def count(self, path: str) -> int:
        return sum(1 for request in self.requests if request.url.path == path)

    def _next_finish_reason(self) -> str | None:
        return self.chat_finish_reasons.pop(0) if self.chat_finish_reasons else "stop"

    def _stream_body(self) -> bytes:
        finish_reason = self._next_finish_reason()
        lines: list[dict[str, Any]] = [
            {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
            *(
                {"choices": [{"index": 0, "delta": {"content": piece}}]}
                for piece in self.stream_pieces
            ),
        ]
        if finish_reason is not None:
            # 実機と同じく、finish_reason の付いた最後のチャンクに usage が載る
            # (内容フィルターに止められた回も同じ形)
            lines.append(
                {
                    "choices": [
                        {"index": 0, "delta": {}, "finish_reason": finish_reason}
                    ],
                    "usage": self.chat_usage,
                }
            )
        text = "".join(
            f"data: {json.dumps(line, ensure_ascii=False)}\n\n" for line in lines
        )
        if self.stream_done:
            text += "data: [DONE]\n\n"
        return text.encode()

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.connect_error is not None:
            raise self.connect_error
        path = request.url.path
        if request.url.host == "files.example" and path == "/image.jpg":
            return httpx.Response(200, content=self.download_body)
        if request.headers.get("Authorization") != f"Bearer {API_KEY}":
            return httpx.Response(401, json={"error": {"message": "Invalid API key"}})
        if path in (CHAT_PATH, IMAGE_PATH) and self.errors:
            status, body, headers = self.errors.pop(0)
            return httpx.Response(status, json=body, headers=headers)

        if path == CHAT_PATH:
            payload = json.loads(request.content)
            if payload.get("stream"):
                return httpx.Response(
                    200,
                    content=self._stream_body(),
                    headers={"Content-Type": "text/event-stream"},
                )
            content = (
                self.chat_contents.pop(0) if self.chat_contents else self.chat_content
            )
            finish_reason = self._next_finish_reason()
            chat_body: dict[str, Any] = {
                "model": payload["model"],
                "choices": [
                    {
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": finish_reason,
                    }
                ],
                "usage": self.chat_usage,
            }
            if finish_reason == "content_filter":
                # 実機(2026-12-10)は HTTP 200 のまま、そこまでの文章にこの印を付けて返す
                chat_body["isPartial"] = True
                chat_body["terminationReason"] = "content_filter"
            return httpx.Response(200, json=chat_body)
        if path == IMAGE_PATH:
            item = self.image_item or {
                "b64_json": base64.b64encode(jpeg_bytes()).decode()
            }
            body: dict[str, Any] = {"created": 1, "data": [item]}
            if self.image_cost is not None:
                body["cost"] = self.image_cost
            return httpx.Response(200, json=body)
        if path == USAGE_PATH:
            if self.usage_status != 200:
                return httpx.Response(
                    self.usage_status, json={"error": {"message": "unavailable"}}
                )
            return httpx.Response(200, json=self.usage)
        if path == MODELS_PATH:
            return httpx.Response(200, json={"object": "list", "data": self.models})
        if path == IMAGE_MODELS_PATH:
            return httpx.Response(
                200, json={"object": "list", "data": self.image_models}
            )
        if path == PAID_MODELS_PATH:
            return httpx.Response(
                200, json={"object": "list", "data": self.paid_models}
            )
        if path == ALL_IMAGE_MODELS_PATH:
            return httpx.Response(
                200, json={"object": "list", "data": self.all_image_models}
            )
        return httpx.Response(404, json={"error": {"message": "not found"}})
