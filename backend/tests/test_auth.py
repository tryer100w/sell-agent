"""v3 认证测试。"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app, raise_server_exceptions=False)


def login(email: str = "ops@example.com", password: str = "Ops@2026!"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_login_returns_tokens_and_stores():
    response = login()
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["access_token"] and body["refresh_token"]
    assert {store["id"] for store in body["stores"]} >= {"store_sgyc", "store_sgyc_outlet"}
    assert body["user"]["email"] == "ops@example.com"


def test_login_rejects_bad_password():
    response = login(password="wrong-password")
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_CREDENTIALS"


def test_store_header_required():
    token = login().json()["access_token"]
    response = client.get("/api/v1/bootstrap", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 400
    assert response.json()["error_code"] == "STORE_REQUIRED"


def test_refresh_and_logout_revokes_token():
    first = login().json()
    refreshed = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    logout = client.post(
        "/api/v1/auth/logout", json={"refresh_token": first["refresh_token"]}
    )
    assert logout.status_code == 200
    reused = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )
    assert reused.status_code == 401
    assert reused.json()["error_code"] == "REFRESH_REVOKED"


def test_me_and_assume_role():
    token = login().json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["id"] == "u_ops"

    headers = {"Authorization": f"Bearer {token}", "X-Store-Id": "store_sgyc"}
    assumed = client.post(
        "/api/v1/auth/assume-role", headers=headers, json={"role_id": "goods"}
    )
    assert assumed.status_code == 200
    denied = client.post(
        "/api/v1/auth/assume-role", headers=headers, json={"role_id": "unknown"}
    )
    assert denied.status_code == 403
    assert denied.json()["error_code"] == "ROLE_NOT_ASSUMABLE"
