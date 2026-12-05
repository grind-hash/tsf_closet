"""サロンのルーター: 開店の入力検査、応答モデル、エラーコードの写し。"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gateway.consts.salon import SALON_DIFFICULTY_INITIAL_CASH
from gateway.databases.models import User
from gateway.routes.salon_router import router
from gateway.services import salon_service as salon_module
from gateway.services.salon_rules import Customer
from gateway.services.session import DEFAULT_USER_ID


@pytest.fixture
def client(isolated_db, monkeypatch) -> TestClient:
    with isolated_db.sync_factory() as db:
        db.add(User(id=DEFAULT_USER_ID))
        db.commit()

    async def fake_pool(_db):
        return [Customer("template", "char1", "水瀬ユウヤ")]

    monkeypatch.setattr(salon_module, "_customer_pool", fake_pool)
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_create_run_with_difficulty(client: TestClient) -> None:
    response = client.post("/api/salon/runs", json={"name": "店", "difficulty": "hard"})

    assert response.status_code == 200
    body = response.json()
    assert body["difficulty"] == "hard"
    assert body["cash"] == body["initial_cash"] == SALON_DIFFICULTY_INITIAL_CASH["hard"]
    assert body["visits"][0]["customer"]["name"] == "水瀬ユウヤ"


def test_create_run_defaults_to_normal(client: TestClient) -> None:
    response = client.post("/api/salon/runs", json={"name": "店"})

    assert response.json()["difficulty"] == "normal"


def test_create_run_rejects_unknown_difficulty(client: TestClient) -> None:
    response = client.post(
        "/api/salon/runs", json={"name": "店", "difficulty": "nightmare"}
    )

    assert response.status_code == 422


def test_unknown_run_is_404_and_blank_name_is_400(client: TestClient) -> None:
    missing = client.get("/api/salon/runs/missing")
    blank = client.post("/api/salon/runs", json={"name": "  "})

    assert missing.status_code == 404
    assert missing.json()["detail"]["error"] == "salon_not_found"
    assert blank.status_code == 400
    assert blank.json()["detail"]["error"] == "empty_name"


def test_update_settings_toggles_sensitive(client: TestClient) -> None:
    run = client.post("/api/salon/runs", json={"name": "店"}).json()
    assert run["sensitive"] is False

    response = client.patch(
        f"/api/salon/runs/{run['id']}/settings", json={"sensitive": True}
    )

    assert response.status_code == 200
    assert response.json()["sensitive"] is True
    assert client.get(f"/api/salon/runs/{run['id']}").json()["sensitive"] is True
    missing = client.patch("/api/salon/runs/missing/settings", json={"sensitive": True})
    assert missing.status_code == 404


def test_create_run_can_start_with_sensitive_on(client: TestClient) -> None:
    on = client.post("/api/salon/runs", json={"name": "店", "sensitive": True})
    off = client.post("/api/salon/runs", json={"name": "店"})

    assert on.json()["sensitive"] is True
    # 指定しなければ OFF から始まる
    assert off.json()["sensitive"] is False


def test_request_endpoint_passes_the_stage_and_returns_the_next_one(
    client: TestClient, monkeypatch
) -> None:
    stages: list[str | None] = []

    async def fake_request_visit(run_id, visit_id, *, language, stage=None):
        stages.append(stage)
        raise salon_module.SalonError(
            "request_failed", "依頼を受け取れませんでした", next_stage="all_ages"
        )

    monkeypatch.setattr(salon_module.salon_service, "request_visit", fake_request_visit)

    failed = client.post(
        "/api/salon/runs/run-1/visits/visit-1/request", json={"stage": "self"}
    )

    assert stages == ["self"]
    assert failed.status_code == 400
    assert failed.json()["detail"] == {
        "error": "request_failed",
        "message": "依頼を受け取れませんでした",
        "next_stage": "all_ages",
    }
    # 知らない段階は受け付けない
    unknown = client.post(
        "/api/salon/runs/run-1/visits/visit-1/request", json={"stage": "anything"}
    )
    assert unknown.status_code == 422
    assert stages == ["self"]


def test_request_endpoint_needs_a_serving_visit(client: TestClient) -> None:
    run = client.post("/api/salon/runs", json={"name": "店"}).json()
    visit_id = run["visits"][0]["id"]

    response = client.post(
        f"/api/salon/runs/{run['id']}/visits/{visit_id}/request", json={}
    )

    assert response.status_code == 400
    # 段階の無い失敗には next_stage を付けない
    assert response.json()["detail"] == {
        "error": "not_serving",
        "message": "接客中のお客様ではありません",
    }
