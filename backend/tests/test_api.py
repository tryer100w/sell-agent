"""Step 1：服饰岗位 REST API 测试。"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "ops-agent-api"
    assert "time" in body


def test_bootstrap_endpoint():
    response = client.get("/api/bootstrap")
    assert response.status_code == 200
    body = response.json()
    assert len(body["roles"]) == 5
    assert len(body["tasks"]) == 24
    assert body["meta"]["task_count"] == 24
    assert "selection" in body["kpis"]
    assert "growth" in body["permissions"]


def test_list_roles_endpoint():
    response = client.get("/api/roles")
    assert response.status_code == 200
    assert len(response.json()["roles"]) == 5


def test_permission_endpoint():
    response = client.get("/api/roles/goods/permissions")
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "商品运营"
    assert len(body["tasks"]) == 5
    assert "goods:write" in body["allowed"]


def test_permission_endpoint_with_unknown_role():
    response = client.get("/api/roles/unknown/permissions")
    assert response.status_code == 404
    assert response.json()["error_code"] == "ROLE_NOT_FOUND"


def test_tasks_endpoint_filters_by_role():
    response = client.get("/api/tasks", params={"role_id": "goods"})
    assert response.status_code == 200
    tasks = response.json()["tasks"]
    assert len(tasks) == 5
    assert all(task["role"] == "goods" for task in tasks)


def test_execute_task_success():
    response = client.post(
        "/api/tasks/execute",
        json={"role_id": "goods", "command": "监控库存，预测缺货风险"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["result"]["task_id"] == "inventory-alert"
    assert body["result"]["role_name"] == "商品运营"
    assert len(body["result"]["actions"]) >= 1


def test_execute_task_with_explicit_task_id():
    response = client.post(
        "/api/tasks/execute",
        json={
            "role_id": "growth",
            "command": "创建 2000 元预算的广告计划",
            "task_id": "campaign-create",
        },
    )
    assert response.status_code == 200
    assert response.json()["result"]["metrics"][0]["value"] == "¥2,000"


def test_execute_task_cross_role_denied():
    response = client.post(
        "/api/tasks/execute",
        json={"role_id": "content", "command": "生成周报"},
    )
    assert response.status_code == 403
    body = response.json()
    assert body["ok"] is False
    assert body["denied"] is True
    assert body["error_code"] == "TASK_FORBIDDEN"


def test_execute_task_with_invalid_role():
    response = client.post(
        "/api/tasks/execute",
        json={"role_id": "unknown", "command": "监控库存"},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_ROLE"


def test_execute_task_with_malformed_json():
    response = client.post(
        "/api/tasks/execute",
        content="{",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code in {400, 422}
    assert response.json()["ok"] is False
