"""Step 4：服饰库存监控与预警测试。"""

from fastapi.testclient import TestClient

from backend.app import db
from backend.app.main import app
from backend.app.services.inventory import check_inventory, list_inventory, update_rules

client = TestClient(app)


def test_list_inventory_returns_apparel_skus():
    items = list_inventory()
    assert len(items) >= 6
    assert all("sku" in item and "size" in item and "color" in item for item in items)


def test_update_rules_persists():
    result = update_rules("F1001", 55, 8, 4, 25)
    assert result["sku"] == "F1001"
    rule = db.fetch_one("SELECT * FROM inventory_rules WHERE sku = ?", ("F1001",))
    assert rule["safety_stock"] == 55
    assert rule["cover_days_warning"] == 8


def test_inventory_check_computes_levels_and_alerts():
    result = check_inventory(auto_push=False, promotion_factor=1.0)
    assert result["checked"] >= 6
    by_sku = {row["sku"]: row for row in result["rows"]}
    assert by_sku["F1002"]["level"] in {"紧急", "预警"}
    assert by_sku["F1005"]["level"] == "积压"
    assert result["triggered"]


def test_inventory_api_endpoints():
    listing = client.get("/api/inventory", params={"size": "L"})
    assert listing.status_code == 200
    assert listing.json()["items"]

    rule = client.post("/api/inventory/rules", json={"sku": "F1003", "safety_stock": 50})
    assert rule.status_code == 200
    assert rule.json()["rule"]["safety_stock"] == 50

    check = client.post("/api/inventory/check", params={"auto_push": False, "promotion_factor": 1.3})
    assert check.status_code == 200
    assert check.json()["ok"] is True
    assert check.json()["check"]["checked"] >= 6
