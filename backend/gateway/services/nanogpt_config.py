"""NanoGPT の実行時の設定(選んだモデルと API キーの有無)。

モデルは設定画面で選んで users に保存する。生成の呼び出しは DB を読めないため、
起動時と保存時に set_nanogpt_config でここへ写し、呼ぶたびにここから読む。
API キーは環境変数 NANOGPT_API_KEY だけで受ける。
ほかのサービスに依存しない(providers・settings_service・クライアントから読まれる)。

モデルは 2 種類ある。
- 確認済み: consts/nanogpt の一覧。受け付ける項目を実機で確かめてある
- 自分で選んだモデル: NanoGPT の一覧から選んだ、確かめていないモデル。生成に要る値
  (単価・大きさなど)を選んだ時点で users.nanogpt_custom_models に控え、ここへ写す。
  seed・描き変え・絵を読む生成には使わない
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from ..consts.nanogpt import (
    NANOGPT_CUSTOM_MODELS_MAX,
    NANOGPT_DEFAULT_IMAGE_MODEL,
    NANOGPT_DEFAULT_SIZE_PRESET,
    NANOGPT_DEFAULT_TEXT_MODEL,
    NANOGPT_EDIT_IMAGE_MODEL,
    NANOGPT_MODEL_MAX_LENGTH,
    NANOGPT_SIZE_PRESETS,
    NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS,
    NanoGPTImageModel,
    NanoGPTTextModel,
    find_image_model,
    find_text_model,
)
from ..settings.config import settings

# 配布用の設定ファイルの雛形に入っている、未記入を表す値
_API_KEY_PLACEHOLDER = "your_api_key_here"


@dataclass(frozen=True)
class NanoGPTCustomModels:
    """自分で選んだモデル(新しい順)。"""

    text: tuple[NanoGPTTextModel, ...] = ()
    image: tuple[NanoGPTImageModel, ...] = ()


@dataclass(frozen=True)
class NanoGPTConfig:
    """設定画面で選んだモデル。空は既定のモデル。"""

    text_model: str = ""
    image_model: str = ""
    custom: NanoGPTCustomModels = NanoGPTCustomModels()


_config = NanoGPTConfig()


def _model_id(value: object) -> str:
    text = str(value or "").strip()
    return text if 0 < len(text) <= NANOGPT_MODEL_MAX_LENGTH else ""


def _positive(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    return max(0.0, float(value))


def _text_model_from_spec(spec: object) -> NanoGPTTextModel | None:
    if not isinstance(spec, dict):
        return None
    model_id = _model_id(spec.get("id"))
    if not model_id or find_text_model(model_id) is not None:
        return None
    return NanoGPTTextModel(
        id=model_id,
        label=str(spec.get("label") or "").strip() or model_id,
        input_multiplier=max(1, int(_positive(spec.get("input_multiplier")) or 1)),
        # 絵を読む生成には、確かめたモデルだけを使う
        vision=False,
        prompt_usd=_positive(spec.get("prompt_usd")),
        completion_usd=_positive(spec.get("completion_usd")),
        thinks=bool(spec.get("thinks")),
    )


def _image_model_from_spec(spec: object) -> NanoGPTImageModel | None:
    if not isinstance(spec, dict):
        return None
    model_id = _model_id(spec.get("id"))
    if not model_id or find_image_model(model_id) is not None:
        return None
    raw_sizes = spec.get("sizes")
    if not isinstance(raw_sizes, dict):
        return None
    sizes = {
        preset: str(raw_sizes.get(preset) or "").strip()
        for preset in NANOGPT_SIZE_PRESETS
    }
    if not all(sizes.values()):
        return None
    max_chars = int(_positive(spec.get("max_prompt_chars")))
    # 縦横比は、大きさを段階と縦横比で決めるモデルだけが持つ。3 つそろわなければ送らない
    raw_ratios = spec.get("aspect_ratios")
    ratios = (
        {
            preset: str(raw_ratios.get(preset) or "").strip()
            for preset in NANOGPT_SIZE_PRESETS
        }
        if isinstance(raw_ratios, dict)
        else {}
    )
    return NanoGPTImageModel(
        id=model_id,
        label=str(spec.get("label") or "").strip() or model_id,
        usd_per_image=_positive(spec.get("usd_per_image")),
        # 描き変えと seed は、受け付けるかを確かめたモデルだけで使う
        edit=False,
        seed=False,
        max_prompt_chars=max_chars or NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS,
        sizes=sizes,
        aspect_ratios=ratios if all(ratios.values()) else {},
    )


def _unique[ModelT: (NanoGPTTextModel, NanoGPTImageModel)](
    models: list[ModelT],
) -> tuple[ModelT, ...]:
    """同じ ID は先のものを残し、数の上限で切る。"""
    seen: dict[str, ModelT] = {}
    for model in models:
        seen.setdefault(model.id, model)
    return tuple(seen.values())[:NANOGPT_CUSTOM_MODELS_MAX]


def parse_custom_models(raw: object) -> NanoGPTCustomModels:
    """users.nanogpt_custom_models(JSON の文字列か読み込み済みの値)を読む。

    読めない項目と、確認済みの一覧に入ったモデルは捨てる。
    """
    if isinstance(raw, NanoGPTCustomModels):
        return raw
    data: Any = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw) if raw.strip() else None
        except ValueError:
            data = None
    if not isinstance(data, dict):
        return NanoGPTCustomModels()
    text = data.get("text") if isinstance(data.get("text"), list) else []
    image = data.get("image") if isinstance(data.get("image"), list) else []
    return NanoGPTCustomModels(
        text=_unique(
            [model for model in map(_text_model_from_spec, text) if model is not None]
        ),
        image=_unique(
            [model for model in map(_image_model_from_spec, image) if model is not None]
        ),
    )


def dump_custom_models(models: NanoGPTCustomModels) -> str | None:
    """users.nanogpt_custom_models に保存する文字列。1 つも無ければ None。"""
    if not models.text and not models.image:
        return None
    return json.dumps(
        {
            "text": [
                {
                    "id": model.id,
                    "label": model.label,
                    "input_multiplier": model.input_multiplier,
                    "prompt_usd": model.prompt_usd,
                    "completion_usd": model.completion_usd,
                    "thinks": model.thinks,
                }
                for model in models.text
            ],
            "image": [
                {
                    "id": model.id,
                    "label": model.label,
                    "usd_per_image": model.usd_per_image,
                    "max_prompt_chars": model.max_prompt_chars,
                    "sizes": dict(model.sizes),
                    **(
                        {"aspect_ratios": dict(model.aspect_ratios)}
                        if model.aspect_ratios
                        else {}
                    ),
                }
                for model in models.image
            ],
        },
        ensure_ascii=False,
    )


def with_custom_text_model(
    models: NanoGPTCustomModels, model: NanoGPTTextModel
) -> NanoGPTCustomModels:
    """文章モデルを先頭に入れる(同じ ID は置き換え、上限を超えた古いものは外す)。"""
    return NanoGPTCustomModels(text=_unique([model, *models.text]), image=models.image)


def with_custom_image_model(
    models: NanoGPTCustomModels, model: NanoGPTImageModel
) -> NanoGPTCustomModels:
    """画像モデルを先頭に入れる(同じ ID は置き換え、上限を超えた古いものは外す)。"""
    return NanoGPTCustomModels(text=models.text, image=_unique([model, *models.image]))


def without_custom_model(
    models: NanoGPTCustomModels, kind: Literal["text", "image"], model_id: str
) -> NanoGPTCustomModels:
    """自分で選んだモデルを控えから外す(控えに無ければそのまま)。"""
    if kind == "text":
        return NanoGPTCustomModels(
            text=tuple(model for model in models.text if model.id != model_id),
            image=models.image,
        )
    return NanoGPTCustomModels(
        text=models.text,
        image=tuple(model for model in models.image if model.id != model_id),
    )


def custom_models() -> NanoGPTCustomModels:
    """いま反映されている、自分で選んだモデル。"""
    return _config.custom


def resolve_text_model(
    model_id: object, custom: NanoGPTCustomModels | None = None
) -> NanoGPTTextModel | None:
    """ID から文章モデルを引く(確認済みの一覧、次に自分で選んだモデル)。"""
    found = find_text_model(model_id)
    if found is not None:
        return found
    text = str(model_id or "").strip()
    pool = (custom if custom is not None else _config.custom).text
    return next((model for model in pool if model.id == text), None)


def resolve_image_model(
    model_id: object, custom: NanoGPTCustomModels | None = None
) -> NanoGPTImageModel | None:
    """ID から画像モデルを引く(確認済みの一覧、次に自分で選んだモデル)。"""
    found = find_image_model(model_id)
    if found is not None:
        return found
    text = str(model_id or "").strip()
    pool = (custom if custom is not None else _config.custom).image
    return next((model for model in pool if model.id == text), None)


def normalize_nanogpt_text_model(
    value: object, custom: NanoGPTCustomModels | None = None
) -> str:
    """保存値を文章モデルの ID に正規化する。引けなければ既定。"""
    model = resolve_text_model(value, custom)
    return model.id if model is not None else NANOGPT_DEFAULT_TEXT_MODEL


def normalize_nanogpt_image_model(
    value: object, custom: NanoGPTCustomModels | None = None
) -> str:
    """保存値を画像モデルの ID に正規化する。引けなければ既定。"""
    model = resolve_image_model(value, custom)
    return model.id if model is not None else NANOGPT_DEFAULT_IMAGE_MODEL


def set_nanogpt_config(
    *,
    text_model: object = None,
    image_model: object = None,
    custom_models: object = None,
) -> None:
    """設定画面の値を反映する(起動時と保存時)。"""
    global _config
    _config = NanoGPTConfig(
        text_model=str(text_model or "").strip(),
        image_model=str(image_model or "").strip(),
        custom=parse_custom_models(custom_models),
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
    model = resolve_text_model(_config.text_model) or find_text_model(
        NANOGPT_DEFAULT_TEXT_MODEL
    )
    assert model is not None
    return model


def nanogpt_image_model() -> NanoGPTImageModel:
    """画像の生成に使うモデル。"""
    model = resolve_image_model(_config.image_model) or find_image_model(
        NANOGPT_DEFAULT_IMAGE_MODEL
    )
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


def nanogpt_image_aspect_ratio(
    preset: object, model: NanoGPTImageModel | None = None
) -> str | None:
    """サイズのプリセット名を、モデルへ送る aspect_ratio にする。

    大きさを段階と縦横比で決めるモデルだけが値を持つ。ほかのモデルは None(送らない)。
    """
    target = model or nanogpt_image_model()
    key = str(preset or "").strip().lower()
    if key not in NANOGPT_SIZE_PRESETS:
        key = NANOGPT_DEFAULT_SIZE_PRESET
    return target.aspect_ratios.get(key) or None
