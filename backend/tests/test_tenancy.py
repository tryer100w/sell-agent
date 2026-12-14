"""多店隔离：跨店会话、运行历史、业务数据互不可见。"""

from fastapi.testclient import TestClient

from backend.app.db import fetch_all, seed_once
from backend.app.main import app
from backend.app.services.alert import list_alerts
from backend.app.services.catalog import list_listings

client = TestClient(app, raise_server_exceptions=False)


def token() -> str:
    return client.post(
        "/api/v1/auth/login", json={"email": "ops@example.com", "password": "Ops@2026!"}
    ).json()["access_token"]


def test_store_scoped_data():
    a = list_listings(store_id="store_sgyc")
    b = list_listings(store_id="store_sgyc_outlet")
    assert a and b
    assert not ({item["id"] for item in a} & {item["id"] for item in b})


def test_cross_store_session_not_visible():
    tok = token()
    h_a = {"Authorization": f"Bearer {tok}", "X-Store-Id": "store_sgyc", "X-Role-Id": "goods"}
    h_b = {"Authorization": f"Bearer {tok}", "X-Store-Id": "store_sgyc_outlet", "X-Role-Id": "goods"}
    created = client.post("/api/v1/sessions", headers=h_a, json={"role_id": "goods"}).json()["session"]
    assert client.get(f"/api/v1/sessions/{created['id']}", headers=h_a).status_code == 200
    assert client.get(f"/api/v1/sessions/{created['id']}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/sessions/{created['id']}/runs", headers=h_b).status_code == 404


def test_membership_revoked_store_denied():
    tok = client.post(
        "/api/v1/auth/login", json={"email": "content@example.com", "password": "Ops@2026!"}
    ).json()["access_token"]
    response = client.get(
        "/api/v1/bootstrap",
        headers={"Authorization": f"Bearer {tok}", "X-Store-Id": "store_sgyc_outlet"},
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "STORE_FORBIDDEN"


def test_alerts_are_store_scoped():
    a = list_alerts(limit=200, store_id="store_sgyc")
    b = list_alerts(limit=200, store_id="store_sgyc_outlet")
    assert not ({item["id"] for item in a} & {item["id"] for item in b})


def test_seed_is_idempotent_without_overwriting():
    before = len(fetch_all("SELECT id FROM market_listings"))
    seed_once()
    seed_once()
    assert len(fetch_all("SELECT id FROM market_listings")) == before
