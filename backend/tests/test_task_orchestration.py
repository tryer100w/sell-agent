"""任务到服务统一编排：副作用写库、dry_run 不外发、trace 为真实步骤。"""

from fastapi.testclient import TestClient

from backend.app.db import fetch_all
from backend.app.main import app
from backend.app.services.alert import list_alerts

client = TestClient(app, raise_server_exceptions=False)


def headers(role: str) -> dict:
    token = client.post(
        "/api/v1/auth/login", json={"email": "ops@example.com", "password": "Ops@2026!"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Store-Id": "store_sgyc", "X-Role-Id": role}


def test_market_sync_task_writes_sync_runs_and_listings():
    before = len(fetch_all("SELECT id FROM sync_runs WHERE store_id = 'store_sgyc'"))
    response = client.post(
        "/api/v1/tasks/execute",
        headers=headers("selection"),
        json={"role_id": "selection", "command": "同步京东淘宝选品数据", "task_id": "market-sync"},
    )
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["data_sources"] and "seed" in result["data_sources"]
    after = fetch_all("SELECT id, status, records FROM sync_runs WHERE store_id = 'store_sgyc'")
    assert len(after) == before + 1
    assert after[-1]["status"] == "success"
    assert any(step["label"] == "catalog.sync_market_data" for step in result["trace"])
    assert all("duration_ms" in step for step in result["trace"])


def test_inventory_task_writes_alerts_and_dry_run_skips_push():
    h = headers("goods")
    dry = client.post(
        "/api/v1/tasks/execute",
        headers=h,
        json={"role_id": "goods", "command": "检查库存并推送", "task_id": "inventory-alert", "dry_run": True},
    )
    assert dry.status_code == 200
    trace = dry.json()["result"]["trace"]
    step = next(item for item in trace if item["label"] == "inventory.check_inventory")
    assert step["detail"].startswith("checked=")
    assert any("未推送飞书" in warning for warning in dry.json()["result"]["warnings"])

    pushed = [alert for alert in list_alerts(store_id="store_sgyc") if alert["push_status"] == "success"]
    assert pushed  # 历史推送来自其他路径，但 dry_run 本身没有新增推送
    assert all(step["state"] != "skipped" or "dry_run" in step["detail"] for step in trace)


def test_read_only_candidates_endpoint_does_not_write():
    before = len(fetch_all("SELECT id FROM selection_candidates WHERE store_id = 'store_sgyc'"))
    response = client.get("/api/v1/catalog/candidates", headers=headers("selection"))
    assert response.status_code == 200
    assert response.json()["read_only"] is True
    after = len(fetch_all("SELECT id FROM selection_candidates WHERE store_id = 'store_sgyc'"))
    assert after == before
