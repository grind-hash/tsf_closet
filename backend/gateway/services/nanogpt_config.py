"""NanoGPT の実行時の設定(選んだモデルと API キーの有無)。

モデルは設定画面で選んで users に保存する。生成の呼び出しは DB を読めないため、
起動時と保存時に set_nanogpt_config でここへ写し、呼ぶたびにここから読む。
API キーは環境変数 NANOGPT_API_KEY だけで受ける。
ほかのサービスに依存しない(providers・settings_service・クライアントから読まれる)。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..consts.nanogpt import (
    NANOGPT_DEFAULT_IMAGE_MODEL,
    NANOGPT_DEFAULT_SIZE_PRESET,
    NANOGPT_DEFAULT_TEXT_MODEL,
    NANOGPT_EDIT_IMAGE_MODEL,
    NANOGPT_SIZE_PRESETS,
    NanoGPTImageModel,
    NanoGPTTextModel,
    find_image_model,
    find_text_model,
)
from ..settings.config import settings

# 配布用の設定ファイルの雛形に入っている、未記入を表す値
_API_KEY_PLACEHOLDER = "your_api_key_here"


@dataclass(frozen=True)
class NanoGPTConfig:
    """設定画面で選んだモデル。空は既定のモデル。"""

    text_model: str = ""
    image_model: str = ""


_config = NanoGPTConfig()


def normalize_nanogpt_text_model(value: object) -> str:
    """保存値を文章モデルの ID に正規化する。一覧に無ければ既定。"""
    model = find_text_model(value)
    return model.id if model is not None else NANOGPT_DEFAULT_TEXT_MODEL


def normalize_nanogpt_image_model(value: object) -> str:
    """保存値を画像モデルの ID に正規化する。一覧に無ければ既定。"""
    model = find_image_model(value)
    return model.id if model is not None else NANOGPT_DEFAULT_IMAGE_MODEL


def set_nanogpt_config(
    *, text_model: object = None, image_model: object = None
) -> None:
    """設定画面の値を反映する(起動時と保存時)。"""
    global _config
    _config = NanoGPTConfig(
        text_model=str(text_model or "").strip(),
        image_model=str(image_model or "").strip(),
    )


def nanogpt_api_key() -> str:
    """送る API キー。雛形のままの値は未設定として扱う。"""
    key = str(settings.nanogpt_api_key or "").strip()
    return "" if key == _API_KEY_PLACEHOLDER else key


def nanogpt_configured() -> bool:
    """NanoGPT の API キーが設定されているか。"""
    return bool(nanogpt_api_key())


def nanogpt_base_url() -> str:
    return str(settings.nanogpt_base_url or "").strip().rstrip("/")


def nanogpt_text_model() -> NanoGPTTextModel:
    """文章の生成に使うモデル。"""
    model = find_text_model(normalize_nanogpt_text_model(_config.text_model))
    assert model is not None
    return model


def nanogpt_image_model() -> NanoGPTImageModel:
    """画像の生成に使うモデル。"""
    model = find_image_model(normalize_nanogpt_image_model(_config.image_model))
    assert model is not None
    return model


def nanogpt_vision_model_id() -> str:
    """絵を読む生成に使うモデルの ID。

    選んだ文章モデルが画像を読めるならそれを、読めないなら NANOGPT_VISION_MODEL を使う。
    """
    model = nanogpt_text_model()
    if model.vision:
        return model.id
    return str(settings.nanogpt_vision_model or "").strip() or model.id


def nanogpt_image_model_edits() -> bool:
    """選んだ画像モデルが、いまの絵を元に描き変えられるか。"""
    return nanogpt_image_model().edit


def nanogpt_edit_image_model() -> NanoGPTImageModel:
    """いまの絵を元に描き変える生成に使うモデル。

    選んだ画像モデルが描き変えられるならそれを、できないなら描き変え用のモデルを使う。
    """
    chosen = nanogpt_image_model()
    if chosen.edit:
        return chosen
    model = find_image_model(NANOGPT_EDIT_IMAGE_MODEL)
    assert model is not None
    return model


def nanogpt_image_size(preset: object, model: NanoGPTImageModel | None = None) -> str:
    """サイズのプリセット名を、モデルが受け付ける size にする。知らない名前は縦長。"""
    target = model or nanogpt_image_model()
    key = str(preset or "").strip().lower()
    if key not in NANOGPT_SIZE_PRESETS:
        key = NANOGPT_DEFAULT_SIZE_PRESET
    return target.sizes[key]
