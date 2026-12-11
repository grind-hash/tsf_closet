"""
LLMサービス

画像説明（Vision）と心境生成（LLM）のプロバイダー切り替えを管理。
- selfhost: LiteLLM Proxy経由でローカルモデル使用
- openrouter: OpenRouter API経由でクラウドモデル使用
- nanogpt: NanoGPT API経由でクラウドモデル使用(モデルは設定画面で選ぶ)
"""

from __future__ import annotations

import base64
import json
import logging
from collections.abc import AsyncGenerator, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from ..consts.lmstudio import LMSTUDIO_ADULT_CONTENT_NOTE
from ..consts.nanogpt import (
    NANOGPT_PROMPT_CHAIN_IMAGE_RULE,
    NANOGPT_PROMPT_CHAIN_RULE,
    NANOGPT_TEXT_TEMPERATURE,
)
from ..settings.config import settings
from .aux_text_routing import aux_text_scope
from .cost_tracker import record_cost
from .hakoniwa_text import normalize_japanese
from .http_client import async_client
from .llm_json import strip_code_fence
from .lmstudio_config import lmstudio_adult_note_scope, lmstudio_adult_note_wanted
from .model_execution_gate import model_execution_gate
from .nanogpt_config import nanogpt_vision_model_id
from .novelai_generation_guard import consume_novelai_text_generation
from .providers import (
    Provider,
    resolve_image_description_provider,
    resolve_image_provider,
    resolve_text_provider,
    route_text_provider,
)

logger = logging.getLogger(__name__)


class LLMServiceError(RuntimeError):
    """LLMサービスエラー

    user_message: 画面にそのまま出せる失敗の理由(利用者向けに書いた文だけ)。
    retryable: やり直すと結果が変わりうるか(キーの誤りや枠切れは False)。
    """

    def __init__(
        self,
        *args: object,
        user_message: str | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(*args)
        self.user_message = user_message
        self.retryable = retryable


class LLMTextFilteredError(LLMServiceError):
    """提供元の内容フィルターが、文章の生成を途中で止めた。

    ストリームでは、届いた分を流し終えたあとに送出される。同じ入力でも回によって
    通るので、受け側は届いた分を捨てて作り直せる。
    """


# ストリームの受け側が、内容フィルターによる中断を例外で受け取るか。
# 既定(False)では、届いた分までを本文として終える(作り直しの合図を画面へ送れない受け側のため)
_filtered_text_raises: ContextVar[bool] = ContextVar(
    "filtered_text_raises", default=False
)


@contextmanager
def filtered_text_raises() -> Iterator[None]:
    """この中のストリーム生成は、内容フィルターに止められたら LLMTextFilteredError を送出する。

    届いた文章を捨てて作り直せる受け側が使う。
    """
    token = _filtered_text_raises.set(True)
    try:
        yield
    finally:
        _filtered_text_raises.reset(token)


# 本文の生成の失敗を定型文に置き換えたときの、利用者向けの理由の控え
_text_failure_notices: ContextVar[list[str] | None] = ContextVar(
    "text_failure_notices", default=None
)


@contextmanager
def collect_text_failures() -> Iterator[list[str]]:
    """この中で本文を定型文に置き換えた失敗の、利用者向けの理由を集める。

    定型文の本文とは別に、理由を画面へ知らせる受け側が使う。
    """
    notices: list[str] = []
    token = _text_failure_notices.set(notices)
    try:
        yield notices
    finally:
        _text_failure_notices.reset(token)


def note_text_failure(error: BaseException) -> None:
    """本文を定型文に置き換えた失敗のうち、利用者向けの理由があるものを控える。

    collect_text_failures の外では何もしない。
    """
    notices = _text_failure_notices.get()
    message = getattr(error, "user_message", None)
    if notices is not None and message and message not in notices:
        notices.append(message)


@dataclass
class UsageInfo:
    """使用量情報"""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMResult:
    """LLM呼び出し結果"""

    content: str
    provider: str  # "selfhost" / "openrouter" / "novelai" / "nanogpt" / "lmstudio"
    usage: UsageInfo | None = None
    cost_usd: float | None = None
    model: str | None = None


def build_chat_messages(
    system_prompt: str,
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """OpenAI 互換の messages 配列を組み立てる。

    history には過去のやり取り({"role": "user"|"assistant", "content": str})
    を古い順に渡す。role が user/assistant 以外、または content が空の要素は
    無視する。system と最後の user の間に挟むことで、会話の続きとして
    応答させる。
    """
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for item in history or []:
        role = str(item.get("role") or "")
        content = str(item.get("content") or "")
        if role not in {"user", "assistant"} or not content:
            continue
        messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_prompt})
    return messages


# =============================================================================
# OpenRouter LLMクライアント
# =============================================================================


class OpenRouterLLMClient:
    """OpenRouter LLMクライアント

    OpenRouter APIを使用して画像説明・心境生成を行う。
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        vision_model: str | None = None,
        llm_model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key or settings.openrouter_api_key
        self.base_url = (base_url or settings.openrouter_base_url).rstrip("/")
        self.vision_model = vision_model or settings.openrouter_vision_model
        self.llm_model = llm_model or settings.openrouter_llm_model
        self.timeout = timeout or settings.openrouter_llm_timeout

    def _get_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "TSF Game",
        }

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        """画像を説明する（Vision API）"""
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        payload = {
            "model": self.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                    ],
                }
            ],
            "max_tokens": 4096,
            "usage": {"include": True},
        }

        async with async_client(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["choices"][0]["message"]["content"]
        usage, cost = self._extract_usage(result)

        logger.info(
            f"OpenRouter vision: model={self.vision_model}, cost=${cost or 0:.6f}"
        )

        return LLMResult(
            content=content,
            provider="openrouter",
            usage=usage,
            cost_usd=cost,
            model=self.vision_model,
        )

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMResult:
        """テキストを生成する"""
        payload = {
            "model": self.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": 4096,
            "usage": {"include": True},
        }

        async with async_client(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["choices"][0]["message"]["content"]
        usage, cost = self._extract_usage(result)

        logger.info(f"OpenRouter LLM: model={self.llm_model}, cost=${cost or 0:.6f}")

        return LLMResult(
            content=content,
            provider="openrouter",
            usage=usage,
            cost_usd=cost,
            model=self.llm_model,
        )

    async def generate_text_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        """テキストをストリーミング生成する

        usage_callback を渡すと、ストリーム末尾のusageチャンクから
        取得したAPI料金(USD)を通知する。
        history は system と最後の user の間に挟む過去のやり取り
        ({"role": "user"|"assistant", "content": str} の列)。
        """
        payload = {
            "model": self.llm_model,
            "messages": build_chat_messages(system_prompt, user_prompt, history),
            "max_tokens": 4096,
            "stream": True,
            # 最終チャンクに usage / cost を含める
            "usage": {"include": True},
        }

        async with (
            async_client(timeout=self.timeout) as client,
            client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            ) as response,
        ):
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:
                    continue
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        if data.get("usage") and usage_callback is not None:
                            _, cost = self._extract_usage(data)
                            usage_callback(cost)
                        # usage付きの最終チャンクは choices が空になり得る
                        choices = data.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta", {})
                        content = delta.get("content")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

    def _extract_usage(
        self, response: dict[str, Any]
    ) -> tuple[UsageInfo | None, float | None]:
        """使用量・料金情報を抽出"""
        usage_data = response.get("usage", {})
        if not usage_data:
            return None, None

        usage = UsageInfo(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )
        cost = usage_data.get("cost")

        return usage, cost


# =============================================================================
# NovelAI LLMクライアント
# =============================================================================


# モデルごとのデフォルトサンプリングパラメータ
_NOVELAI_MODEL_PARAMS: dict[str, dict[str, Any]] = {
    "xialong-v1": {
        "top_k": 250,
        "top_p": 0.95,
        "temperature": 0.85,
        # 行頭の "***" のみ停止扱いにする (生成1トークン目が "***" になり空応答化する事象の回避)
        "stop": ["\n***", "\n["],
    },
    "glm-4-6": {"top_k": 40, "top_p": 0.95, "temperature": 1.0},
}


class NovelAILLMClient:
    """NovelAI LLMクライアント (OpenAI互換エンドポイント)

    NovelAI Text APIを使用して心境生成を行う。
    注意: stream=true が必須 (falseだとtoken_idsが返される)
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key or settings.novelai_api_key
        self.base_url = (base_url or settings.novelai_text_base_url).rstrip("/")
        self.model = model or settings.novelai_text_model
        self.timeout = timeout or settings.novelai_text_timeout

    def _get_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model_override: str | None = None,
        max_tokens: int = 4096,
    ) -> LLMResult:
        """テキストを生成する（内部でストリーミングを使用）

        NovelAI APIではstream=falseの場合token_idsが返されるため、
        内部でストリーミングを使用し、全チャンクを結合して返す。
        """
        effective_model = model_override or self.model
        content_parts: list[str] = []
        async for chunk in self.generate_text_stream(
            system_prompt,
            user_prompt,
            model_override=model_override,
            max_tokens=max_tokens,
        ):
            content_parts.append(chunk)

        content = "".join(content_parts)
        logger.info(f"NovelAI LLM: model={effective_model}, length={len(content)}")

        return LLMResult(
            content=content,
            provider="novelai",
            model=effective_model,
        )

    async def generate_text_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        model_override: str | None = None,
        max_tokens: int = 4096,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        """テキストをストリーミング生成する

        SSEフォーマットでレスポンスを受け取り、delta.contentを順次yield。
        history は system と最後の user の間に挟む過去のやり取り。
        """
        effective_model = model_override or self.model
        # 1 回の操作で NovelAI の文章生成は 1 回まで(送る前に数える)
        consume_novelai_text_generation()
        sampling_params = _NOVELAI_MODEL_PARAMS.get(effective_model, {})
        payload = {
            "model": effective_model,
            "messages": build_chat_messages(system_prompt, user_prompt, history),
            "max_tokens": max_tokens,
            "stream": True,  # 必須: falseだとtoken_idsが返される
            **sampling_params,
        }

        try:
            async with (
                model_execution_gate.hold("text", "novelai", effective_model),
                async_client(timeout=self.timeout) as client,
                client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._get_headers(),
                    json=payload,
                ) as response,
            ):
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            choices = data.get("choices", [])
                            if choices:
                                delta = choices[0].get("delta", {})
                                content = delta.get("content")
                                if content:
                                    yield content
                                finish_reason = choices[0].get("finish_reason")
                                if finish_reason:
                                    log = (
                                        logger.info
                                        if finish_reason == "stop"
                                        else logger.warning
                                    )
                                    log(
                                        "NovelAI LLM stream finished: model=%s reason=%s",
                                        effective_model,
                                        finish_reason,
                                    )
                                    break
                        except json.JSONDecodeError:
                            logger.warning(f"NovelAI SSE parse error: {data_str}")
                            continue
        except httpx.TimeoutException as e:
            logger.error(f"NovelAI LLM timeout: {e}")
            raise LLMServiceError(f"NovelAI API timeout: {e}") from e
        except httpx.HTTPStatusError as e:
            logger.error(f"NovelAI LLM HTTP error: {e.response.status_code}")
            raise LLMServiceError(f"NovelAI API error: {e.response.status_code}") from e


# =============================================================================
# LLMサービス（プロバイダー切り替え）
# =============================================================================


# =============================================================================
# プロバイダー別クライアントを同じ形に揃える薄い包み
# =============================================================================
#
# OpenRouter / NovelAI のクライアントは LLMResult を返し、LiteLLM(selfhost) は
# 文字列を返す。この差を LLMService の各メソッドで吸収すると同じ if 分岐が
# 何度も現れるため、ここで揃えて LLMService は _client_for() を 1 回呼ぶだけにする。


class _TextClient(Protocol):
    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult: ...

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult: ...

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]: ...

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult: ...


class _OpenRouterTextClient:
    def __init__(self, client: OpenRouterLLMClient) -> None:
        self._client = client

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        return await self._client.describe_image(image_bytes, prompt)

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        # OpenRouter は用途によらず同じ LLM モデルを使う
        return await self._client.generate_text(system_prompt, user_prompt)

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        return self._client.generate_text_stream(
            system_prompt,
            user_prompt,
            usage_callback=usage_callback,
            history=history,
        )

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult:
        from .prompts import build_image_edit_prompt, get_image_edit_system_prompt

        system_prompt = get_image_edit_system_prompt(
            image_provider=provider,
            nsfw_mode=nsfw_mode,
            suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
        )
        if extra_system_suffix:
            system_prompt = system_prompt + extra_system_suffix
        user_prompt = build_image_edit_prompt(
            instruction=instruction,
            current_description=current_description,
        )
        return await self._client.generate_text(system_prompt, user_prompt)


class _NovelAITextClient:
    def __init__(self, client: NovelAILLMClient) -> None:
        self._client = client

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        # LLMService._vision_or_edit_client_for が NovelAI を selfhost へ落とすため到達しない
        raise LLMServiceError("NovelAI text API does not support image description")

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        kwargs: dict[str, Any] = {"model_override": model_override}
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        return await self._client.generate_text(system_prompt, user_prompt, **kwargs)

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        kwargs: dict[str, Any] = {"model_override": model_override, "history": history}
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        return self._client.generate_text_stream(system_prompt, user_prompt, **kwargs)

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult:
        # 同上: NovelAI には画像編集プロンプト生成の経路が無い
        raise LLMServiceError("NovelAI text API does not support image edit prompts")


class _SelfhostTextClient:
    """LiteLLM Proxy。文字列を返すクライアントを LLMResult に包む。"""

    def __init__(self, client: Any) -> None:
        self._client = client

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        content = await self._client.describe_image(image_bytes, prompt)
        return LLMResult(
            content=content, provider="selfhost", model=settings.litellm_llava_model
        )

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        if purpose == "feeling":
            content = await self._client.generate_feeling(system_prompt, user_prompt)
            model = settings.litellm_feeling_model
        else:
            content = await self._client.generate_text(system_prompt, user_prompt)
            model = settings.litellm_llm_model
        return LLMResult(content=content, provider="selfhost", model=model)

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        return self._client.generate_feeling_stream(
            system_prompt, user_prompt, history=history
        )

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult:
        content = await self._client.generate_image_edit_prompt(
            instruction=instruction,
            current_description=current_description,
            provider=provider,
            extra_system_suffix=extra_system_suffix,
            nsfw_mode=nsfw_mode,
            suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
        )
        return LLMResult(
            content=content, provider="selfhost", model=settings.litellm_llm_model
        )


class _LMStudioTextClient:
    """LM Studio。設定画面「補助の文章生成」の送り先としてだけ使う。

    本文・画像説明・画像編集プロンプトには route_text_provider が LM Studio を
    返さないため、generate 以外は到達しない。
    """

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        raise LLMServiceError("LM Studio is not used for image description")

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        # 用途によらず設定画面で決めたモデルを使う。呼び出し側の max_tokens は
        # NovelAI 向けに小さいことがあるため使わない(OpenRouter と同じ扱い)
        from . import lmstudio_client

        if lmstudio_adult_note_wanted():
            # 小さなモデルは成人向けの指示を黙って控えめに書き換えることがあるので、
            # 画像用のタグへの変換では省かず書くよう明示する(元の指示の決まりが先)
            system_prompt = (
                f"{system_prompt}\n{LMSTUDIO_ADULT_CONTENT_NOTE}"
                if system_prompt.strip()
                else LMSTUDIO_ADULT_CONTENT_NOTE
            )
        try:
            content, model = await lmstudio_client.generate(
                build_chat_messages(system_prompt, user_prompt)
            )
        except lmstudio_client.LMStudioClientError as exc:
            # 補助の生成の受け側がそろって受けられる型にする
            raise LLMServiceError(lmstudio_client.failure_message(exc)) from exc
        return LLMResult(content=content, provider="lmstudio", model=model)

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        raise LLMServiceError("LM Studio is not used for streaming text")

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult:
        raise LLMServiceError("LM Studio is not used for image edit prompts")


# やり直しても結果が変わらない NanoGPT の失敗(キー・枠)
_NANOGPT_NO_RETRY_KINDS = frozenset(
    {"not_configured", "unauthorized", "quota_text", "quota_image"}
)


def _nanogpt_llm_error(exc: Exception) -> LLMServiceError:
    """NanoGPT の失敗を、生成の受け側がそろって受けられる型にする。"""
    from . import nanogpt_client

    assert isinstance(exc, nanogpt_client.NanoGPTError)
    message = nanogpt_client.failure_message(exc)
    if exc.kind == "text_filtered":
        return LLMTextFilteredError(message, user_message=message)
    return LLMServiceError(
        message,
        user_message=message,
        retryable=exc.kind not in _NANOGPT_NO_RETRY_KINDS,
    )


class _NanoGPTTextClient:
    """NanoGPT。用途によらず設定画面で選んだ文章モデルを使う。

    呼び出し側の model_override は NovelAI のモデル名なので使わない。max_tokens は
    NovelAI 向けに小さいことがあるため、クライアントが下限まで引き上げる。

    generate と stream は、日本語の文の途中で英語や中国語へ切り替わるのを抑えるため
    temperature を送り、それでも残る簡体字は日本の漢字へ置き換える。
    """

    @staticmethod
    async def _chat(
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> LLMResult:
        from . import nanogpt_client

        try:
            result = await nanogpt_client.chat(
                messages, model=model, max_tokens=max_tokens, temperature=temperature
            )
        except nanogpt_client.NanoGPTError as exc:
            raise _nanogpt_llm_error(exc) from exc
        return LLMResult(
            content=result.content,
            provider="nanogpt",
            usage=UsageInfo(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.prompt_tokens + result.completion_tokens,
            ),
            # サブスクリプションの枠内は 0(料金の集計には載らない)
            cost_usd=result.charged_usd or None,
            model=result.model,
        )

    async def describe_image(self, image_bytes: bytes, prompt: str) -> LLMResult:
        from . import nanogpt_client

        return await self._chat(
            [
                {
                    "role": "user",
                    "content": nanogpt_client.vision_user_content(prompt, image_bytes),
                }
            ],
            model=nanogpt_vision_model_id(),
        )

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        purpose: Literal["feeling", "text"],
        model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        result = await self._chat(
            build_chat_messages(system_prompt, user_prompt),
            max_tokens=max_tokens,
            temperature=NANOGPT_TEXT_TEMPERATURE,
        )
        result.content = normalize_japanese(result.content)
        return result

    async def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        from . import nanogpt_client

        try:
            async for piece in nanogpt_client.chat_stream(
                build_chat_messages(system_prompt, user_prompt, history),
                max_tokens=max_tokens,
                on_usage=usage_callback,
                temperature=NANOGPT_TEXT_TEMPERATURE,
            ):
                # 置き換えは 1 字ずつなので、届いた断片ごとに掛けてよい
                yield normalize_japanese(piece)
        except nanogpt_client.NanoGPTError as exc:
            raise _nanogpt_llm_error(exc) from exc

    async def image_edit_prompt(
        self,
        *,
        instruction: str,
        current_description: str,
        provider: str,
        nsfw_mode: bool,
        extra_system_suffix: str,
        suppress_gender_discomfort_cues: bool,
    ) -> LLMResult:
        from .prompts import build_image_edit_prompt, get_image_edit_system_prompt

        system_prompt = get_image_edit_system_prompt(
            image_provider=provider,
            nsfw_mode=nsfw_mode,
            suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
        )
        if extra_system_suffix:
            system_prompt = system_prompt + extra_system_suffix
        user_prompt = build_image_edit_prompt(
            instruction=instruction,
            current_description=current_description,
        )
        return await self._chat(build_chat_messages(system_prompt, user_prompt))


class LLMService:
    """LLMサービス

    画像説明・心境生成のプロバイダーを設定に基づいて切り替え。
    """

    def __init__(self) -> None:
        self._openrouter_client: OpenRouterLLMClient | None = None
        self._novelai_client: NovelAILLMClient | None = None
        # LiteLLMクライアントは遅延インポート
        self._litellm_client = None

    def _get_openrouter_client(self) -> OpenRouterLLMClient:
        if self._openrouter_client is None:
            self._openrouter_client = OpenRouterLLMClient()
        return self._openrouter_client

    def _get_novelai_client(self) -> NovelAILLMClient:
        if self._novelai_client is None:
            self._novelai_client = NovelAILLMClient()
        return self._novelai_client

    def _get_litellm_client(self):
        if self._litellm_client is None:
            from .litellm_client import litellm_client

            self._litellm_client = litellm_client
        return self._litellm_client

    def _client_for(self, provider: Provider) -> _TextClient:
        """テキスト生成のクライアント。プロバイダーをそのまま対応させる。"""
        if provider == Provider.OPENROUTER:
            return _OpenRouterTextClient(self._get_openrouter_client())
        if provider == Provider.NOVELAI:
            return _NovelAITextClient(self._get_novelai_client())
        if provider == Provider.LMSTUDIO:
            # 明示しないと下の LiteLLM(利用者が選んでいない送り先)へ落ちる
            return _LMStudioTextClient()
        if provider == Provider.NANOGPT:
            return _NanoGPTTextClient()
        return _SelfhostTextClient(self._get_litellm_client())

    def _vision_or_edit_client_for(self, provider: Provider) -> _TextClient:
        """画像説明と画像編集プロンプトのクライアント。

        NovelAI のテキスト API にはこの 2 つの経路が無いため、従来どおり
        openrouter・nanogpt 以外はすべて LiteLLM(selfhost) を使う。
        """
        if provider == Provider.OPENROUTER:
            return _OpenRouterTextClient(self._get_openrouter_client())
        if provider == Provider.NANOGPT:
            return _NanoGPTTextClient()
        return _SelfhostTextClient(self._get_litellm_client())

    async def describe_image(
        self,
        image_bytes: bytes,
        prompt: str,
        provider_override: str | None = None,
    ) -> LLMResult:
        """画像を説明する

        Args:
            image_bytes: 画像バイナリ
            prompt: 説明を求めるプロンプト
            provider_override: プロバイダー指定（省略時は設定値）

        Returns:
            LLMResult
        """
        provider = resolve_image_description_provider(provider_override)
        return await self._vision_or_edit_client_for(provider).describe_image(
            image_bytes, prompt
        )

    async def generate_feeling(
        self,
        system_prompt: str,
        user_prompt: str,
        provider_override: str | None = None,
        novelai_model_override: str | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        """心境テキストを生成する

        Args:
            system_prompt: システムプロンプト
            user_prompt: ユーザープロンプト
            provider_override: プロバイダー指定（省略時は設定値）

        Returns:
            LLMResult
        """
        # 補助の生成なら、設定で選んだ送り先へ回すことがある
        provider = route_text_provider(resolve_text_provider(provider_override))
        return await self._client_for(provider).generate(
            system_prompt,
            user_prompt,
            purpose="feeling",
            model_override=novelai_model_override,
            max_tokens=max_tokens,
        )

    async def generate_feeling_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        provider_override: str | None = None,
        novelai_model_override: str | None = None,
        max_tokens: int | None = None,
        usage_callback: Callable[[float | None], None] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        """心境テキストをストリーミング生成する

        Args:
            system_prompt: システムプロンプト
            user_prompt: ユーザープロンプト
            provider_override: プロバイダー指定（省略時は設定値）
            usage_callback: OpenRouter利用時にAPI料金(USD)を受け取るコールバック
            history: system と最後の user の間に挟む過去のやり取り
                ({"role": "user"|"assistant", "content": str} の列)

        Yields:
            テキストチャンク

        Raises:
            LLMTextFilteredError: filtered_text_raises の中で、提供元の内容フィルターに
                途中で止められたとき(届いた分は流し終えている)
        """
        provider = resolve_text_provider(provider_override)
        try:
            async for chunk in self._client_for(provider).stream(
                system_prompt,
                user_prompt,
                model_override=novelai_model_override,
                max_tokens=max_tokens,
                usage_callback=usage_callback,
                history=history,
            ):
                yield chunk
        except LLMTextFilteredError:
            # 作り直せる受け側(filtered_text_raises)にだけ伝える。
            # ほかの受け側では、届いた分までを本文として終える
            if _filtered_text_raises.get():
                raise

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        provider_override: str | None = None,
        novelai_model_override: str | None = None,
    ) -> LLMResult:
        """テキストを生成する (汎用)

        Args:
            system_prompt: システムプロンプト
            user_prompt: ユーザープロンプト
            provider_override: プロバイダー指定（省略時は設定値）

        Returns:
            LLMResult
        """
        provider = route_text_provider(resolve_text_provider(provider_override))
        return await self._client_for(provider).generate(
            system_prompt,
            user_prompt,
            purpose="text",
            model_override=novelai_model_override,
        )

    async def generate_image_edit_prompt(
        self,
        instruction: str,
        current_description: str,
        provider_override: str | None = None,
        nsfw_mode: bool = False,
        extra_system_suffix: str = "",
        suppress_gender_discomfort_cues: bool = False,
    ) -> LLMResult:
        """画像編集プロンプトを生成する

        Args:
            instruction: ユーザーの着せ替え指示
            current_description: 現在の画像の説明
            provider_override: プロバイダー指定（省略時は設定値）
            nsfw_mode: NSFWモードかどうか
            extra_system_suffix: システムプロンプト末尾に付与する追加指示（メモリ優先指示等）
            suppress_gender_discomfort_cues: 性別適合時に恥ずかしさ・官能キューを抑止

        Returns:
            LLMResult
        """
        provider = resolve_text_provider(provider_override)
        return await self._vision_or_edit_client_for(provider).image_edit_prompt(
            instruction=instruction,
            current_description=current_description,
            provider=provider,
            nsfw_mode=nsfw_mode,
            extra_system_suffix=extra_system_suffix,
            suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
        )

    async def generate_novelai_image_prompt(
        self,
        instruction: str,
        previous_prompt: str | None = None,
        character_base_tags: str | None = None,
        nsfw_mode: bool = False,
        language: str = "ja",
        system_prompt_override: str | None = None,
        gender: str = "man",
        clothing_color_consistency: bool = False,
        enable_multiple_people: bool = False,
        novelai_model_override: str | None = None,
        session_characters_section: str | None = None,
        extra_system_suffix: str = "",
        suppress_gender_discomfort_cues: bool = False,
        image_bytes: bytes | None = None,
    ) -> str:
        """NovelAI画像生成プロンプトを生成する (T006)

        ユーザーの指示をNovelAI用タグプロンプトに変換する。
        NovelAI GLM-4.6を使用。画像が NanoGPT の構成では NanoGPT で作り、
        image_bytes(いまの絵)があれば添えて読ませる。

        Args:
            instruction: ユーザーの指示
            previous_prompt: 前回生成したプロンプト（継続の場合）
            character_base_tags: キャラクターベースタグ（初回の場合）
            nsfw_mode: NSFWモードかどうか
            language: 指示言語
            system_prompt_override: カスタムシステムプロンプト（行動モード等）。
                指定された場合、デフォルトのシステムプロンプトを置き換える。
            gender: キャラクターの元の性別（"man" または "woman"）
            extra_system_suffix: システムプロンプト末尾に付与する追加指示（メモリ優先指示等）
            suppress_gender_discomfort_cues: 性別適合時に恥ずかしさ・官能キューを抑止

        Returns:
            NovelAI用タグプロンプト（カンマ区切り）
        """
        from .prompt_expander_prompts import (
            JAPANESE_TAG_GLOSSARY_RULE,
            replace_false_friend_tokens,
        )
        from .prompts import (
            GENDER_CONGRUENT_IMAGE_CUE_RULE,
            build_novelai_prompt_generation_user,
            get_novelai_prompt_generation_system,
        )

        if system_prompt_override:
            system_prompt = system_prompt_override
            if suppress_gender_discomfort_cues:
                system_prompt = system_prompt + GENDER_CONGRUENT_IMAGE_CUE_RULE
        else:
            system_prompt = get_novelai_prompt_generation_system(
                nsfw_mode=nsfw_mode,
                instruction_language=language,
                clothing_color_consistency=clothing_color_consistency,
                enable_multiple_people=enable_multiple_people,
                suppress_gender_discomfort_cues=suppress_gender_discomfort_cues,
            )
        # ショーツ(下着)とハーフパンツ(外衣)の取り違えを防ぐ語彙注意
        system_prompt = system_prompt + "\n" + JAPANESE_TAG_GLOSSARY_RULE
        if extra_system_suffix:
            system_prompt = system_prompt + extra_system_suffix
        user_prompt = build_novelai_prompt_generation_user(
            instruction=instruction,
            previous_prompt=previous_prompt,
            enable_multiple_people=enable_multiple_people,
            session_characters_section=session_characters_section,
        )

        if resolve_image_provider() is Provider.NANOGPT:
            # 絵を文章だけから描くモデル向け。文章生成のプロバイダーによらず NanoGPT で作る
            generated_prompt = await self._nanogpt_chain_prompt(
                system_prompt, user_prompt, image_bytes
            )
        else:
            # NovelAI GLM-4.6を使用。タグへの変換は補助の生成なので、設定画面
            # 「補助の文章生成」で選んだ送り先があればそちらで生成する
            provider = route_text_provider(Provider.NOVELAI, aux=True)
            if provider is Provider.NOVELAI:
                result = await self._get_novelai_client().generate_text(
                    system_prompt, user_prompt, model_override=novelai_model_override
                )
            else:
                with lmstudio_adult_note_scope():
                    result = await self._client_for(provider).generate(
                        system_prompt, user_prompt, purpose="text"
                    )
                # 戻り値は文字列だけなので、料金はここで集計へ加算する
                record_cost(getattr(result, "cost_usd", None))

            # 生成されたプロンプトをクリーンアップ（余分な空白・改行を除去）
            generated_prompt = result.content.strip()

        # 「ショーツ」を英語の shorts と直訳した単独タグだけを panties に直す。
        # 一律に置換すると men's shorts / black shorts まで下着になる。
        generated_prompt = replace_false_friend_tokens(generated_prompt, instruction)

        logger.info(
            f"NovelAI prompt generation: instruction='{instruction[:30]}...', "
            f"prompt_length={len(generated_prompt)}"
        )

        return generated_prompt

    @staticmethod
    async def _nanogpt_chain_prompt(
        system_prompt: str, user_prompt: str, image_bytes: bytes | None
    ) -> str:
        """NanoGPT の画像モデル向けのタグのプロンプトを作る。

        いまの絵があれば添えて、絵を読めるモデルに状態を読み取らせる。絵つきの生成が
        失敗したら、絵を添えずに 1 回だけやり直す(送り先は NanoGPT のまま)。
        """
        from . import nanogpt_client

        system = system_prompt + NANOGPT_PROMPT_CHAIN_RULE
        try:
            if image_bytes:
                try:
                    content = nanogpt_client.vision_user_content(
                        user_prompt, image_bytes
                    )
                    result = await nanogpt_client.chat(
                        [
                            {
                                "role": "system",
                                "content": system + NANOGPT_PROMPT_CHAIN_IMAGE_RULE,
                            },
                            {"role": "user", "content": content},
                        ],
                        model=nanogpt_vision_model_id(),
                    )
                    record_cost(result.charged_usd)
                    return result.content.strip()
                except nanogpt_client.NanoGPTError as exc:
                    if exc.kind in _NANOGPT_NO_RETRY_KINDS:
                        raise
                    logger.warning(
                        "NanoGPT prompt with image failed (%s); retrying without it",
                        exc.kind,
                    )
                except OSError as exc:
                    # 添える絵を読めなかった(壊れた画像など)
                    logger.warning("NanoGPT prompt image unreadable: %s", exc)
            result = await nanogpt_client.chat(build_chat_messages(system, user_prompt))
        except nanogpt_client.NanoGPTError as exc:
            raise _nanogpt_llm_error(exc) from exc
        record_cost(result.charged_usd)
        return result.content.strip()

    async def generate_character_tags_batch(
        self,
        items: list[dict[str, str]],
        *,
        provider_override: str | None = None,
        novelai_model_override: str | None = None,
    ) -> list[dict[str, str]]:
        """Batch generate NovelAI-compatible tag strings for N characters in one call.

        Args:
            items: list of ``{id, name, natural}`` dicts (1..4 entries).
            provider_override: optional provider override.
            novelai_model_override: the user's NovelAI text model (used only
                when the text provider is NovelAI).

        Returns:
            List of ``{id, tags}`` dicts. The ``id`` order matches input. If
            the LLM returns malformed JSON, one retry is attempted; on second
            failure :class:`LLMServiceError` is raised (mapped to HTTP 502
            by the router).

        See research.md R-001.
        """
        if not items:
            return []
        if len(items) > 4:
            raise LLMServiceError("too_many_items")

        system_prompt = (
            "You convert natural-language character descriptions into "
            "NovelAI-compatible Danbooru-style English tag strings. "
            "Always respond with a single JSON object exactly matching "
            'the schema: {"results": [{"id": <input id>, "tags": '
            '"tag1, tag2, ..."}]} . The number of result entries MUST '
            "equal the number of input items, and each id MUST be echoed "
            "verbatim. Use lowercase, comma-separated tags only. Never "
            "include any explanation or extra keys.\n"
            "Rules for each tag string:\n"
            "- Start with the gender/count tag (1girl, 1boy or 1other) when the "
            "description makes it clear.\n"
            "- Describe only the visible look: body, hair, eyes, face, clothing "
            "and accessories.\n"
            "- Do not add quality tags (masterpiece, best quality, ...), solo, "
            "the character's name, personality or the background."
        )
        # Compose user prompt as JSON for stable parsing.
        user_prompt = json.dumps({"items": items}, ensure_ascii=False)

        async def _call_once() -> str:
            # タグへの変換は補助の生成として扱う
            with aux_text_scope():
                result = await self.generate_feeling(
                    system_prompt,
                    user_prompt,
                    provider_override=provider_override,
                    novelai_model_override=novelai_model_override,
                )
            return result.content

        last_error: Exception | None = None
        for attempt in range(2):
            try:
                raw = await _call_once()
                parsed = _parse_tag_batch_response(raw, items)
                return parsed
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                logger.warning(
                    "generate_character_tags_batch parse failure (attempt %d): %s",
                    attempt + 1,
                    exc,
                )
                continue
            except Exception as exc:  # network etc.
                last_error = exc
                logger.warning(
                    "generate_character_tags_batch transport failure (attempt %d): "
                    "%s: %s",
                    attempt + 1,
                    type(exc).__name__,
                    exc,
                )
                continue

        raise LLMServiceError(f"batch_tag_generation_failed: {last_error!s}")


def _parse_tag_batch_response(
    raw: str, expected_items: list[dict[str, str]]
) -> list[dict[str, str]]:
    """Parse LLM JSON output for batch tag generation.

    Raises ``ValueError`` on schema mismatch; ``json.JSONDecodeError`` on
    non-JSON content. The caller catches both and may retry once.
    """
    cleaned = strip_code_fence(raw)
    data = json.loads(cleaned)
    if not isinstance(data, dict) or "results" not in data:
        raise ValueError("missing results key")
    results = data["results"]
    if not isinstance(results, list) or len(results) != len(expected_items):
        raise ValueError("results length mismatch")
    expected_ids = {item["id"] for item in expected_items}
    out: list[dict[str, str]] = []
    for entry in results:
        if not isinstance(entry, dict):
            raise ValueError("non-dict result entry")
        eid = entry.get("id")
        tags = entry.get("tags", "")
        if eid not in expected_ids:
            raise ValueError(f"unknown id {eid}")
        if not isinstance(tags, str):
            raise ValueError("tags not string")
        out.append({"id": str(eid), "tags": tags.strip()})
    return out


llm_service = LLMService()
