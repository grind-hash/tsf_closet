"""NanoGPT の利用状況とモデル一覧の API。

画面はどのモードでも利用状況(週の入力トークン・今日の画像・料金)を出すため、
/nanogpt/usage を定期的に読む。NanoGPT へ問い合わせ直すかはサービス側が決める。
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException

from ..consts.nanogpt import NANOGPT_DEFAULT_IMAGE_MODEL, NANOGPT_DEFAULT_TEXT_MODEL
from ..schemas.nanogpt import (
    NanoGPTCatalogResponse,
    NanoGPTModelsResponse,
    NanoGPTUsageResponse,
)
from ..services import nanogpt_catalog, nanogpt_usage
from ..services.nanogpt_config import nanogpt_image_model, nanogpt_vision_model_id
from ..services.providers import nanogpt_in_use
from ..services.settings_service import settings_service

router = APIRouter(prefix="/nanogpt", tags=["nanogpt"])


@router.get("/usage", response_model=NanoGPTUsageResponse)
async def get_usage(force: bool = False) -> NanoGPTUsageResponse:
    """利用状況と、このサーバーで生成した分の料金。force は「いますぐ読み直す」。"""
    usage = await nanogpt_usage.get_usage(force=force)
    return NanoGPTUsageResponse(
        **usage,
        in_use=nanogpt_in_use(),
        # 選んでいるモデルは利用状況を読み直さなくても変わるので、返すたびに確かめる
        image_model_included=nanogpt_usage.image_model_included(
            nanogpt_image_model().id
        ),
    )


def _models_response() -> NanoGPTModelsResponse:
    """いま選べるモデル。NanoGPT へは問い合わせない。"""
    return NanoGPTModelsResponse(
        text_models=nanogpt_usage.text_model_entries(),
        image_models=nanogpt_usage.image_model_entries(),
        default_text_model=NANOGPT_DEFAULT_TEXT_MODEL,
        default_image_model=NANOGPT_DEFAULT_IMAGE_MODEL,
        vision_model=nanogpt_vision_model_id(),
    )


@router.get("/models", response_model=NanoGPTModelsResponse)
async def get_models(catalog: bool = True) -> NanoGPTModelsResponse:
    """設定画面で選べるモデル。単価と倍率は NanoGPT の一覧から読めた値を使う。

    catalog=false では NanoGPT へ問い合わせず、前に読めた値(無ければ定数)で返す。
    一覧の読み直しは API キーを使うので、画面は同意の前に false を渡す。
    """
    if catalog:
        await nanogpt_usage.refresh_catalog()
    return _models_response()


@router.delete("/models/custom", response_model=NanoGPTModelsResponse)
async def remove_custom_model(
    kind: Literal["text", "image"], model_id: str
) -> NanoGPTModelsResponse:
    """自分で選んだモデルを選択欄から消し、残りの一覧を返す。

    モデルの ID は "/" を含むので、パスではなくクエリで受ける。もう無いモデルは成功として
    扱い、生成に使うモデルとして選んでいれば 409(detail.code は in_use)。
    """
    try:
        await settings_service.remove_nanogpt_custom_model(kind, model_id)
    except nanogpt_usage.NanoGPTModelError as exc:
        raise HTTPException(
            status_code=409, detail={"message": str(exc), "code": exc.code}
        ) from exc
    return _models_response()


@router.get("/catalog", response_model=NanoGPTCatalogResponse)
async def get_catalog(
    kind: Literal["text", "image"] = "text", refresh: bool = False
) -> NanoGPTCatalogResponse:
    """NanoGPT のモデル一覧の全件(モデルを探す画面用)。refresh は「いますぐ読み直す」。

    一覧は API キーを使って読む。読めないときは前に読めた一覧を返し、それも無ければ
    確認済みのモデルだけを返す。サブスクリプション専用のキーでは、対象外のモデルを
    選べない行として返す。
    """
    loaded = await nanogpt_usage.refresh_full_catalog(force=refresh)
    usage = await nanogpt_usage.get_usage()
    subscription_only = bool(usage.get("subscription_only"))
    return NanoGPTCatalogResponse(
        text_models=(
            nanogpt_usage.catalog_text_entries(subscription_only=subscription_only)
            if kind == "text"
            else []
        ),
        image_models=(
            nanogpt_usage.catalog_image_entries(subscription_only=subscription_only)
            if kind == "image"
            else []
        ),
        fetched_at=nanogpt_catalog.fetched_at(),
        failed=not loaded,
    )
