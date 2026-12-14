"""任务与 REST 共用能力矩阵：无能力返回 403 CAPABILITY_DENIED。"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app, raise_server_exceptions=False)


def headers_for(email: str, store: str = "store_sgyc", role: str | None = None) -> dict:
    token = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "Ops@2026!"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}", "X-Store-Id": store}
    if role:
        headers["X-Role-Id"] = role
    return headers


def test_rest_change_without_capability_denied():
    headers = headers_for("content@example.com", role="content")
    response = client.post("/api/v1/catalog/sync", headers=headers, json={"platform": "京东"})
    assert response.status_code == 403
    assert response.json()["error_code"] == "CAPABILITY_DENIED"


def test_publish_without_capability_denied():
    headers = headers_for("ops@example.com", role="goods")
    response = client.post("/api/v1/content/drafts", headers=headers, json={"sku": "F1001"})
    assert response.status_code == 403
    assert response.json()["error_code"] == "CAPABILITY_DENIED"


def test_task_without_capability_denied():
    headers = headers_for("content@example.com", role="content")
    response = client.post(
        "/api/v1/tasks/execute",
        headers=headers,
        json={"role_id": "content", "command": "同步京东淘宝选品数据", "task_id": "market-sync"},
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "CAPABILITY_DENIED"


def test_capable_task_succeeds():
    headers = headers_for("ops@example.com", role="goods")
    response = client.post(
        "/api/v1/tasks/execute",
        headers=headers,
        json={"role_id": "goods", "command": "检查库存断码风险", "task_id": "size-break-alert", "dry_run": True},
    )
    assert response.status_code == 200
    assert response.json()["result"]["task_id"] == "size-break-alert"
