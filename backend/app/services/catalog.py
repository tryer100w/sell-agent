"""选品数据同步、标准化与候选评分服务（全部按 store_id 隔离）。"""

import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from sqlalchemy import select

from .. import config
from ..db.models import MarketListing, SelectionCandidate, SyncRun
from ..db.session import get_session, log_event, now_iso
from ..fixtures import MARKET_SEEDS
from ..integrations.jd import JDAdapter
from ..integrations.public_collector import PublicCollector
from ..integrations.taobao import TaobaoAdapter

SUPPORTED_PLATFORMS = ("京东", "淘宝")


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def _robots_checker(url: str) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        parser.read()
        return parser.can_fetch("*", url)
    except Exception:
        return False


def _official_adapter(platform: str):
    adapter = JDAdapter() if platform == "京东" else TaobaoAdapter() if platform == "淘宝" else None
    return adapter if adapter and adapter.health_check()["configured"] else None


def _upsert_listing(session, row: dict) -> None:
    existing = session.execute(
        select(MarketListing).where(
            MarketListing.store_id == row["store_id"],
            MarketListing.platform == row["platform"],
            MarketListing.item_id == row["item_id"],
        )
    ).scalar_one_or_none()
    if existing:
        for key, value in row.items():
            setattr(existing, key, value)
    else:
        session.add(MarketListing(**row))


def sync_market_data(
    platform: str = "京东",
    keyword: str = "服饰",
    limit: int = 50,
    store_id: str | None = None,
) -> dict:
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError("仅支持京东或淘宝数据源")
    store = _store_id(store_id)
    limit = max(1, min(limit, config.CRAWL_MAX_ITEMS))
    run_id = f"SYNC-{uuid.uuid4().hex[:10]}"
    started = now_iso()
    adapter = _official_adapter(platform)

    try:
        if adapter:
            items = [adapter.normalize(item) for item in adapter.fetch_listings(keyword, limit)]
            source = "official"
        elif config.ENABLE_PUBLIC_CRAWL:
            collector = PublicCollector(platform, robots_checker=_robots_checker)
            items = [collector.normalize(item) for item in collector.fetch_listings(keyword, limit)]
            source = "public"
        else:
            items = []
            for seed in MARKET_SEEDS:
                if seed["platform"] == platform and keyword not in {"服饰", ""} and keyword not in seed["title"]:
                    continue
                item = dict(seed)
                item["data_source"] = "seed"
                items.append(item)
            items = items[:limit]
            source = "seed"

        stamp = now_iso()
        with get_session() as session:
            for item in items:
                _upsert_listing(
                    session,
                    {
                        "id": f"{store}:{item['platform']}:{item['item_id']}",
                        "store_id": store,
                        "platform": item["platform"],
                        "item_id": item["item_id"],
                        "title": item["title"],
                        "price": item["price"],
                        "list_price": item.get("list_price"),
                        "sales_est": item.get("sales_est", 0),
                        "rating": item.get("rating", 0),
                        "reviews": item.get("reviews", 0),
                        "shop": item.get("shop"),
                        "brand": item.get("brand"),
                        "category": item.get("category"),
                        "color": item.get("color"),
                        "size": item.get("size"),
                        "material": item.get("material"),
                        "season": item.get("season"),
                        "url": item.get("url"),
                        "data_source": source,
                        "confidence": item.get("confidence", 0.6),
                        "captured_at": stamp,
                    },
                )
            session.add(
                SyncRun(
                    id=run_id,
                    store_id=store,
                    platform=platform,
                    keyword=keyword,
                    status="success",
                    records=len(items),
                    data_source=source,
                    started_at=started,
                    finished_at=stamp,
                )
            )
        log_event(
            "catalog",
            "sync",
            {"run_id": run_id, "platform": platform, "source": source, "records": len(items)},
            store_id=store,
        )
        return {
            "run_id": run_id,
            "store_id": store,
            "platform": platform,
            "keyword": keyword,
            "source": source,
            "records": len(items),
            "items": items,
        }
    except Exception as error:
        with get_session() as session:
            session.add(
                SyncRun(
                    id=run_id,
                    store_id=store,
                    platform=platform,
                    keyword=keyword,
                    status="failed",
                    records=0,
                    data_source="unknown",
                    started_at=started,
                    finished_at=now_iso(),
                    error=str(error),
                )
            )
        raise


def build_candidates(store_id: str | None = None) -> list[dict]:
    """重算候选池并写库；只读列表请用 list_candidates。"""
    store = _store_id(store_id)
    with get_session() as session:
        rows = session.execute(
            select(MarketListing)
            .where(MarketListing.store_id == store)
            .order_by(MarketListing.captured_at.desc(), MarketListing.sales_est.desc())
        ).scalars().all()
        latest: dict[str, dict] = {}
        for row in rows:
            item = {column.name: getattr(row, column.name) for column in row.__table__.columns}
            latest.setdefault(item["item_id"], item)

        candidates = []
        for item in latest.values():
            list_price = item.get("list_price") or item["price"]
            discount = 1 - item["price"] / list_price if list_price else 0
            score = round(min(100, item["sales_est"] / 300 + item["rating"] * 8 + discount * 60), 1)
            reasons = [f"估算销量{item['sales_est']}", f"评分{item['rating']}", f"折扣{round(discount * 100)}%"]
            candidate_id = f"{store}:SEL-{item['item_id']}"
            existing = session.get(SelectionCandidate, candidate_id)
            if existing:
                existing.score = score
                existing.reasons = " / ".join(reasons)
                existing.status = "待评估"
                existing.created_at = now_iso()
            else:
                session.add(
                    SelectionCandidate(
                        id=candidate_id,
                        store_id=store,
                        listing_id=f"{store}:{item['platform']}:{item['item_id']}",
                        sku=None,
                        score=score,
                        reasons=" / ".join(reasons),
                        status="待评估",
                        created_at=now_iso(),
                    )
                )
            candidates.append({"id": candidate_id, **item, "score": score, "reasons": reasons})
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates


def list_listings(
    platform: str | None = None,
    keyword: str | None = None,
    limit: int = 50,
    store_id: str | None = None,
) -> list[dict]:
    store = _store_id(store_id)
    statement = select(MarketListing).where(MarketListing.store_id == store)
    if platform:
        statement = statement.where(MarketListing.platform == platform)
    if keyword:
        statement = statement.where(MarketListing.title.like(f"%{keyword}%"))
    statement = statement.order_by(MarketListing.captured_at.desc()).limit(limit)
    with get_session() as session:
        rows = session.execute(statement).scalars().all()
        return [{column.name: getattr(row, column.name) for column in row.__table__.columns} for row in rows]


def list_candidates(limit: int = 50, store_id: str | None = None) -> list[dict]:
    store = _store_id(store_id)
    with get_session() as session:
        rows = session.execute(
            select(SelectionCandidate)
            .where(SelectionCandidate.store_id == store)
            .order_by(SelectionCandidate.score.desc())
            .limit(limit)
        ).scalars().all()
        return [
            {
                **{column.name: getattr(row, column.name) for column in row.__table__.columns},
                "reasons": (getattr(row, "reasons") or "").split(" / "),
            }
            for row in rows
        ]


__all__ = [
    "SUPPORTED_PLATFORMS",
    "build_candidates",
    "list_candidates",
    "list_listings",
    "sync_market_data",
]
