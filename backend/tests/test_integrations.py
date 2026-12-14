"""Step 2：外部平台适配器与选品服务测试。"""

import httpx
import pytest

from backend.app import config
from backend.app.integrations.jd import JDAdapter
from backend.app.integrations.public_collector import PublicCollector
from backend.app.integrations.taobao import TaobaoAdapter
from backend.app.integrations.base import IntegrationNotConfigured
from backend.app.services import catalog


def test_jd_requires_credentials(monkeypatch):
    monkeypatch.setattr(config, "JD_APP_KEY", "")
    monkeypatch.setattr(config, "JD_APP_SECRET", "")
    with pytest.raises(IntegrationNotConfigured):
        JDAdapter().fetch_listings("外套", 10)


def test_jd_normalize_official_fields():
    item = JDAdapter().normalize({
        "ware_id": "JD999", "name": "防风外套", "jd_price": 299, "market_price": 399,
        "sales_count": 1200, "rating": 4.7, "comment_count": 880,
        "shop_name": "栖风旗舰店", "category_name": "外套", "color": "米白", "size": "M",
    })
    assert item["platform"] == "京东"
    assert item["item_id"] == "JD999"
    assert item["price"] == 299
    assert item["data_source"] == "official"
    assert item["confidence"] == 0.95


def test_taobao_normalize_official_fields():
    item = TaobaoAdapter().normalize({
        "num_iid": "TB999", "title": "阔腿裤", "price": 239, "origin_price": 329,
        "sold_quantity": 800, "rating": 4.8, "nick": "初白女装",
    })
    assert item["platform"] == "淘宝"
    assert item["item_id"] == "TB999"
    assert item["sales_est"] == 800
    assert item["data_source"] == "official"


def test_public_collector_disabled_by_default():
    collector = PublicCollector("京东", enabled=False)
    assert collector.fetch_listings("外套", 10) == []
    assert collector.health_check()["mode"] == "disabled"


def test_public_collector_respects_robots_and_rate_limit():
    calls = []
    sleeps = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, text="<html><div class='gl-item' data-sku='X1'><div class='p-name'>外套</div><div class='p-price'>¥299</div><div class='p-commit'>月销2000+</div></div></html>")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    collector = PublicCollector(
        "京东",
        client=client,
        enabled=True,
        robots_checker=lambda url: True,
        sleep=lambda seconds: sleeps.append(seconds),
    )
    raw = collector.fetch_listings("外套", 10)
    assert len(raw) == 1
    assert sleeps == [config.CRAWL_RATE_LIMIT_SECONDS]
    normalized = collector.normalize(raw[0])
    assert normalized["data_source"] == "public"
    assert normalized["sales_est"] == 2000


def test_public_collector_skips_when_robots_disallow():
    collector = PublicCollector("京东", enabled=True, robots_checker=lambda url: False, sleep=lambda s: None)
    assert collector.fetch_listings("外套", 10) == []


def test_sync_market_data_uses_seed_without_credentials(monkeypatch):
    monkeypatch.setattr(config, "JD_APP_KEY", "")
    monkeypatch.setattr(config, "JD_APP_SECRET", "")
    monkeypatch.setattr(config, "ENABLE_PUBLIC_CRAWL", False)
    result = catalog.sync_market_data("京东", "服饰", 10)
    assert result["source"] == "seed"
    assert result["records"] > 0
    assert result["run_id"].startswith("SYNC-")


def test_build_candidates_returns_ranked_list():
    candidates = catalog.build_candidates()
    assert candidates
    assert all(item["score"] > 0 for item in candidates)
    assert candidates[0]["score"] >= candidates[-1]["score"]
