"""淘宝开放平台适配器（官方 API 优先）。"""

import hashlib
import time

from .. import config
from .base import IntegrationNotConfigured, ListingAdapter
from .http import create_client

API_URL = "https://eco.taobao.com/router/rest"


def _sign(params: dict, secret: str) -> str:
    text = secret + "".join(f"{k}{params[k]}" for k in sorted(params)) + secret
    return hashlib.md5(text.encode("utf-8")).hexdigest().upper()


class TaobaoAdapter(ListingAdapter):
    platform = "淘宝"

    def __init__(self, client=None):
        self.client = client

    def health_check(self) -> dict:
        return {
            "platform": self.platform,
            "configured": config.taobao_configured(),
            "mode": "official_api" if config.taobao_configured() else "unconfigured",
        }

    def fetch_listings(self, keyword: str, limit: int = 50) -> list[dict]:
        if not config.taobao_configured():
            raise IntegrationNotConfigured("淘宝开放平台凭证未配置")
        params = {
            "method": "taobao.items.search",
            "app_key": config.TAOBAO_APP_KEY,
            "timestamp": str(int(time.time())),
            "format": "json",
            "v": "2.0",
            "q": keyword,
            "page_no": "1",
            "page_size": str(min(limit, config.CRAWL_MAX_ITEMS)),
        }
        params["sign"] = _sign(params, config.TAOBAO_APP_SECRET)
        client = self.client or create_client()
        own_client = self.client is None
        try:
            response = client.get(API_URL, params=params)
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items_search_response", {}).get("items", {}).get("item", []) or []
            return items[:limit]
        finally:
            if own_client:
                client.close()

    def normalize(self, raw: dict) -> dict:
        return {
            "platform": self.platform,
            "item_id": str(raw.get("num_iid") or raw.get("item_id") or ""),
            "title": raw.get("title") or "",
            "price": float(raw.get("price") or 0),
            "list_price": float(raw.get("origin_price") or 0) or None,
            "sales_est": int(raw.get("sold_quantity") or raw.get("sales_est") or 0),
            "rating": float(raw.get("rating") or 0),
            "reviews": int(raw.get("comment_count") or raw.get("reviews") or 0),
            "shop": raw.get("nick") or raw.get("shop") or "",
            "brand": raw.get("brand") or "",
            "category": raw.get("category") or "服饰",
            "color": raw.get("color") or "",
            "size": raw.get("size") or "",
            "material": raw.get("material") or "",
            "season": raw.get("season") or "",
            "url": raw.get("detail_url") or raw.get("url") or "",
            "data_source": "official",
            "confidence": 0.95,
            "captured_at": str(int(time.time())),
        }
