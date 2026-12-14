"""京东开放平台适配器（官方 API 优先）。"""

import hashlib
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from .. import config
from .base import IntegrationNotConfigured, ListingAdapter
from .http import create_client

API_URL = "https://api.jd.com/routerjson"


def _sign(params: dict, secret: str) -> str:
    text = secret + "".join(f"{k}{params[k]}" for k in sorted(params)) + secret
    return hashlib.md5(text.encode("utf-8")).hexdigest().upper()


def now_str() -> str:
    return (datetime.now(tz=timezone(timedelta(hours=8)))).strftime("%Y-%m-%d %H:%M:%S")


class JDAdapter(ListingAdapter):
    platform = "京东"

    def __init__(self, client=None):
        self.client = client

    def health_check(self) -> dict:
        return {
            "platform": self.platform,
            "configured": config.jd_configured(),
            "mode": "official_api" if config.jd_configured() else "unconfigured",
        }

    def fetch_listings(self, keyword: str, limit: int = 50) -> list[dict]:
        if not config.jd_configured():
            raise IntegrationNotConfigured("京东开放平台凭证未配置")
        params = {
            "method": "jd.ware.search",
            "app_key": config.JD_APP_KEY,
            "timestamp": now_str(),
            "format": "json",
            "v": "2.0",
            "keyword": keyword,
            "page_size": str(min(limit, config.CRAWL_MAX_ITEMS)),
            "page": "1",
        }
        params["sign"] = _sign(params, config.JD_APP_SECRET)
        client = self.client or create_client()
        own_client = self.client is None
        try:
            response = client.get(API_URL, params=params)
            response.raise_for_status()
            payload = response.json()
            items = payload.get("jd_ware_search_response", {}).get("ware_list", []) or []
            return items[:limit]
        finally:
            if own_client:
                client.close()

    def normalize(self, raw: dict) -> dict:
        return {
            "platform": self.platform,
            "item_id": str(raw.get("ware_id") or raw.get("sku_id") or ""),
            "title": raw.get("name") or raw.get("title") or "",
            "price": float(raw.get("jd_price") or raw.get("price") or 0),
            "list_price": float(raw.get("market_price") or raw.get("list_price") or 0) or None,
            "sales_est": int(raw.get("sales_count") or raw.get("sales_est") or 0),
            "rating": float(raw.get("rating") or 0),
            "reviews": int(raw.get("comment_count") or raw.get("reviews") or 0),
            "shop": raw.get("shop_name") or "",
            "brand": raw.get("brand_name") or "",
            "category": raw.get("category_name") or "服饰",
            "color": raw.get("color") or "",
            "size": raw.get("size") or "",
            "material": raw.get("material") or "",
            "season": raw.get("season") or "",
            "url": raw.get("ware_url") or raw.get("url") or "",
            "data_source": "official",
            "confidence": 0.95,
            "captured_at": now_str(),
        }
