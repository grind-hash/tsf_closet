"""LM Studio のサーバーへの通信。

OpenAI 互換の /v1/chat/completions で文章を生成し、LM Studio 独自の /api/v1/* で
モデルの一覧・ダウンロード・読み込みを行う。つなぎ先とトークンは呼ぶたびに
lmstudio_config から読む(設定画面での保存がすぐ効く)。

LM Studio 0.4.29 の実機で確かめた挙動:
- 認証が有効でトークンが無い・違うと 401。無効なら Authorization は見られない。
- 思考するモデルは reasoning_effort="none" で思考を止められる。止めないと、短い
  max_tokens では本文が空になる。思考の文は message.reasoning_content に分かれて返る。
- 読み込み済みのモデルを /api/v1/models/load で読み込むと 2 つ目の実体("key:2")が増える。
- /v1/chat/completions は知らないモデル名でも、読み込み済みのモデルで答える。
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..consts.lmstudio import LMSTUDIO_CONTEXT_LENGTH
from ..settings.config import settings
from .http_client import async_client
from .lmstudio_config import lmstudio_api_key, lmstudio_base_url, lmstudio_config
from .model_execution_gate import model_execution_gate

logger = logging.getLogger(__name__)

# 一覧・状態の取得(すぐ返る通信)
_PROBE_TIMEOUT = httpx.Timeout(5.0, connect=3.0)
# ダウンロードの開始・解放
_ACTION_TIMEOUT = httpx.Timeout(30.0, connect=5.0)
# モデルの読み込み(大きいモデルは時間がかかる)
_LOAD_TIMEOUT = httpx.Timeout(600.0, connect=5.0)

# 生成の出力の上限。呼び出し側の値は NovelAI 向けに小さいことがあるため使わない
DEFAULT_MAX_TOKENS = 4096

# 読み込み済みと分かったモデルを、この秒数は一覧を読み直さずに使う
_READY_CACHE_SECONDS = 60.0

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"


class LMStudioClientError(Exception):
    """LM Studio との通信の失敗。

    kind: not_configured / unreachable / timeout / unauthorized / not_found /
          http / invalid_response / empty
    """

    def __init__(self, kind: str, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = status


# 補助の生成の失敗は、各モードの画面にそのまま出る。確かめる場所を添える
_FAILURE_HINTS: dict[str, str] = {
    "not_configured": (
        "LM Studio の準備が済んでいません。設定の「補助の文章生成」で準備してください。"
    ),
    "unreachable": (
        "LM Studio に接続できません。LM Studio のサーバーが起動しているか、"
        "設定の「補助の文章生成」で確かめてください。"
    ),
    "timeout": (
        "LM Studio の応答が時間内に返りませんでした。"
        "設定の「補助の文章生成」で状態を確かめてください。"
    ),
    "unauthorized": (
        "LM Studio に API トークンを断られました。"
        "設定の「補助の文章生成」でトークンを確かめてください。"
    ),
}
_FAILURE_FALLBACK = "LM Studio での補助の文章生成に失敗しました。"


def failure_message(exc: LMStudioClientError) -> str:
    """失敗を、画面にそのまま出せる文にする(原因の英文を後ろに添える)。"""
    return f"{_FAILURE_HINTS.get(exc.kind, _FAILURE_FALLBACK)} ({exc})"


@dataclass(frozen=True)
class LMStudioInstance:
    """読み込み済みの実体。同じモデルが複数あることがある。"""

    id: str
    context_length: int | None


@dataclass(frozen=True)
class LMStudioModel:
    id: str
    display_name: str
    instances: tuple[LMStudioInstance, ...] = ()
    max_context_length: int | None = None
    size_bytes: int | None = None
    # 思考を止められるか(reasoning_effort="none" を付けてよいか)
    reasoning_can_disable: bool = False
    # 独自の API から得た情報か。False のときは id しか分からない
    detailed: bool = False

    @property
    def loaded(self) -> bool:
        return bool(self.instances)

    @property
    def context_length(self) -> int | None:
        """読み込み済みの実体のコンテキスト長(複数あれば最大)。"""
        lengths = [
            item.context_length for item in self.instances if item.context_length
        ]
        return max(lengths) if lengths else None


# (つなぎ先, モデル) -> (モデルの情報, 使える期限)
_ready_cache: dict[tuple[str, str], tuple[LMStudioModel, float]] = {}


def reset_cache() -> None:
    """読み込み済みの記憶を捨てる(設定の変更・読み込みや解放のあと)。"""
    _ready_cache.clear()


def strip_reasoning(text: str) -> str:
    """本文に混ざった思考の文を取り除く。

    <think>…</think> を除く。閉じタグだけなら後ろを、開きタグだけなら前を使う。
    """
    cleaned = _THINK_BLOCK.sub("", text)
    lower = cleaned.lower()
    close = lower.rfind(_THINK_CLOSE)
    if close != -1:
        cleaned = cleaned[close + len(_THINK_CLOSE) :]
    else:
        opened = lower.find(_THINK_OPEN)
        if opened != -1:
            cleaned = cleaned[:opened]
    return cleaned.strip()


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("type") or "")[:200]
    return ""


async def _request(
    method: str,
    path: str,
    *,
    payload: dict[str, Any] | None = None,
    timeout: httpx.Timeout,
) -> Any:
    """LM Studio へ送り、JSON を返す。失敗は LMStudioClientError。

    エラー文にはつなぎ先とトークンを入れない。
    """
    base_url = lmstudio_base_url()
    if not base_url:
        raise LMStudioClientError("not_configured", "LM Studio URL is not set.")
    headers = {"Content-Type": "application/json"}
    api_key = lmstudio_api_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        # trust_env=False: プロキシの環境変数で LAN 宛ての通信を外へ出さない
        async with async_client(timeout=timeout, trust_env=False) as client:
            response = await client.request(
                method, f"{base_url}{path}", headers=headers, json=payload
            )
    except httpx.ConnectTimeout as exc:
        raise LMStudioClientError(
            "unreachable", "Could not connect to LM Studio."
        ) from exc
    except httpx.TimeoutException as exc:
        raise LMStudioClientError(
            "timeout", "LM Studio did not respond in time."
        ) from exc
    except httpx.RequestError as exc:
        raise LMStudioClientError(
            "unreachable", f"Could not connect to LM Studio ({type(exc).__name__})."
        ) from exc

    status = response.status_code
    if status in (401, 403):
        raise LMStudioClientError(
            "unauthorized", "LM Studio rejected the API token.", status=status
        )
    if status >= 400:
        detail = _error_detail(response)
        raise LMStudioClientError(
            "not_found" if status == 404 else "http",
            f"LM Studio returned HTTP {status}" + (f": {detail}" if detail else ""),
            status=status,
        )
    try:
        return response.json()
    except ValueError as exc:
        raise LMStudioClientError(
            "invalid_response", "LM Studio returned a non-JSON response."
        ) from exc


def _as_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _parse_native_model(item: dict[str, Any]) -> LMStudioModel:
    instances = []
    for raw in item.get("loaded_instances") or []:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        config = raw.get("config") if isinstance(raw.get("config"), dict) else {}
        instances.append(
            LMStudioInstance(
                id=str(raw["id"]), context_length=_as_int(config.get("context_length"))
            )
        )
    capabilities = item.get("capabilities")
    reasoning = (
        capabilities.get("reasoning") if isinstance(capabilities, dict) else None
    )
    allowed = reasoning.get("allowed_options") if isinstance(reasoning, dict) else None
    key = str(item["key"])
    return LMStudioModel(
        id=key,
        display_name=str(item.get("display_name") or key),
        instances=tuple(instances),
        max_context_length=_as_int(item.get("max_context_length")),
        size_bytes=_as_int(item.get("size_bytes")),
        reasoning_can_disable=isinstance(allowed, list) and "off" in allowed,
        detailed=True,
    )


async def list_models_with_source() -> tuple[list[LMStudioModel], bool]:
    """文章生成に使えるモデルの一覧(ダウンロード済みのもの)と、独自の API で得たか。

    独自の /api/v1/models(0.4.0 以降)から、種類が llm のものだけを返す。無い版では
    OpenAI 互換の /v1/models の id だけを返す(埋め込み用のモデルも混ざる)。
    """
    try:
        data = await _request("GET", "/api/v1/models", timeout=_PROBE_TIMEOUT)
    except LMStudioClientError as exc:
        if exc.kind != "not_found":
            raise
        data = await _request("GET", "/v1/models", timeout=_PROBE_TIMEOUT)
        items = data.get("data") if isinstance(data, dict) else None
        return [
            LMStudioModel(id=str(item["id"]), display_name=str(item["id"]))
            for item in items or []
            if isinstance(item, dict) and item.get("id")
        ], False
    items = data.get("models") if isinstance(data, dict) else None
    return [
        _parse_native_model(item)
        for item in items or []
        if isinstance(item, dict) and item.get("type") == "llm" and item.get("key")
    ], True


async def list_models() -> list[LMStudioModel]:
    """文章生成に使えるモデルの一覧(ダウンロード済みのもの)。"""
    models, _native = await list_models_with_source()
    return models


async def start_download(model: str) -> dict[str, Any]:
    """モデルのダウンロードを始める。済みなら status が already_downloaded。"""
    data = await _request(
        "POST",
        "/api/v1/models/download",
        payload={"model": model},
        timeout=_ACTION_TIMEOUT,
    )
    return data if isinstance(data, dict) else {}


async def download_status(job_id: str) -> dict[str, Any]:
    data = await _request(
        "GET", f"/api/v1/models/download/status/{job_id}", timeout=_PROBE_TIMEOUT
    )
    return data if isinstance(data, dict) else {}


async def load_model(model: str, context_length: int) -> dict[str, Any]:
    """モデルを読み込む。読み込み済みのまま呼ぶと実体が増えるので、先に解放しておく。"""
    data = await _request(
        "POST",
        "/api/v1/models/load",
        payload={"model": model, "context_length": context_length},
        timeout=_LOAD_TIMEOUT,
    )
    reset_cache()
    return data if isinstance(data, dict) else {}


async def unload_instance(instance_id: str) -> None:
    await _request(
        "POST",
        "/api/v1/models/unload",
        payload={"instance_id": instance_id},
        timeout=_ACTION_TIMEOUT,
    )
    reset_cache()


async def _ensure_ready(model: str) -> LMStudioModel | None:
    """生成の前に、モデルの情報を得て、読み込まれていなければ読み込む。

    LM Studio を起動し直すとモデルは外れる。そのまま生成を送ると LM Studio の既定の
    コンテキスト長で読み込まれ、長いプロンプトが入りきらないため、ここで読み込む。
    小さいコンテキスト長で読み込み済みのものは触らない(読み込み直しは準備の操作で行う)。
    情報が得られないときは None(思考を止める指定を付けずに生成を試す)。
    """
    key = (lmstudio_base_url(), model)
    cached = _ready_cache.get(key)
    if cached is not None and cached[1] > time.monotonic():
        return cached[0]
    try:
        models = await list_models()
    except LMStudioClientError as exc:
        if exc.kind in ("unreachable", "timeout", "unauthorized", "not_configured"):
            raise
        return None
    found = next((item for item in models if item.id == model), None)
    if found is None or not found.detailed:
        return found
    if found.loaded:
        _ready_cache[key] = (found, time.monotonic() + _READY_CACHE_SECONDS)
        return found
    try:
        await load_model(model, LMSTUDIO_CONTEXT_LENGTH)
    except LMStudioClientError as exc:
        # 読み込めなくても、生成の要求で LM Studio 側が読み込むのを試す
        logger.warning("LM Studio model load failed before generation: %s", exc)
    return found


async def generate(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> tuple[str, str]:
    """文章を生成し、(本文, 答えたモデル) を返す。model を省くと設定のモデルを使う。"""
    target = model or lmstudio_config().model
    if not target:
        raise LMStudioClientError("not_configured", "LM Studio model is not set.")
    payload: dict[str, Any] = {
        "model": target,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": False,
    }
    timeout = httpx.Timeout(float(settings.lmstudio_request_timeout), connect=5.0)
    started = time.monotonic()
    error: LMStudioClientError | None = None
    data: Any = None
    # 並列に出された生成がサーバー側の待ち行列でタイムアウトしないよう、直列にする。
    # ゲートは通り抜けた例外をトレースつきで記録するので、失敗は外へ出てから投げる
    async with model_execution_gate.hold("text", "lmstudio", target):
        try:
            known = await _ensure_ready(target)
            if known is not None and known.reasoning_can_disable:
                payload["reasoning_effort"] = "none"
            data = await _request(
                "POST", "/v1/chat/completions", payload=payload, timeout=timeout
            )
        except LMStudioClientError as exc:
            error = exc
    if error is not None:
        logger.warning(
            "LM Studio generate failed: model=%s kind=%s", target, error.kind
        )
        raise error

    try:
        content = data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LMStudioClientError(
            "invalid_response", "LM Studio returned an unexpected response."
        ) from exc
    text = strip_reasoning(str(content))
    if not text:
        raise LMStudioClientError("empty", "LM Studio returned an empty response.")
    answered = str(data.get("model") or target) if isinstance(data, dict) else target
    logger.info(
        "LM Studio generate: model=%s seconds=%.1f chars=%d",
        answered,
        time.monotonic() - started,
        len(text),
    )
    return text, answered
