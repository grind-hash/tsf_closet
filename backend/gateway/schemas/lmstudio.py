"""LM Studio の準備(設定画面「補助の文章生成」)の API モデル。"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..consts.lmstudio import LMSTUDIO_VALUE_MAX_LENGTH


class LMStudioModelRequest(BaseModel):
    """対象のモデル(LM Studio のカタログ上の識別子)。"""

    model: str = Field(min_length=1, max_length=LMSTUDIO_VALUE_MAX_LENGTH)
