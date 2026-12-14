"""Step 2：选品数据 API 测试。"""

from fastapi.testclient import TestClient

from backend.app import config
from backend.app.main import app

client = TestClient(app)


def test_catalog_sync_endpoint_uses_seed(monkeypatch):
    monkeypatch.setattr(config, "JD_APP_KEY", "")
    monkeypatch.setattr(config, "JD_APP_SECRET", "")
    monkeypatch.setattr(config, "ENABLE_PUBLIC_CRAWL", False)

    response = client.post("/api/catalog/sync", json={"platform": "京东", "keyword": "服饰", "limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["sync"]["source"] == "seed"
    assert body["sync"]["records"] <= 5


def test_catalog_sync_rejects_unknown_platform():
    response = client.post("/api/catalog/sync", json={"platform": "拼多多", "keyword": "服饰"})
    assert response.status_code == 422


def test_catalog_listings_endpoint():
    response = client.get("/api/catalog/listings", params={"platform": "京东", "limit": 10})
    assert response.status_code == 200
    listings = response.json()["listings"]
    assert listings
    assert all(item["platform"] == "京东" for item in listings)


def test_catalog_candidates_endpoint():
    response = client.get("/api/catalog/candidates", params={"limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["generated"] > 0
    assert len(body["candidates"]) <= 5


def test_feishu_status_endpoint():
    response = client.get("/api/integrations/feishu/status")
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] in {"test", "webhook"}
    assert "configured" in body


def test_competitor_evaluation_endpoint():
    response = client.post("/api/alerts/evaluate-competitors", params={"auto_push": False})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["evaluation"]["evaluated"] >= 1


def test_alerts_endpoint():
    response = client.get("/api/alerts", params={"limit": 5})
    assert response.status_code == 200
    assert isinstance(response.json()["alerts"], list)
