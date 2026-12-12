"""NanoGPT の利用状況とモデル一覧の API。

画面はどのモードでも利用状況(週の入力トークン・今日の画像・料金)を出すため、
/nanogpt/usage を定期的に読む。NanoGPT へ問い合わせ直すかはサービス側が決める。
"""

from __future__ import annotations

from fastapi import APIRouter

from ..consts.nanogpt import NANOGPT_DEFAULT_IMAGE_MODEL, NANOGPT_DEFAULT_TEXT_MODEL
from ..schemas.nanogpt import NanoGPTModelsResponse, NanoGPTUsageResponse
from ..services import nanogpt_usage
from ..services.nanogpt_config import nanogpt_vision_model_id
from ..services.providers import nanogpt_in_use

router = APIRouter(prefix="/nanogpt", tags=["nanogpt"])


@router.get("/usage", response_model=NanoGPTUsageResponse)
async def get_usage(force: bool = False) -> NanoGPTUsageResponse:
    """利用状況と、このサーバーで生成した分の料金。force は「いますぐ読み直す」。"""
    usage = await nanogpt_usage.get_usage(force=force)
    return NanoGPTUsageResponse(**usage, in_use=nanogpt_in_use())


@router.get("/models", response_model=NanoGPTModelsResponse)
async def get_models(catalog: bool = True) -> NanoGPTModelsResponse:
    """設定画面で選べるモデル。単価と倍率は NanoGPT の一覧から読めた値を使う。

    catalog=false では NanoGPT へ問い合わせず、前に読めた値(無ければ定数)で返す。
    一覧の読み直しは API キーを使うので、画面は同意の前に false を渡す。
    """
    if catalog:
        await nanogpt_usage.refresh_catalog()
    return NanoGPTModelsResponse(
        text_models=nanogpt_usage.text_model_entries(),
        image_models=nanogpt_usage.image_model_entries(),
        default_text_model=NANOGPT_DEFAULT_TEXT_MODEL,
        default_image_model=NANOGPT_DEFAULT_IMAGE_MODEL,
        vision_model=nanogpt_vision_model_id(),
    )
