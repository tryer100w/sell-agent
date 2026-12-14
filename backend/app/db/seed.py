"""幂等种子：仅空库或显式开启时灌入演示数据，绝不覆盖运营数据。"""

import json
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .. import config
from ..auth.passwords import hash_password
from ..fixtures import COMPETITORS, MARKET_SEEDS, PRODUCTS
from .models import (
    CompetitorSnapshot,
    InventoryItem,
    InventoryRule,
    MarketListing,
    Membership,
    Store,
    Tenant,
    User,
)
from .session import SessionLocal, now_iso

DEMO_TENANT = "tenant_demo"
DEMO_STORES = [
    {
        "id": "store_sgyc",
        "name": "拾光衣橱旗舰店",
        "platform": "天猫 / 淘宝 / 抖音小店",
        "category": "女装 / 轻户外服饰",
        "period": "2026-12-05 ~ 2026-12-11",
        "owner": "服饰运营组",
    },
    {
        "id": "store_sgyc_outlet",
        "name": "拾光衣橱奥莱店",
        "platform": "淘宝",
        "category": "女装 / 折扣专区",
        "period": "2026-12-05 ~ 2026-12-11",
        "owner": "奥莱运营组",
    },
]
DEMO_USERS = [
    {
        "id": "u_ops",
        "email": "ops@example.com",
        "display_name": "阿欢",
        "memberships": {
            "store_sgyc": ["selection", "goods", "service", "growth"],
            "store_sgyc_outlet": ["goods", "service"],
        },
    },
    {
        "id": "u_content",
        "email": "content@example.com",
        "display_name": "小棠",
        "memberships": {
            "store_sgyc": ["content", "selection"],
        },
    },
]
SYSTEM_ROLES = ["content", "goods", "growth", "selection", "service"]


def _exists(session, model, **filters) -> bool:
    statement = select(model.id).filter_by(**filters).limit(1)
    return session.execute(statement).first() is not None


def seed_once(force: bool = False) -> None:
    """空库自动灌入；已有数据仅在 force=True 时补齐缺失记录。"""
    with SessionLocal() as session:
        has_tenant = session.execute(select(Tenant.id).limit(1)).first() is not None
        if has_tenant and not (force or config.OPS_SEED):
            session.close()
            return

        stamp = now_iso()
        if not has_tenant:
            session.add(Tenant(id=DEMO_TENANT, name="拾光衣橱", status="active", created_at=stamp))

        for store in DEMO_STORES:
            if not _exists(session, Store, id=store["id"]):
                session.add(Store(**store, tenant_id=DEMO_TENANT, status="active", created_at=stamp))

        password = os.getenv("OPS_DEMO_PASSWORD", "Ops@2026!")
        password_hash = hash_password(password)
        for user in DEMO_USERS:
            if not _exists(session, User, id=user["id"]):
                session.add(
                    User(
                        id=user["id"],
                        email=user["email"],
                        display_name=user["display_name"],
                        password_hash=password_hash,
                        status="active",
                        created_at=stamp,
                    )
                )
            for store_id, roles in user["memberships"].items():
                membership_id = f"mb_{user['id']}_{store_id}"
                if not _exists(session, Membership, id=membership_id):
                    session.add(
                        Membership(
                            id=membership_id,
                            user_id=user["id"],
                            store_id=store_id,
                            role_ids=json.dumps(roles),
                            status="active",
                            created_at=stamp,
                        )
                    )

        for store in DEMO_STORES:
            _seed_store_data(session, store["id"], stamp, force or config.OPS_SEED)
        session.commit()


def _seed_store_data(session, store_id: str, stamp: str, force: bool) -> None:
    for item in MARKET_SEEDS:
        item_id = item["item_id"]
        row_id = f"{store_id}:{item['platform']}:{item_id}"
        if force and _exists(session, MarketListing, id=row_id):
            continue
        if not force and _exists(session, MarketListing, id=row_id):
            continue
        session.add(
            MarketListing(
                id=row_id,
                store_id=store_id,
                platform=item["platform"],
                item_id=item_id,
                title=item["title"],
                price=item["price"],
                list_price=item.get("list_price"),
                sales_est=item.get("sales_est", 0),
                rating=item.get("rating", 0),
                reviews=item.get("reviews", 0),
                shop=item.get("shop"),
                brand=item.get("brand"),
                category=item.get("category"),
                color=item.get("color"),
                size=item.get("size"),
                material=item.get("material"),
                season=item.get("season"),
                url=item.get("url"),
                data_source=item.get("data_source", "seed"),
                confidence=item.get("confidence", 0.6),
                captured_at=stamp,
            )
        )

    captured_date = datetime.now(tz=timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    for competitor in COMPETITORS:
        row_id = f"{store_id}:{competitor['id']}:{captured_date}"
        if _exists(session, CompetitorSnapshot, id=row_id):
            continue
        session.add(
            CompetitorSnapshot(
                id=row_id,
                store_id=store_id,
                competitor_id=competitor["id"],
                captured_date=captured_date,
                brand=competitor["brand"],
                product=competitor["product"],
                platform=competitor["platform"],
                our_sku=competitor["our_sku"],
                price=competitor["price"],
                price_prev=competitor.get("price_prev"),
                sales_7d=competitor["sales_7d"],
                sales_prev=competitor.get("sales_prev"),
                rating=competitor["rating"],
                url=competitor.get("url"),
                captured_at=stamp,
            )
        )

    for product in PRODUCTS:
        sku = product["sku"]
        item_id = f"{store_id}:{sku}"
        if not _exists(session, InventoryItem, id=item_id):
            session.add(
                InventoryItem(
                    id=item_id,
                    store_id=store_id,
                    sku=sku,
                    spu=product.get("spu"),
                    name=product["name"],
                    color=product.get("color"),
                    size=product.get("size"),
                    stock=product["stock"],
                    reserved=product.get("reserved", 0),
                    incoming=product.get("incoming", 0),
                    safety_stock=product.get("safety_stock", 30),
                    sales_7d=product["sales_7d"],
                    sales_30d=product.get("sales_30d", 0),
                    age_days=product.get("age_days", 0),
                    price=product.get("price", 0),
                    cost=product.get("cost", 0),
                    rating=product.get("rating", 0),
                    reviews=product.get("reviews", 0),
                    material=product.get("material"),
                    season=product.get("season"),
                    status=product.get("status", "on_sale"),
                    category=product.get("category"),
                    updated_at=stamp,
                )
            )
        rule_id = f"{store_id}:{sku}"
        if not _exists(session, InventoryRule, id=rule_id):
            session.add(
                InventoryRule(
                    id=rule_id,
                    store_id=store_id,
                    sku=sku,
                    safety_stock=product.get("safety_stock", 30),
                    cover_days_warning=7,
                    cover_days_critical=3,
                    size_break_rate=30,
                    updated_at=stamp,
                )
            )
