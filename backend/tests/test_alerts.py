"""Step 3：竞品触发、去重与飞书推送测试。"""

import uuid

from backend.app import db
from backend.app.integrations.feishu import FeishuAdapter, build_card
from backend.app.services.alert import create_alert, list_alerts, push_alert
from backend.app.services.competitor import evaluate_competitors


def test_feishu_test_mode_returns_card_receipt():
    adapter = FeishuAdapter(test_mode=True)
    receipt = adapter.send_alert({
        "id": "ALT-TEST", "title": "【服饰竞品预警】测试款 · 紧急", "severity": "紧急",
        "payload": {"竞品价格": "¥199"}, "dedupe_key": "test:1", "created_at": "2026-12-11T20:30:00+08:00",
    })
    assert receipt["ok"] is True
    assert receipt["test_mode"] is True
    assert receipt["card"]["card"]["header"]["template"] == "red"


def test_build_card_includes_payload_fields():
    card = build_card({"title": "预警", "severity": "预警", "payload": {"SKU": "F1001"}, "dedupe_key": "k", "created_at": "t"})
    content = str(card["card"]["elements"])
    assert "SKU" in content
    assert "F1001" in content


def test_alert_dedupe_within_window():
    key = f"test:dedupe:{uuid.uuid4().hex[:8]}"
    first = create_alert("competitor", "预警", "F1001", "测试标题", "测试内容", {}, key, auto_push=False)
    second = create_alert("competitor", "预警", "F1001", "测试标题", "测试内容", {}, key, auto_push=False)
    assert first["deduped"] is False
    assert second["deduped"] is True
    assert second["alert"]["id"] == first["alert"]["id"]


def test_competitor_evaluation_creates_alert():
    db.init_db()
    competitor_id = f"CP-TEST-{uuid.uuid4().hex[:8]}"
    db.execute(
        """INSERT INTO competitor_snapshots
           (id, competitor_id, brand, product, platform, our_sku, price, price_prev, sales_7d, sales_prev, rating, url, captured_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (f"{competitor_id}:1", competitor_id, "测试品牌", "测试外套", "京东", "F1001", 199, 239, 1800, 1000, 4.9, "https://example.com", "2026-12-11T20:35:00+08:00"),
    )
    result = evaluate_competitors(auto_push=False)
    assert result["evaluated"] >= 1
    matching = [item for item in list_alerts() if item["dedupe_key"].startswith(f"competitor:{competitor_id}")]
    assert matching
    assert any(item["severity"] in {"紧急", "预警", "机会"} for item in matching)


def test_push_alert_with_test_adapter():
    created = create_alert(
        "inventory", "紧急", "F1002", "【库存预警】测试", "可售天数不足",
        {"可售天数": "1.2 天"}, f"test:push:{uuid.uuid4().hex[:8]}", auto_push=False,
    )
    receipt = push_alert(created["alert"]["id"], FeishuAdapter(test_mode=True))
    assert receipt["ok"] is True
    updated = db.fetch_one("SELECT status, push_status FROM alerts WHERE id = ?", (created["alert"]["id"],))
    assert updated["status"] == "pushed"
    assert updated["push_status"] == "success"
