"""LM Studio の準備(起動・ダウンロード・読み込み・確認)と、準備の API のテスト。"""

from __future__ import annotations

import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.consts.lmstudio import LMSTUDIO_RECOMMENDED_MODEL
from gateway.services import lmstudio_config as config
from gateway.services import lmstudio_service as service_module
from gateway.services.lmstudio_service import LMStudioService, LMStudioSetupError
from tests.support.lmstudio import GEMMA, FakeLMStudio, native_model
from tests.support.stubs import StubSettingsService

router_module = importlib.import_module("gateway.routes.lmstudio_router")

_REMOTE_URL = "http://192.168.11.112:1234"
_TOKEN = "sk-lm-secret-token"


@pytest.fixture
def server(monkeypatch) -> FakeLMStudio:
    config.set_lmstudio_config(mode="local")
    return FakeLMStudio().install(monkeypatch)


@pytest.fixture
def service() -> LMStudioService:
    return LMStudioService()


def _use_cli(monkeypatch, path: str | None = "/opt/lmstudio/bin/lms") -> None:
    monkeypatch.setattr(
        LMStudioService, "find_cli", staticmethod(lambda: Path(path) if path else None)
    )


def _stub_run(monkeypatch, *, returncode: int = 0, error: Exception | None = None):
    calls: list[tuple[list[str], dict]] = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if error is not None:
            raise error
        return SimpleNamespace(returncode=returncode, stdout=b"out", stderr=b"")

    monkeypatch.setattr(service_module.subprocess, "run", run)
    return calls


def test_find_cli_prefers_the_lmstudio_folder(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(service_module.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setattr(service_module.sys, "platform", "linux")
    monkeypatch.setattr(service_module.shutil, "which", lambda _name: None)
    assert LMStudioService.find_cli() is None

    monkeypatch.setattr(service_module.shutil, "which", lambda _name: "/usr/bin/lms")
    assert LMStudioService.find_cli() == Path("/usr/bin/lms")

    bundled = tmp_path / ".lmstudio" / "bin" / "lms"
    bundled.parent.mkdir(parents=True)
    bundled.write_text("")
    assert LMStudioService.find_cli() == bundled


def test_find_cli_uses_the_exe_on_windows(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(service_module.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setattr(service_module.sys, "platform", "win32")
    monkeypatch.setattr(service_module.shutil, "which", lambda _name: None)
    bundled = tmp_path / ".lmstudio" / "bin" / "lms.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_text("")
    assert LMStudioService.find_cli() == bundled


async def test_start_server_runs_the_fixed_command(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    _use_cli(monkeypatch)
    calls = _stub_run(monkeypatch)

    assert await service.start_server() == {"status": "running"}

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ["/opt/lmstudio/bin/lms", "server", "start", "--port", "1234"]
    # シェルを通さず、待ち時間に上限を付ける
    assert "shell" not in kwargs
    assert kwargs["timeout"] > 0


async def test_start_server_is_refused_for_another_pc(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    config.set_lmstudio_config(mode="remote", base_url=_REMOTE_URL)
    _use_cli(monkeypatch)
    calls = _stub_run(monkeypatch)

    with pytest.raises(LMStudioSetupError) as raised:
        await service.start_server()
    assert raised.value.code == "lmstudio_not_local"
    assert calls == []


async def test_start_server_without_cli(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    _use_cli(monkeypatch, None)
    calls = _stub_run(monkeypatch)

    with pytest.raises(LMStudioSetupError) as raised:
        await service.start_server()
    assert raised.value.code == "lmstudio_cli_not_found"
    assert calls == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"returncode": 1},
        {"error": subprocess.TimeoutExpired(cmd="lms", timeout=90)},
        {"error": FileNotFoundError("lms")},
    ],
)
async def test_start_server_failures(
    server: FakeLMStudio, service: LMStudioService, monkeypatch, kwargs
) -> None:
    _use_cli(monkeypatch)
    _stub_run(monkeypatch, **kwargs)
    with pytest.raises(LMStudioSetupError) as raised:
        await service.start_server()
    assert raised.value.code == "lmstudio_start_failed"


async def test_start_server_with_authentication_counts_as_running(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    server.token = "sk-right"
    _use_cli(monkeypatch)
    _stub_run(monkeypatch)
    assert await service.start_server() == {"status": "running"}


async def test_start_server_reports_when_the_server_never_answers(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    server.connect_error = httpx.ConnectError("refused")
    _use_cli(monkeypatch)
    _stub_run(monkeypatch)
    monkeypatch.setattr(service_module, "_SERVER_READY_SECONDS", 0)

    with pytest.raises(LMStudioSetupError) as raised:
        await service.start_server()
    assert raised.value.code == "lmstudio_unreachable"


async def test_download_already_done(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    assert await service.download_model(GEMMA) == {"status": "already_downloaded"}
    assert (await service.get_status())["download"] is None


async def test_download_progress_is_read_from_the_job(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = []
    server.download_response = {
        "job_id": "job-1",
        "status": "downloading",
        "total_size_bytes": 6_300_000_000,
    }
    server.download_jobs["job-1"] = {
        "job_id": "job-1",
        "status": "downloading",
        "downloaded_bytes": 2_600_000_000,
        "total_size_bytes": 6_300_000_000,
    }
    assert await service.download_model(GEMMA) == {"status": "downloading"}

    status = await service.get_status()
    assert status["download"] == {
        "model": GEMMA,
        "status": "downloading",
        "downloaded_bytes": 2_600_000_000,
        "total_size_bytes": 6_300_000_000,
    }

    server.download_jobs["job-1"]["status"] = "completed"
    server.download_jobs["job-1"]["downloaded_bytes"] = 6_300_000_000
    server.models = [native_model()]
    status = await service.get_status()
    assert status["download"]["status"] == "completed"
    assert [model["id"] for model in status["models"]] == [GEMMA]

    # 済んだジョブは、もう問い合わせない
    before = len(server.requests)
    await service.get_status()
    assert [request.url.path for request in server.requests[before:]] == [
        "/api/v1/models"
    ]


async def test_download_job_lost_after_restart(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.download_response = {"job_id": "job-gone", "status": "downloading"}
    await service.download_model(GEMMA)
    assert (await service.get_status())["download"] is None


async def test_download_of_another_destination_is_not_shown(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.download_response = {"job_id": "job-1", "status": "downloading"}
    server.download_jobs["job-1"] = {"status": "downloading", "downloaded_bytes": 1}
    await service.download_model(GEMMA)

    config.set_lmstudio_config(mode="remote", base_url=_REMOTE_URL)
    assert (await service.get_status())["download"] is None


async def test_load_keeps_a_single_instance_with_enough_context(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    result = await service.load_model(GEMMA)

    assert result == {
        "status": "already_loaded",
        "context_length": 16384,
        "reduced": False,
    }
    assert "POST /api/v1/models/load" not in server.paths()
    assert "POST /api/v1/models/unload" not in server.paths()


async def test_load_replaces_a_small_context_instance(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    # LM Studio の画面から読み込むと 8192 になる
    server.models = [native_model(contexts=(8192,))]
    result = await service.load_model(GEMMA)

    assert result == {"status": "loaded", "context_length": 16384, "reduced": False}
    assert server.paths()[1:] == [
        "POST /api/v1/models/unload",
        "POST /api/v1/models/load",
    ]
    instances = server.models[0]["loaded_instances"]
    assert [item["config"]["context_length"] for item in instances] == [16384]


async def test_load_collapses_duplicate_instances(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = [native_model(contexts=(16384, 16384))]
    await service.load_model(GEMMA)

    assert server.bodies("/api/v1/models/unload") == [
        {"instance_id": GEMMA},
        {"instance_id": f"{GEMMA}:2"},
    ]
    assert len(server.models[0]["loaded_instances"]) == 1


async def test_load_falls_back_to_a_shorter_context(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = [native_model()]
    server.load_statuses = [500]
    result = await service.load_model(GEMMA)

    assert result == {"status": "loaded", "context_length": 8192, "reduced": True}
    assert [
        body["context_length"] for body in server.bodies("/api/v1/models/load")
    ] == [
        16384,
        8192,
    ]


async def test_load_reports_failure_when_every_length_fails(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = [native_model()]
    server.load_statuses = [500, 500]
    with pytest.raises(LMStudioSetupError) as raised:
        await service.load_model(GEMMA)
    assert raised.value.code == "lmstudio_error"


async def test_load_respects_the_model_maximum(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = [native_model(max_context_length=4096)]
    result = await service.load_model(GEMMA)

    assert result == {"status": "loaded", "context_length": 4096, "reduced": True}
    assert server.bodies("/api/v1/models/load") == [
        {"model": GEMMA, "context_length": 4096}
    ]


async def test_load_needs_a_downloaded_model(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.models = []
    with pytest.raises(LMStudioSetupError) as raised:
        await service.load_model(GEMMA)
    assert raised.value.code == "lmstudio_model_not_downloaded"


async def test_load_is_skipped_without_the_native_api(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.native = False
    result = await service.load_model(GEMMA)
    assert result["status"] == "skipped"


async def test_test_generation_answers_with_the_model(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    result = await service.test_generation(GEMMA)
    assert result["status"] == "ok"
    assert result["model"] == GEMMA
    assert server.bodies("/v1/chat/completions")[0]["model"] == GEMMA


async def test_test_generation_refuses_a_model_the_server_does_not_have(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    # LM Studio は知らないモデル名でも読み込み済みのモデルで答えるため、先に断る
    with pytest.raises(LMStudioSetupError) as raised:
        await service.test_generation("someone/another-model")
    assert raised.value.code == "lmstudio_model_not_downloaded"
    assert "POST /v1/chat/completions" not in server.paths()


async def test_test_generation_reports_empty_answers(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    server.chat_content = ""
    with pytest.raises(LMStudioSetupError) as raised:
        await service.test_generation(GEMMA)
    assert raised.value.code == "lmstudio_empty_response"


async def test_status_for_this_pc(
    server: FakeLMStudio, service: LMStudioService, monkeypatch
) -> None:
    _use_cli(monkeypatch)
    status = await service.get_status()

    assert status["mode"] == "local"
    assert status["cli_found"] is True
    assert status["server"] == "ok"
    assert status["manageable"] is True
    # おすすめは定数のモデル(サーバーに入っているかどうかとは別に返す)
    assert status["recommended_model"] == LMSTUDIO_RECOMMENDED_MODEL
    assert status["models"] == [
        {
            "id": GEMMA,
            "display_name": "gemma-4-e4b",
            "loaded": True,
            "context_length": 16384,
            "max_context_length": 131072,
            "size_bytes": 6_300_000_000,
        }
    ]
    # モデルを保存するまでは「利用できます」にしない
    assert status["model"] == ""
    assert status["ready"] is False

    config.set_lmstudio_config(mode="local", model=GEMMA)
    assert (await service.get_status())["ready"] is True


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        ("refused", "unreachable"),
        ("timeout", "timeout"),
        ("auth", "unauthorized"),
        ("garbage", "error"),
    ],
)
async def test_status_reports_the_server_state(
    server: FakeLMStudio, service: LMStudioService, setup: str, expected: str
) -> None:
    config.set_lmstudio_config(
        mode="remote", base_url=_REMOTE_URL, model=GEMMA, api_key=_TOKEN
    )
    if setup == "refused":
        server.connect_error = httpx.ConnectError("refused")
    elif setup == "timeout":
        server.connect_error = httpx.ReadTimeout("slow")
    elif setup == "auth":
        server.token = "sk-right"
    else:
        server.raw_body = b"<html>"

    status = await service.get_status()

    assert status["server"] == expected
    assert status["ready"] is False
    assert status["models"] == []
    # 別の PC では CLI を探さない
    assert status["cli_found"] is None
    assert status["api_key_source"] == "settings"
    # トークンそのものは返さない
    assert _TOKEN not in str(status)


async def test_status_tells_whether_models_can_be_managed(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    # 入れたばかりでモデルが 1 つも無くても、独自の API があればダウンロードできる
    server.models = []
    status = await service.get_status()
    assert (status["server"], status["models"], status["manageable"]) == (
        "ok",
        [],
        True,
    )

    server.models = [native_model()]
    server.native = False
    status = await service.get_status()
    assert status["manageable"] is False
    assert [model["id"] for model in status["models"]] == [GEMMA]


async def test_status_without_url(
    server: FakeLMStudio, service: LMStudioService
) -> None:
    config.set_lmstudio_config(mode="remote")
    status = await service.get_status()
    assert status["server"] == "not_configured"
    assert status["base_url"] == ""
    assert server.requests == []


@pytest.fixture
def api(monkeypatch) -> tuple[TestClient, StubSettingsService, FakeLMStudio]:
    config.set_lmstudio_config(mode="local")
    server = FakeLMStudio().install(monkeypatch)
    saved = StubSettingsService({})
    monkeypatch.setattr(router_module, "settings_service", saved)
    monkeypatch.setattr(router_module, "lmstudio_service", LMStudioService())
    app = FastAPI()
    app.include_router(router_module.router, prefix="/api")
    return TestClient(app), saved, server


def test_api_test_saves_the_model_only_on_success(api) -> None:
    client, saved, server = api

    server.chat_content = ""
    failed = client.post("/api/lmstudio/test", json={"model": GEMMA})
    assert failed.status_code == 400
    assert failed.json()["detail"]["code"] == "lmstudio_empty_response"
    assert saved.state == {}

    server.chat_content = "OK"
    done = client.post("/api/lmstudio/test", json={"model": GEMMA})
    assert done.status_code == 200
    assert done.json()["status"] == "ok"
    assert saved.state == {"lmstudio_model": GEMMA}


def test_api_errors_carry_a_code(api) -> None:
    client, _saved, server = api
    server.models = []

    response = client.post("/api/lmstudio/load-model", json={"model": GEMMA})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "lmstudio_model_not_downloaded"

    config.set_lmstudio_config(mode="remote", base_url=_REMOTE_URL)
    response = client.post("/api/lmstudio/start-server")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "lmstudio_not_local"

    assert client.post("/api/lmstudio/test", json={"model": ""}).status_code == 422


def test_api_status_and_download(api) -> None:
    client, _saved, _server = api

    status = client.get("/api/lmstudio/status")
    assert status.status_code == 200
    assert status.json()["server"] == "ok"

    response = client.post("/api/lmstudio/download-model", json={"model": GEMMA})
    assert response.json() == {"status": "already_downloaded"}
