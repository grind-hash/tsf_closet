"""LM Studio の準備の API(設定画面「補助の文章生成」の「準備する」)。

段を順に呼ぶのは画面側。失敗は detail に {message, code} を入れた 400 で返し、
画面は code で文言を選ぶ。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from ..schemas.lmstudio import LMStudioModelRequest
from ..services.lmstudio_service import LMStudioSetupError, lmstudio_service
from ..services.settings_service import settings_service

router = APIRouter(prefix="/lmstudio", tags=["lmstudio"])


def _http_error(exc: LMStudioSetupError) -> HTTPException:
    return HTTPException(
        status_code=400, detail={"message": str(exc), "code": exc.code}
    )


@router.get("/status")
async def get_status() -> dict[str, Any]:
    return await lmstudio_service.get_status()


@router.post("/start-server")
async def start_server() -> dict[str, Any]:
    try:
        return await lmstudio_service.start_server()
    except LMStudioSetupError as exc:
        raise _http_error(exc) from exc


@router.post("/download-model")
async def download_model(request: LMStudioModelRequest) -> dict[str, Any]:
    try:
        return await lmstudio_service.download_model(request.model)
    except LMStudioSetupError as exc:
        raise _http_error(exc) from exc


@router.post("/load-model")
async def load_model(request: LMStudioModelRequest) -> dict[str, Any]:
    try:
        return await lmstudio_service.load_model(request.model)
    except LMStudioSetupError as exc:
        raise _http_error(exc) from exc


@router.post("/test")
async def test_generation(request: LMStudioModelRequest) -> dict[str, Any]:
    """確認の生成。通ったら、そのモデルを保存する(これで設定済みになる)。"""
    try:
        result = await lmstudio_service.test_generation(request.model)
    except LMStudioSetupError as exc:
        raise _http_error(exc) from exc
    await settings_service.update_user_settings(lmstudio_model=request.model)
    return result
