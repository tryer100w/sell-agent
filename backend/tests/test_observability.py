"""可观测性：request_id、health、指标与审计事件。"""

from fastapi.testclient import TestClient

from backend.app.db import fetch_all
from backend.app.main import app
from backend.app.observability import metrics_snapshot

client = TestClient(app, raise_server_exceptions=False)


def token() -> str:
    return client.post(
        "/api/v1/auth/login", json={"email": "ops@example.com", "password": "Ops@2026!"}
    ).json()["access_token"]


def test_request_id_is_returned():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers.get("X-Request-Id")
    custom = client.get("/api/v1/health", headers={"X-Request-Id": "trace-123"})
    assert custom.headers["X-Request-Id"] == "trace-123"


def test_health_reports_database_and_adapters():
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["version"].startswith("3.")
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["feishu"]["mode"] in {"test", "webhook"}
    assert "redis" in body["checks"]


def test_metrics_and_audit_events():
    headers = {
        "Authorization": f"Bearer {token()}",
        "X-Store-Id": "store_sgyc",
        "X-Role-Id": "goods",
    }
    before = len(fetch_all("SELECT id FROM audit_events WHERE store_id = 'store_sgyc'"))
    response = client.post(
        "/api/v1/inventory/rules",
        headers=headers,
        json={"sku": "F1002", "safety_stock": 42},
    )
    assert response.status_code == 200
    after = fetch_all(
        "SELECT action FROM audit_events WHERE store_id = 'store_sgyc' ORDER BY created_at DESC"
    )
    assert len(after) >= before + 1
    assert after[0]["action"] == "rule_change"
    snapshot = metrics_snapshot()
    assert "counters" in snapshot and "durations" in snapshot
