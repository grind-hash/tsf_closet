"""NanoGPT への通信(OpenAI 互換の文章生成、画像生成、利用状況、モデル一覧)。

API キーと選んだモデルは呼ぶたびに nanogpt_config から読む(設定画面での保存がすぐ効く)。
生成のたびに nanogpt_usage の台帳へ積む。

実機(2026-12-07)で確かめた挙動:
- z-ai/glm-5.4 に reasoning_effort="none" を送ると 400 になるため、思考の指定は送らない。
  GLM・DeepSeek・Gemma は、送らなければ思考トークンをほとんど使わない。
  xiaomi/mimo-v2.6-pro は送らなくても思考する(2026-12-08)ので、出力の上限を広げて送る。
- usage は、非ストリームでは usage: {include: true}、ストリームでは
  stream_options: {include_usage: true} で返る。ストリームでは finish_reason の付いた
  最後のチャンクに載る。サブスクリプションの枠内は usage.cost が 0。
- 画像は data[0].b64_json に JPEG で返る。枠内は cost の項目が無い。
- モデルが受け付けない項目(chroma への seed など)を送ると 400 で断られる。
- chroma は、内容フィルターでプロンプトを断ることがある(400。枠も料金も使われない)。
  人数タグの boy / girl で掛かるため、nanogpt_image_prompt が成人を表す語へ直して送る。
- X-Provider・billing_mode・キャッシュ制御を送ると従量課金に切り替わり、サブスクリプション
  専用のキーでは断られる。送る項目はここで組み立てたものだけにする。
- 内容フィルターが生成を途中で止めることがある(2026-12-10)。HTTP は 200 のまま
  finish_reason が content_filter になり、そこまでの文章だけが返る(ストリームなしでは
  isPartial・terminationReason も付く)。同じ入力でも回によって通る。
  ストリームなしはやり直し、ストリームは受け側が選べるよう NanoGPTError(text_filtered) にする。
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import weakref
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from io import BytesIO
from typing import Any

import httpx
from PIL import Image

from ..consts.nanogpt import (
    NANOGPT_DECISION_CONCURRENCY,
    NANOGPT_DECISION_RETRY_AFTER_MAX_SECONDS,
    NANOGPT_EDIT_SOURCE_MAX_SIDE,
    NANOGPT_IMAGE_CONCURRENCY,
    NANOGPT_MIN_MAX_TOKENS,
    NANOGPT_RETRY_AFTER_MAX_SECONDS,
    NANOGPT_TEXT_CONCURRENCY,
    NANOGPT_TEXT_FILTER_RETRIES,
    NANOGPT_THINKING_EXTRA_TOKENS,
    NANOGPT_VISION_MAX_SIDE,
    NanoGPTImageModel,
)
from ..settings.config import settings
from . import nanogpt_usage
from .http_client import async_client
from .lmstudio_client import strip_reasoning
from .nanogpt_config import (
    nanogpt_api_key,
    nanogpt_base_url,
    nanogpt_image_aspect_ratio,
    nanogpt_image_model,
    nanogpt_image_size,
    nanogpt_text_model,
    resolve_text_model,
)

logger = logging.getLogger(__name__)

_CHAT_PATH = "/api/v1/chat/completions"
# 構造化判定(判断専用モデル)。本文は {model, state, questions}
_DECISION_PATH = "/api/v1/decisions"
_IMAGE_PATH = "/v1/images/generations"
_USAGE_PATH = "/api/subscription/v1/usage"
_TEXT_CATALOG_PATH = "/api/v1/models?detailed=true"
_IMAGE_CATALOG_PATH = "/api/subscription/v1/image-models"
# サブスクリプションの対象でない文章モデル。契約中のキーでは _TEXT_CATALOG_PATH が対象の
# モデルだけを返すことがあるため、全件を出すときはこちらも読んで合わせる
_PAID_TEXT_CATALOG_PATH = "/api/paid/v1/models?detailed=true"
# 画像モデルの全件(サブスクリプションの対象でないものを含む)
_ALL_IMAGE_CATALOG_PATH = "/api/v1/image-models"

# 利用状況・モデル一覧の取得(すぐ返る通信)
_PROBE_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
# モデル一覧の全件(数百件・数 MB)の取得
_FULL_CATALOG_TIMEOUT = httpx.Timeout(30.0, connect=5.0)
# Retry-After が無い 429 で待つ秒数
_DEFAULT_RETRY_AFTER_SECONDS = 2.0
# URL で返った画像を取りに行くときの大きさの上限
_MAX_IMAGE_DOWNLOAD_BYTES = 32 * 1024 * 1024
# 枠を使い切ったことを表す語(エラーの本文から拾う)
_QUOTA_WORDS = (
    "quota",
    "allowance",
    "limit reached",
    "daily limit",
    "weekly limit",
    "usage limit",
    "insufficient",
    "balance",
    "exhausted",
)
# 生成の終わり方(finish_reason)
_FINISH_FILTERED = "content_filter"
_FINISH_LENGTH = "length"


class NanoGPTError(Exception):
    """NanoGPT との通信の失敗。

    kind: not_configured / unauthorized / quota_text / quota_image / rate_limited /
          content_flagged / text_filtered / timeout / unreachable / http /
          invalid_response / empty
    """

    def __init__(self, kind: str, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = status


# 失敗は各モードの画面にそのまま出る
_FAILURE_HINTS: dict[str, str] = {
    "not_configured": (
        "NanoGPT の API キーが設定されていません。"
        "設定ファイルの NANOGPT_API_KEY を確かめてください。"
    ),
    "unauthorized": (
        "NanoGPT に API キーを断られました。"
        "設定ファイルの NANOGPT_API_KEY を確かめてください。"
    ),
    "quota_text": (
        "NanoGPT の入力トークンの枠を使い切りました。"
        "枠が戻るまで、文章は生成できません。"
    ),
    "quota_image": (
        "NanoGPT の今日の画像の枠を使い切りました。枠が戻るまで、画像は生成できません。"
    ),
    "rate_limited": (
        "NanoGPT への要求が混み合っています。少し待ってからもう一度お試しください。"
    ),
    "content_flagged": (
        "NanoGPT の内容フィルターが、この画像のプロンプトを受け付けませんでした。"
        "この生成では、枠も料金も使われていません。"
    ),
    "text_filtered": (
        "NanoGPT の内容フィルターが、文章の生成を途中で止めました。"
        "もう一度生成すると、最後まで書けることがあります。"
    ),
    "empty": (
        "NanoGPT のモデルが本文を返しませんでした。考えてから書くモデルでは、"
        "考えるだけで出力の上限に達することがあります。"
        "もう一度生成するか、ほかのモデルをお試しください。"
    ),
    "timeout": "NanoGPT の応答が時間内に返りませんでした。",
    "unreachable": "NanoGPT に接続できません。",
}
_FAILURE_FALLBACK = "NanoGPT での生成に失敗しました。"


def failure_message(exc: NanoGPTError) -> str:
    """失敗を、画面にそのまま出せる文にする(原因の英文を後ろに添える)。"""
    return f"{_FAILURE_HINTS.get(exc.kind, _FAILURE_FALLBACK)} ({exc})"


@dataclass(frozen=True)
class NanoGPTChatResult:
    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    # NanoGPT が請求した額(USD)。サブスクリプションの枠内は 0
    charged_usd: float = 0.0


@dataclass(frozen=True)
class NanoGPTImageResult:
    # PNG にそろえた画像
    images: list[bytes]
    model: str
    charged_usd: float = 0.0


# イベントループごとの同時実行の枠(テストはループを作り直すため、ループに結び付ける)
_slots: weakref.WeakKeyDictionary[
    asyncio.AbstractEventLoop, dict[str, asyncio.Semaphore]
] = weakref.WeakKeyDictionary()


_SLOT_LIMITS: dict[str, int] = {
    "text": NANOGPT_TEXT_CONCURRENCY,
    "image": NANOGPT_IMAGE_CONCURRENCY,
    "decision": NANOGPT_DECISION_CONCURRENCY,
}


def _slot(kind: str) -> asyncio.Semaphore:
    slots = _slots.setdefault(asyncio.get_running_loop(), {})
    if kind not in slots:
        limit = _SLOT_LIMITS.get(kind, NANOGPT_TEXT_CONCURRENCY)
        slots[kind] = asyncio.Semaphore(limit)
    return slots[kind]


def _headers() -> dict[str, str]:
    api_key = nanogpt_api_key()
    if not api_key:
        raise NanoGPTError("not_configured", "NANOGPT_API_KEY is not set.")
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def _max_tokens(requested: int | None, model_id: str) -> int:
    """送る出力の上限。思考するモデルは、思考に使うぶんを足す。"""
    limit = max(int(requested or 0), NANOGPT_MIN_MAX_TOKENS)
    model = resolve_text_model(model_id)
    if model is not None and model.thinks:
        limit += NANOGPT_THINKING_EXTRA_TOKENS
    return limit


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    return float(value)


def _error_detail(body: bytes) -> str:
    try:
        data = json.loads(body)
    except ValueError:
        return body.decode("utf-8", "replace").strip()[:300]
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("code") or "")[:300]
    if isinstance(error, str):
        return error[:300]
    return ""


def _looks_like_quota(detail: str) -> bool:
    lowered = detail.lower()
    return any(word in lowered for word in _QUOTA_WORDS)


def _http_error(status: int, body: bytes, scope: str) -> NanoGPTError:
    """HTTP のエラーを失敗の種類に振り分ける。scope は "text" / "image" / "probe"。"""
    detail = _error_detail(body)
    message = f"NanoGPT returned HTTP {status}" + (f": {detail}" if detail else "")
    # 枠を使い切ったときの本文の形は文書に無いため、実物をログに残す
    logger.warning("NanoGPT error: scope=%s status=%s detail=%s", scope, status, detail)
    quota_kind = "quota_image" if scope == "image" else "quota_text"
    if status == 402 or (status in (403, 429) and _looks_like_quota(detail)):
        return NanoGPTError(quota_kind, message, status=status)
    if status in (401, 403):
        return NanoGPTError("unauthorized", message, status=status)
    if status == 429:
        return NanoGPTError("rate_limited", message, status=status)
    # 画像の内容フィルター。実機(2026-12-07)では 400 で
    # "Content flagged as potentially sensitive. ..." が返る(枠も料金も使われない)
    if scope == "image" and "flagged" in detail.lower():
        return NanoGPTError("content_flagged", message, status=status)
    return NanoGPTError("http", message, status=status)


def _retry_wait(
    response: httpx.Response,
    body: bytes,
    max_wait: float = NANOGPT_RETRY_AFTER_MAX_SECONDS,
) -> float | None:
    """429 のあと待つ秒数。やり直さないときは None。"""
    if response.status_code != 429 or _looks_like_quota(_error_detail(body)):
        return None
    raw = response.headers.get("Retry-After", "").strip()
    try:
        wait = float(raw) if raw else _DEFAULT_RETRY_AFTER_SECONDS
    except ValueError:
        wait = _DEFAULT_RETRY_AFTER_SECONDS
    if wait > max_wait:
        return None
    return max(0.0, wait)


def _transport_error(exc: httpx.RequestError) -> NanoGPTError:
    if isinstance(exc, httpx.TimeoutException) and not isinstance(
        exc, httpx.ConnectTimeout
    ):
        return NanoGPTError("timeout", "NanoGPT did not respond in time.")
    return NanoGPTError(
        "unreachable", f"Could not connect to NanoGPT ({type(exc).__name__})."
    )


async def _request_json(
    method: str,
    path: str,
    *,
    payload: dict[str, Any] | None = None,
    timeout: float | httpx.Timeout,
    scope: str,
    retry_wait_max: float = NANOGPT_RETRY_AFTER_MAX_SECONDS,
) -> Any:
    """NanoGPT へ送り、JSON を返す。失敗は NanoGPTError。429 は 1 回だけやり直す。"""
    headers = _headers()
    url = f"{nanogpt_base_url()}{path}"
    for attempt in range(2):
        try:
            async with async_client(timeout=timeout) as client:
                response = await client.request(
                    method, url, headers=headers, json=payload
                )
        except httpx.RequestError as exc:
            raise _transport_error(exc) from exc
        if response.status_code >= 400:
            wait = (
                _retry_wait(response, response.content, retry_wait_max)
                if attempt == 0
                else None
            )
            if wait is not None:
                await asyncio.sleep(wait)
                continue
            raise _http_error(response.status_code, response.content, scope)
        try:
            return response.json()
        except ValueError as exc:
            raise NanoGPTError(
                "invalid_response", "NanoGPT returned a non-JSON response."
            ) from exc
    raise NanoGPTError("rate_limited", "NanoGPT returned HTTP 429.", status=429)


def _text_filtered_error() -> NanoGPTError:
    return NanoGPTError(
        "text_filtered", "NanoGPT stopped the text with a content filter."
    )


def _record_text_usage(model: str, usage: object) -> tuple[int, int, float]:
    """usage を台帳に積み、(入力トークン, 出力トークン, 請求額) を返す。"""
    data = usage if isinstance(usage, dict) else {}
    prompt_tokens = int(_number(data.get("prompt_tokens")))
    completion_tokens = int(_number(data.get("completion_tokens")))
    charged = _number(data.get("cost"))
    nanogpt_usage.record_text(model, prompt_tokens, completion_tokens, charged)
    return prompt_tokens, completion_tokens, charged


async def chat(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> NanoGPTChatResult:
    """文章を生成する(ストリームなし)。model を省くと設定画面で選んだモデル。

    temperature を省くと送らない(提供元の既定)。
    内容フィルターに途中で止められたら NANOGPT_TEXT_FILTER_RETRIES 回までやり直し、
    それでも止められたら NanoGPTError(text_filtered)。途中までの文章は返さない。
    """
    model_id = model or nanogpt_text_model().id
    payload: dict[str, Any] = {
        "model": model_id,
        "messages": messages,
        "max_tokens": _max_tokens(max_tokens, model_id),
        "usage": {"include": True},
    }
    if temperature is not None:
        payload["temperature"] = temperature
    prompt_tokens = completion_tokens = 0
    charged = 0.0
    attempts = 1 + NANOGPT_TEXT_FILTER_RETRIES
    for attempt in range(1, attempts + 1):
        async with _slot("text"):
            body = await _request_json(
                "POST",
                _CHAT_PATH,
                payload=payload,
                timeout=settings.nanogpt_text_timeout,
                scope="text",
            )
        try:
            choice = body["choices"][0]
            raw_content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise NanoGPTError(
                "invalid_response", "NanoGPT returned an unexpected response."
            ) from exc
        # 止められた回のぶんも使った量に数える
        used = _record_text_usage(model_id, body.get("usage"))
        prompt_tokens += used[0]
        completion_tokens += used[1]
        charged += used[2]
        content = strip_reasoning(str(raw_content or ""))
        if finish_reason == _FINISH_FILTERED:
            logger.warning(
                "NanoGPT text stopped by a content filter: model=%s attempt=%d/%d "
                "chars=%d",
                model_id,
                attempt,
                attempts,
                len(content),
            )
            continue
        if finish_reason == _FINISH_LENGTH:
            logger.warning(
                "NanoGPT text reached max_tokens: model=%s max_tokens=%s chars=%d",
                model_id,
                payload["max_tokens"],
                len(content),
            )
        if not content:
            raise NanoGPTError("empty", "NanoGPT returned an empty response.")
        return NanoGPTChatResult(
            content=content,
            model=model_id,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            charged_usd=charged,
        )
    raise _text_filtered_error()


async def chat_stream(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    max_tokens: int | None = None,
    on_usage: Callable[[float | None], None] | None = None,
    temperature: float | None = None,
) -> AsyncGenerator[str, None]:
    """文章をストリームで生成する。on_usage には請求額(USD)を渡す。

    429 のやり直しは、本文が届き始める前の 1 回だけ。
    temperature を省くと送らない(提供元の既定)。
    内容フィルターに途中で止められたら、届いた分を流し終えてから
    NanoGPTError(text_filtered) を送出する(やり直すかどうかは受け側が決める)。
    本文が 1 字も届かずに終わったら NanoGPTError(empty) を送出する
    (思考するモデルが、考えるだけで出力の上限を使い切ったときなど)。
    """
    model_id = model or nanogpt_text_model().id
    payload: dict[str, Any] = {
        "model": model_id,
        "messages": messages,
        "max_tokens": _max_tokens(max_tokens, model_id),
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if temperature is not None:
        payload["temperature"] = temperature
    headers = _headers()
    url = f"{nanogpt_base_url()}{_CHAT_PATH}"
    async with _slot("text"):
        for attempt in range(2):
            try:
                async with (
                    async_client(timeout=settings.nanogpt_text_timeout) as client,
                    client.stream("POST", url, headers=headers, json=payload) as resp,
                ):
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        wait = _retry_wait(resp, body) if attempt == 0 else None
                        if wait is not None:
                            await asyncio.sleep(wait)
                            continue
                        raise _http_error(resp.status_code, body, "text")
                    finish_reason: object = None
                    done = False
                    received = False
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            done = True
                            break
                        try:
                            data = json.loads(data_str)
                        except ValueError:
                            continue
                        if not isinstance(data, dict):
                            continue
                        choices = data.get("choices") or []
                        if choices:
                            content = (choices[0].get("delta") or {}).get("content")
                            if content:
                                received = True
                                yield content
                            finish_reason = (
                                choices[0].get("finish_reason") or finish_reason
                            )
                        if data.get("usage"):
                            _, _, charged = _record_text_usage(model_id, data["usage"])
                            if on_usage is not None:
                                on_usage(charged)
                    # usage は finish_reason と同じか後のチャンクに載るので、読み終えてから判定する
                    if finish_reason == _FINISH_FILTERED:
                        logger.warning(
                            "NanoGPT text stream stopped by a content filter: model=%s",
                            model_id,
                        )
                        raise _text_filtered_error()
                    if finish_reason == _FINISH_LENGTH:
                        logger.warning(
                            "NanoGPT text stream reached max_tokens: model=%s "
                            "max_tokens=%s",
                            model_id,
                            payload["max_tokens"],
                        )
                    elif finish_reason is None and not done:
                        # 途中で接続が切れたときの形。届いた分までを本文として扱う
                        logger.warning(
                            "NanoGPT text stream ended without a terminal marker: "
                            "model=%s",
                            model_id,
                        )
                    if not received:
                        raise NanoGPTError(
                            "empty", "NanoGPT returned an empty response."
                        )
                    return
            except httpx.RequestError as exc:
                raise _transport_error(exc) from exc


@dataclass(frozen=True)
class NanoGPTDecisionResult:
    # NanoGPT が返した応答(answers・usage を含む)
    body: dict[str, Any]
    input_tokens: int
    # NanoGPT が実際に請求した額(USD)。サブスクリプションの枠内は 0
    charged_usd: float


async def decide(
    payload: dict[str, Any], *, timeout: float | httpx.Timeout
) -> NanoGPTDecisionResult:
    """判断専用モデルへ state と質問を送る。失敗は NanoGPTError。

    payload は {model, state, questions}。ここで include_usage を足し、実際の請求額
    (usage.cost) を受け取る。足さないと見積もり(usage.estimated_cost)しか返らない。
    足したときの遅れは中央値で 0.05〜0.12 秒(実機 2026-12-18、3 モデル × 6 回)。
    サブスクリプションの枠内は usage.cost が 0 で、週の枠は入力トークンの数だけ減る。
    質問ごとの断り({"type": "refusal"})は 200 で返る。全問が断られると 400。
    """
    async with _slot("decision"):
        body = await _request_json(
            "POST",
            _DECISION_PATH,
            payload={**payload, "include_usage": True},
            timeout=timeout,
            scope="text",
            retry_wait_max=NANOGPT_DECISION_RETRY_AFTER_MAX_SECONDS,
        )
    if not isinstance(body, dict):
        raise NanoGPTError(
            "invalid_response", "NanoGPT returned an unexpected response."
        )
    raw_usage = body.get("usage")
    usage = raw_usage if isinstance(raw_usage, dict) else {}
    input_tokens = int(_number(usage.get("input_tokens")))
    charged = _number(usage.get("cost"))
    nanogpt_usage.record_decision(
        str(payload.get("model") or ""), input_tokens, charged
    )
    return NanoGPTDecisionResult(
        body=body, input_tokens=input_tokens, charged_usd=charged
    )


def jpeg_data_url(image_bytes: bytes, *, max_side: int, quality: int = 90) -> str:
    """画像を、長辺を max_side までに縮めた JPEG のデータ URL にする(透過は白地に重ねる)。"""
    with Image.open(BytesIO(image_bytes)) as source:
        source.load()
        if "A" in source.getbands() or "transparency" in source.info:
            rgba = source.convert("RGBA")
            image = Image.new("RGB", rgba.size, (255, 255, 255))
            image.paste(rgba, mask=rgba.getchannel("A"))
        else:
            image = source.convert("RGB")
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=quality)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def vision_user_content(text: str, image_bytes: bytes) -> list[dict[str, Any]]:
    """絵を添えた user メッセージの content(OpenAI 互換の形)。"""
    return [
        {"type": "text", "text": text},
        {
            "type": "image_url",
            "image_url": {
                "url": jpeg_data_url(image_bytes, max_side=NANOGPT_VISION_MAX_SIDE)
            },
        },
    ]


def _to_png(raw: bytes) -> bytes:
    """返ってきた画像(JPEG など)を PNG にそろえる。"""
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format == "PNG":
                return raw
            converted = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        buffer = BytesIO()
        converted.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception as exc:
        raise NanoGPTError(
            "invalid_response", "NanoGPT returned an unreadable image."
        ) from exc


async def _download_image(url: str) -> bytes:
    """URL で返った画像を取りに行く(https だけ)。"""
    if not url.startswith("https://"):
        raise NanoGPTError("invalid_response", "NanoGPT returned a non-https URL.")
    try:
        async with async_client(timeout=settings.nanogpt_image_timeout) as client:
            response = await client.get(url)
    except httpx.RequestError as exc:
        raise _transport_error(exc) from exc
    if response.status_code >= 400:
        raise NanoGPTError(
            "http",
            f"Image download returned HTTP {response.status_code}",
            status=response.status_code,
        )
    if len(response.content) > _MAX_IMAGE_DOWNLOAD_BYTES:
        raise NanoGPTError("invalid_response", "NanoGPT returned a too large image.")
    return response.content


async def _image_bytes(item: object) -> bytes:
    if isinstance(item, dict):
        encoded = item.get("b64_json")
        if isinstance(encoded, str) and encoded:
            try:
                return _to_png(base64.b64decode(encoded))
            except ValueError as exc:
                raise NanoGPTError(
                    "invalid_response", "NanoGPT returned broken image data."
                ) from exc
        url = item.get("url")
        if isinstance(url, str) and url:
            return _to_png(await _download_image(url))
    raise NanoGPTError("invalid_response", "NanoGPT returned no image.")


async def generate_image(
    *,
    prompt: str,
    size: str | None = None,
    seed: int | None = None,
    source_image: bytes | None = None,
    reference_image: bytes | None = None,
    model: NanoGPTImageModel | None = None,
) -> NanoGPTImageResult:
    """画像を 1 枚生成する。model を省くと設定画面で選んだモデル。

    size はプリセット名(portrait / landscape / square)。seed と source_image(描き変えの元)は、
    モデルが受け付けるときだけ送る。reference_image は描き変えのときだけ 2 枚目として
    添える(2 枚目が何の絵かは、呼び出し側が指示文に書く)。今日の枠を使い切っていれば
    送らずに失敗にする。
    """
    target = model or nanogpt_image_model()
    editing = target.edit and source_image is not None
    with_reference = editing and reference_image is not None
    payload: dict[str, Any] = {
        "model": target.id,
        "prompt": prompt.strip()[: target.max_prompt_chars],
        "n": 1,
        "size": nanogpt_image_size(size, target),
        "response_format": "b64_json",
    }
    # 大きさを段階と縦横比で決めるモデルには、向きを縦横比で伝える
    aspect_ratio = nanogpt_image_aspect_ratio(size, target)
    if aspect_ratio:
        payload["aspect_ratio"] = aspect_ratio
    if editing:
        assert source_image is not None
        source_url = jpeg_data_url(source_image, max_side=NANOGPT_EDIT_SOURCE_MAX_SIDE)
        if with_reference:
            assert reference_image is not None
            payload["imageDataUrls"] = [
                source_url,
                jpeg_data_url(reference_image, max_side=NANOGPT_EDIT_SOURCE_MAX_SIDE),
            ]
        else:
            payload["imageDataUrl"] = source_url
    elif target.seed and seed is not None:
        payload["seed"] = int(seed) % (2**32)

    _headers()  # キーが無ければ、利用状況を読む前に失敗にする
    if nanogpt_usage.image_quota_exhausted(await nanogpt_usage.get_usage()):
        raise NanoGPTError("quota_image", "The daily image allowance is used up.")

    async with _slot("image"):
        body = await _request_json(
            "POST",
            _IMAGE_PATH,
            payload=payload,
            timeout=settings.nanogpt_image_timeout,
            scope="image",
        )
    items = body.get("data") if isinstance(body, dict) else None
    if not isinstance(items, list) or not items:
        raise NanoGPTError("invalid_response", "NanoGPT returned no image.")
    images = [await _image_bytes(item) for item in items]
    charged = _number(body.get("cost"))
    nanogpt_usage.record_image(target.id, len(images), charged)
    return NanoGPTImageResult(images=images, model=target.id, charged_usd=charged)


async def fetch_usage() -> Any:
    """サブスクリプションの利用状況(NanoGPT が返す形のまま)。"""
    return await _request_json(
        "GET", _USAGE_PATH, timeout=_PROBE_TIMEOUT, scope="probe"
    )


def _catalog_items(body: object) -> list[dict[str, Any]]:
    items = body.get("data") if isinstance(body, dict) else body
    if not isinstance(items, list):
        raise NanoGPTError("invalid_response", "NanoGPT returned no model list.")
    return [item for item in items if isinstance(item, dict)]


async def fetch_text_catalog() -> list[dict[str, Any]]:
    """文章モデルの一覧(単価・倍率つき)。"""
    return _catalog_items(
        await _request_json(
            "GET", _TEXT_CATALOG_PATH, timeout=_PROBE_TIMEOUT, scope="probe"
        )
    )


async def fetch_image_catalog() -> list[dict[str, Any]]:
    """サブスクリプション対象の画像モデルの一覧(単価つき)。"""
    return _catalog_items(
        await _request_json(
            "GET", _IMAGE_CATALOG_PATH, timeout=_PROBE_TIMEOUT, scope="probe"
        )
    )


async def fetch_paid_text_catalog() -> list[dict[str, Any]]:
    """サブスクリプションの対象でない文章モデルの一覧(単価つき)。"""
    return _catalog_items(
        await _request_json(
            "GET",
            _PAID_TEXT_CATALOG_PATH,
            timeout=_FULL_CATALOG_TIMEOUT,
            scope="probe",
        )
    )


async def fetch_all_image_catalog() -> list[dict[str, Any]]:
    """画像モデルの全件の一覧(単価・受け付ける大きさつき)。"""
    return _catalog_items(
        await _request_json(
            "GET",
            _ALL_IMAGE_CATALOG_PATH,
            timeout=_FULL_CATALOG_TIMEOUT,
            scope="probe",
        )
    )
