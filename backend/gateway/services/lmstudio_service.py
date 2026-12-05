"""LM Studio の準備(設定画面の「準備する」の各段)と、状態のまとめ。

段は、サーバーの起動(この PC のときだけ)・モデルのダウンロード・読み込み・確認の
生成。順に呼ぶのは画面側で、ここは 1 段ずつ行う。LM Studio 本体の導入と、認証の
設定・トークンの作成は LM Studio 側でしかできないため、ここでは扱わない。
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ..consts.lmstudio import (
    LMSTUDIO_CONTEXT_LENGTH,
    LMSTUDIO_DEFAULT_PORT,
    LMSTUDIO_DOWNLOAD_PAGE_URL,
    LMSTUDIO_FALLBACK_CONTEXT_LENGTH,
    LMSTUDIO_MODE_LOCAL,
    LMSTUDIO_RECOMMENDED_MODEL,
)
from . import lmstudio_client
from .lmstudio_client import LMStudioClientError, LMStudioModel
from .lmstudio_config import (
    lmstudio_api_key_source,
    lmstudio_base_url,
    lmstudio_config,
)

logger = logging.getLogger(__name__)

# lms server start の待ち時間。LM Studio が動いていなければ、先にその起動を待つ
_CLI_TIMEOUT_SECONDS = 90
# 起動のあと、サーバーが応答するまで待つ時間
_SERVER_READY_SECONDS = 20
# 確認の生成の出力の上限(思考を止められないモデルでも本文まで届く程度)
_TEST_MAX_TOKENS = 512

_CLIENT_ERROR_CODES = {
    "not_configured": "lmstudio_not_configured",
    "unreachable": "lmstudio_unreachable",
    "timeout": "lmstudio_timeout",
    "unauthorized": "lmstudio_unauthorized",
    "not_found": "lmstudio_model_not_found",
    "empty": "lmstudio_empty_response",
}
# 状態の API の server に出す値(通信の失敗の種類から)
_SERVER_STATES = {
    "not_configured": "not_configured",
    "unreachable": "unreachable",
    "timeout": "timeout",
    "unauthorized": "unauthorized",
}
_DOWNLOAD_ACTIVE = ("downloading", "paused")


class LMStudioSetupError(Exception):
    """準備の段の失敗。code は画面の文言を選ぶためのもの。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def setup_error_from(exc: LMStudioClientError) -> LMStudioSetupError:
    return LMStudioSetupError(
        _CLIENT_ERROR_CODES.get(exc.kind, "lmstudio_error"), str(exc)
    )


def _model_view(model: LMStudioModel) -> dict[str, Any]:
    return {
        "id": model.id,
        "display_name": model.display_name,
        "loaded": model.loaded,
        "context_length": model.context_length,
        "max_context_length": model.max_context_length,
        "size_bytes": model.size_bytes,
    }


class LMStudioService:
    def __init__(self) -> None:
        # 進行中のダウンロード(つなぎ先・モデル・ジョブ ID・進み具合)
        self._download: dict[str, Any] | None = None

    @staticmethod
    def find_cli() -> Path | None:
        """LM Studio の CLI(lms)の場所。LM Studio を 1 回起動すると置かれる。"""
        name = "lms.exe" if sys.platform == "win32" else "lms"
        candidate = Path.home() / ".lmstudio" / "bin" / name
        if candidate.is_file():
            return candidate
        found = shutil.which("lms")
        return Path(found) if found else None

    async def _refresh_download(self, base_url: str) -> dict[str, Any] | None:
        download = self._download
        if download is None or download["base_url"] != base_url:
            return None
        if download["status"] in _DOWNLOAD_ACTIVE:
            try:
                data = await lmstudio_client.download_status(download["job_id"])
            except LMStudioClientError as exc:
                if exc.kind == "not_found":
                    # LM Studio を起動し直すとジョブは消える
                    self._download = None
                    return None
            else:
                download["status"] = str(data.get("status") or download["status"])
                for key in ("downloaded_bytes", "total_size_bytes"):
                    if isinstance(data.get(key), int):
                        download[key] = data[key]
        return {
            "model": download["model"],
            "status": download["status"],
            "downloaded_bytes": download.get("downloaded_bytes"),
            "total_size_bytes": download.get("total_size_bytes"),
        }

    async def get_status(self) -> dict[str, Any]:
        """設定画面に出す状態。通信の失敗は server の値で表し、例外にしない。"""
        config = lmstudio_config()
        base_url = lmstudio_base_url()
        is_local = config.mode == LMSTUDIO_MODE_LOCAL
        if sys.platform == "win32":
            platform_name = "windows"
        elif sys.platform.startswith("linux"):
            platform_name = "linux"
        else:
            platform_name = "other"

        models: list[LMStudioModel] = []
        manageable = False
        try:
            models, manageable = await lmstudio_client.list_models_with_source()
            server = "ok"
        except LMStudioClientError as exc:
            server = _SERVER_STATES.get(exc.kind, "error")

        download = await self._refresh_download(base_url) if server == "ok" else None
        return {
            "mode": config.mode,
            "platform": platform_name,
            "base_url": base_url,
            "cli_found": self.find_cli() is not None if is_local else None,
            "server": server,
            "models": [_model_view(model) for model in models],
            # 独自の API が使えるか(ダウンロードと読み込みをこちらから行えるか)
            "manageable": manageable,
            "recommended_model": LMSTUDIO_RECOMMENDED_MODEL,
            "model": config.model,
            "context_length_target": LMSTUDIO_CONTEXT_LENGTH,
            "download": download,
            "api_key_source": lmstudio_api_key_source(),
            "ready": server == "ok"
            and bool(config.model)
            and any(model.id == config.model for model in models),
            "download_page_url": LMSTUDIO_DOWNLOAD_PAGE_URL,
        }

    async def start_server(self) -> dict[str, Any]:
        """この PC の LM Studio のサーバーを起動する(lms server start)。

        実行するのは見つけた lms だけで、引数は固定。起動済みでも成功で返る。
        """
        if lmstudio_config().mode != LMSTUDIO_MODE_LOCAL:
            raise LMStudioSetupError(
                "lmstudio_not_local",
                "The server can only be started when LM Studio runs on this PC.",
            )
        cli = self.find_cli()
        if cli is None:
            raise LMStudioSetupError(
                "lmstudio_cli_not_found", "The LM Studio CLI (lms) was not found."
            )
        args = [str(cli), "server", "start", "--port", str(LMSTUDIO_DEFAULT_PORT)]
        try:
            # イベントループの種類によらず動くよう、別スレッドで待つ
            completed = await asyncio.to_thread(
                subprocess.run,
                args,
                capture_output=True,
                timeout=_CLI_TIMEOUT_SECONDS,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise LMStudioSetupError(
                "lmstudio_start_failed", "lms server start did not finish in time."
            ) from exc
        except OSError as exc:
            raise LMStudioSetupError(
                "lmstudio_start_failed", f"Failed to run lms: {type(exc).__name__}"
            ) from exc
        if completed.returncode != 0:
            output = (completed.stdout or b"").decode("utf-8", errors="replace")
            logger.warning("lms server start failed: %s", output[-500:])
            raise LMStudioSetupError(
                "lmstudio_start_failed",
                f"lms server start exited with code {completed.returncode}.",
            )

        deadline = time.monotonic() + _SERVER_READY_SECONDS
        while True:
            try:
                await lmstudio_client.list_models()
                return {"status": "running"}
            except LMStudioClientError as exc:
                if exc.kind == "unauthorized":
                    # 起動はしている。認証の案内は状態の表示で行う
                    return {"status": "running"}
                if time.monotonic() >= deadline:
                    raise setup_error_from(exc) from exc
            await asyncio.sleep(1.0)

    async def download_model(self, model: str) -> dict[str, Any]:
        """モデルのダウンロードを始める。進み具合は get_status の download で読む。"""
        try:
            data = await lmstudio_client.start_download(model)
        except LMStudioClientError as exc:
            raise setup_error_from(exc) from exc
        status = str(data.get("status") or "")
        job_id = data.get("job_id")
        if status == "already_downloaded" or not job_id:
            self._download = None
            return {"status": status or "already_downloaded"}
        self._download = {
            "base_url": lmstudio_base_url(),
            "model": model,
            "job_id": str(job_id),
            "status": status or "downloading",
            "downloaded_bytes": data.get("downloaded_bytes"),
            "total_size_bytes": data.get("total_size_bytes"),
        }
        return {"status": self._download["status"]}

    async def load_model(self, model: str) -> dict[str, Any]:
        """モデルを、準備で決めたコンテキスト長で読み込む。

        十分な長さで 1 つだけ読み込み済みならそのまま使う。それ以外は、同じモデルの
        実体をすべて解放してから読み込む(読み込み済みのまま読み込むと実体が増える)。
        """
        try:
            models = await lmstudio_client.list_models()
        except LMStudioClientError as exc:
            raise setup_error_from(exc) from exc
        found = next((item for item in models if item.id == model), None)
        if found is None:
            raise LMStudioSetupError(
                "lmstudio_model_not_downloaded", "The model is not downloaded yet."
            )
        if not found.detailed:
            # 独自の API が無い版では読み込みを指示できない。生成の要求で読み込まれる
            return {"status": "skipped", "context_length": None, "reduced": False}

        target = min(
            LMSTUDIO_CONTEXT_LENGTH, found.max_context_length or LMSTUDIO_CONTEXT_LENGTH
        )
        if len(found.instances) == 1 and (found.context_length or 0) >= target:
            return {
                "status": "already_loaded",
                "context_length": found.context_length,
                "reduced": target < LMSTUDIO_CONTEXT_LENGTH,
            }

        last_error: LMStudioClientError | None = None
        try:
            for instance in found.instances:
                await lmstudio_client.unload_instance(instance.id)
            lengths = dict.fromkeys(
                [target, min(LMSTUDIO_FALLBACK_CONTEXT_LENGTH, target)]
            )
            for length in lengths:
                try:
                    await lmstudio_client.load_model(model, length)
                except LMStudioClientError as exc:
                    if exc.kind != "http":
                        raise
                    # メモリ不足などで読み込めないときは、短い長さで試す
                    last_error = exc
                    continue
                return {
                    "status": "loaded",
                    "context_length": length,
                    "reduced": length < LMSTUDIO_CONTEXT_LENGTH,
                }
        except LMStudioClientError as exc:
            raise setup_error_from(exc) from exc
        assert last_error is not None
        raise setup_error_from(last_error) from last_error

    async def test_generation(self, model: str) -> dict[str, Any]:
        """短い生成を 1 回行い、使えることを確かめる。

        サーバーに無いモデル名でも、LM Studio は読み込み済みの別のモデルで答える。
        それを選んだモデルの成功と取り違えないよう、先に一覧で確かめる。
        """
        started = time.monotonic()
        try:
            models = await lmstudio_client.list_models()
        except LMStudioClientError as exc:
            raise setup_error_from(exc) from exc
        if not any(item.id == model for item in models):
            raise LMStudioSetupError(
                "lmstudio_model_not_downloaded", "The model is not downloaded yet."
            )
        try:
            _, answered = await lmstudio_client.generate(
                [{"role": "user", "content": "Reply with the single word: OK"}],
                model=model,
                max_tokens=_TEST_MAX_TOKENS,
            )
        except LMStudioClientError as exc:
            raise setup_error_from(exc) from exc
        return {
            "status": "ok",
            "model": answered,
            "seconds": round(time.monotonic() - started, 1),
        }


lmstudio_service = LMStudioService()
