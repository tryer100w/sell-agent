"""记忆系统：会话、运行历史（含失败）、工作记忆与长期记忆。"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app, raise_server_exceptions=False)


def headers(role: str = "goods") -> dict:
    token = client.post(
        "/api/v1/auth/login", json={"email": "ops@example.com", "password": "Ops@2026!"}
    ).json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Store-Id": "store_sgyc",
        "X-Role-Id": role,
    }


def test_session_crud_and_history():
    h = headers()
    session = client.post(
        "/api/v1/sessions", headers=h, json={"role_id": "goods", "title": "测试会话"}
    ).json()["session"]
    sid = session["id"]

    executed = client.post(
        "/api/v1/tasks/execute",
        headers=h,
        json={
            "session_id": sid,
            "role_id": "goods",
            "command": "检查库存",
            "task_id": "inventory-alert",
            "dry_run": True,
        },
    )
    assert executed.status_code == 200
    run_id = executed.json()["result"]["run_id"]

    runs = client.get(f"/api/v1/sessions/{sid}/runs", headers=h).json()["runs"]
    assert any(run["id"] == run_id and run["ok"] for run in runs)

    archived = client.post(f"/api/v1/sessions/{sid}/archive", headers=h)
    assert archived.json()["session"]["status"] == "archived"


def test_failed_run_is_persisted_with_error_code():
    h = headers()
    session = client.post(
        "/api/v1/sessions", headers=h, json={"role_id": "goods"}
    ).json()["session"]
    sid = session["id"]
    response = client.post(
        "/api/v1/tasks/execute",
        headers=h,
        json={"session_id": sid, "role_id": "goods", "command": "今天天气怎么样"},
    )
    assert response.status_code == 400
    runs = client.get(f"/api/v1/sessions/{sid}/runs", headers=h).json()["runs"]
    assert runs
    assert runs[0]["ok"] is False
    assert runs[0]["error_code"] == "TASK_UNRECOGNIZED"


def test_working_context_and_memory_items():
    h = headers()
    session = client.post(
        "/api/v1/sessions", headers=h, json={"role_id": "goods"}
    ).json()["session"]
    sid = session["id"]

    updated = client.put(
        f"/api/v1/sessions/{sid}/context",
        headers=h,
        json={"payload": {"sku_ids": ["F1001", "F1001"], "notes": "关注外套"}},
    )
    assert updated.json()["context"]["sku_ids"] == ["F1001"]
    assert updated.json()["context"]["notes"] == "关注外套"

    item = client.post(
        "/api/v1/memory-items",
        headers=h,
        json={"type": "preference", "key": "focus_sku", "value": {"sku": "F1001"}},
    ).json()["item"]
    assert client.get("/api/v1/memory-items", headers=h).status_code == 200
    assert client.delete(f"/api/v1/memory-items/{item['id']}", headers=h).status_code == 200
