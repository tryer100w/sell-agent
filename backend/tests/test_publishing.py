"""Step 5：小红书内容生成、审核与发布测试。"""

from fastapi.testclient import TestClient

from backend.app import config
from backend.app.integrations.xiaohongshu import XiaohongshuAdapter
from backend.app.main import app
from backend.app.services.content import approve_draft, check_compliance, create_draft
from backend.app.services.publisher import get_job, submit_publish

client = TestClient(app)


def test_compliance_detects_banned_words():
    result = check_compliance("最好的防风外套", "绝对显高")
    assert result["passed"] is False
    assert "最" in result["issues"]
    assert "绝对" in result["issues"]


def test_create_draft_requires_approval(monkeypatch):
    monkeypatch.setattr(config, "CONTENT_REQUIRE_APPROVAL", True)
    draft = create_draft("F1001", "xiaohongshu", "通勤")
    assert draft["sku"] == "F1001"
    assert draft["status"] == "pending_review"
    assert draft["compliance"]["passed"] is True
    assert draft["topics"]


def test_publish_without_approval_stays_pending(monkeypatch):
    monkeypatch.setattr(config, "CONTENT_REQUIRE_APPROVAL", True)
    draft = create_draft("F1003", "xiaohongshu", "显高")
    result = submit_publish(draft["id"], adapter=XiaohongshuAdapter(test_mode=True))
    assert result["published"] is False
    assert result["status"] == "pending_review"


def test_publish_with_test_adapter_after_approval(monkeypatch):
    monkeypatch.setattr(config, "CONTENT_REQUIRE_APPROVAL", True)
    draft = create_draft("F1004", "xiaohongshu", "通勤")
    approve_draft(draft["id"])
    result = submit_publish(draft["id"], adapter=XiaohongshuAdapter(test_mode=True))
    assert result["published"] is True
    assert result["receipt"]["test_mode"] is True
    job = get_job(result["job_id"])
    assert job["status"] == "published"
    assert job["platform_note_id"].startswith("XHS-TEST")


def test_xhs_adapter_health_check():
    adapter = XiaohongshuAdapter(test_mode=True)
    health = adapter.health_check()
    assert health["platform"] == "xiaohongshu"
    assert health["mode"] == "test"


def test_content_api_flow(monkeypatch):
    monkeypatch.setattr(config, "CONTENT_REQUIRE_APPROVAL", True)
    monkeypatch.setattr(config, "XHS_TEST_MODE", True)

    created = client.post("/api/content/drafts", json={"sku": "F1005", "style": "复古"})
    assert created.status_code == 200
    draft_id = created.json()["draft"]["id"]

    approved = client.post(f"/api/content/drafts/{draft_id}/approve")
    assert approved.status_code == 200

    published = client.post("/api/content/publish", json={"draft_id": draft_id, "platform": "xiaohongshu"})
    assert published.status_code == 200
    assert published.json()["status"] == "published"

    job_id = published.json()["job_id"]
    job = client.get(f"/api/content/jobs/{job_id}")
    assert job.status_code == 200
    assert job.json()["job"]["status"] == "published"

    platforms = client.get("/api/content/platforms")
    assert platforms.status_code == 200
    names = [p["id"] for p in platforms.json()["platforms"]]
    assert "xiaohongshu" in names
    assert "douyin" in names
