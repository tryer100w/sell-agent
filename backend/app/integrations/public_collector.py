"""合规公开页面采集兜底：默认关闭，不绕过登录、验证码或反爬机制。"""

import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from bs4 import BeautifulSoup

from .. import config
from .base import ListingAdapter
from .http import create_client

SEARCH_URLS = {
    "京东": "https://search.jd.com/Search?keyword={keyword}",
    "淘宝": "https://s.taobao.com/search?q={keyword}",
}


class PublicCollector(ListingAdapter):
    def __init__(self, platform: str, client=None, enabled: bool | None = None, robots_checker=None, sleep=None):
        if platform not in SEARCH_URLS:
            raise ValueError(f"不支持的公开采集平台：{platform}")
        self.platform = platform
        self.client = client
        self.enabled = config.ENABLE_PUBLIC_CRAWL if enabled is None else enabled
        self.robots_checker = robots_checker or (lambda url: True)
        self.sleep = sleep or (lambda seconds: time.sleep(seconds))

    def health_check(self) -> dict:
        return {
            "platform": self.platform,
            "configured": self.enabled,
            "mode": "public_page" if self.enabled else "disabled",
            "rate_limit_seconds": config.CRAWL_RATE_LIMIT_SECONDS,
        }

    def fetch_listings(self, keyword: str, limit: int = 50) -> list[dict]:
        if not self.enabled:
            return []
        url = SEARCH_URLS[self.platform].format(keyword=quote(keyword))
        if not self.robots_checker(url):
            return []

        client = self.client or create_client()
        own_client = self.client is None
        try:
            self.sleep(config.CRAWL_RATE_LIMIT_SECONDS)
            response = client.get(url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "lxml")
            cards = soup.select(".gl-item, .item, [data-sku]")[: min(limit, config.CRAWL_MAX_ITEMS)]
            return [self._parse_card(card) for card in cards]
        finally:
            if own_client:
                client.close()

    def _parse_card(self, card) -> dict:
        def text(selector, default=""):
            node = card.select_one(selector)
            return node.get_text(strip=True) if node else default

        return {
            "item_id": card.get("data-sku") or card.get("data-id") or "",
            "title": text(".p-name, .title, h3"),
            "price": text(".p-price, .price", "0"),
            "sales_text": text(".p-commit, .sales, .deal-cnt"),
            "rating": text(".rating", "0"),
            "reviews": text(".comment, .reviews", "0"),
            "shop": text(".p-shop, .shop"),
            "url": card.select_one("a").get("href") if card.select_one("a") else "",
        }

    def normalize(self, raw: dict) -> dict:
        price_raw = str(raw.get("price") or "0").replace("¥", "").replace(",", "")
        try:
            price = float(price_raw)
        except ValueError:
            price = 0.0
        sales = str(raw.get("sales_text") or raw.get("sales_est") or "0")
        digits = "".join(ch for ch in sales if ch.isdigit()) or "0"
        return {
            "platform": self.platform,
            "item_id": str(raw.get("item_id") or ""),
            "title": raw.get("title") or "",
            "price": price,
            "list_price": None,
            "sales_est": int(digits),
            "rating": float(raw.get("rating") or 0),
            "reviews": int(str(raw.get("reviews") or "0").replace(",", "") or 0),
            "shop": raw.get("shop") or "",
            "brand": raw.get("brand") or "",
            "category": raw.get("category") or "服饰",
            "color": raw.get("color") or "",
            "size": raw.get("size") or "",
            "material": raw.get("material") or "",
            "season": raw.get("season") or "",
            "url": raw.get("url") or "",
            "data_source": "public",
            "confidence": 0.55,
            "captured_at": datetime.now(tz=timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        }
