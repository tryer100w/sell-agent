"""竞品分析与告警触发服务；我方价格优先读 store 内商品主数据。"""

from sqlalchemy import select

from .. import config
from ..db.models import CompetitorSnapshot, InventoryItem
from ..db.session import get_session
from ..fixtures import PRODUCTS
from .alert import create_alert


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def _as_dict(row) -> dict:
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def _latest_snapshots(store_id: str) -> list[dict]:
    with get_session() as session:
        rows = session.execute(
            select(CompetitorSnapshot)
            .where(CompetitorSnapshot.store_id == store_id)
            .order_by(CompetitorSnapshot.captured_at.desc())
        ).scalars().all()
        latest: dict[str, dict] = {}
        for row in rows:
            item = _as_dict(row)
            latest.setdefault(item["competitor_id"], item)
        return list(latest.values())


def evaluate_competitors(auto_push: bool = True, store_id: str | None = None) -> dict:
    store = _store_id(store_id)
    seed_products = {p["sku"]: p for p in PRODUCTS}
    our_skus = {item["our_sku"] for item in _latest_snapshots(store)}
    with get_session() as session:
        rows = session.execute(
            select(InventoryItem).where(
                InventoryItem.store_id == store,
                InventoryItem.sku.in_(our_skus) if our_skus else InventoryItem.sku == "__none__",
            )
        ).scalars().all()
    product_map = {row.sku: _as_dict(row) for row in rows}
    product_map.update({sku: value for sku, value in seed_products.items() if sku not in product_map})

    rows_result = []
    triggered = []
    for competitor in _latest_snapshots(store):
        ours = product_map.get(competitor["our_sku"], {})
        ours_price = float(ours.get("price") or 0)
        comp_price = float(competitor["price"] or 0)
        price_gap = round((ours_price - comp_price) / comp_price * 100, 1) if comp_price else 0
        sales_growth = round((competitor["sales_7d"] / max(competitor["sales_prev"] or 1, 1) - 1) * 100, 1)
        rating = float(competitor["rating"] or 0)

        rules = []
        if price_gap >= 5:
            severity = "紧急" if price_gap >= 10 else "预警"
            rules.append((f"price_{severity}", severity, "竞品价格低于我方", f"竞品价 ¥{comp_price:g}，低于我方 {price_gap}%"))
        if sales_growth >= 30:
            rules.append(("sales_growth", "机会", "竞品销量快速增长", f"7 日销量环比 +{sales_growth}%"))
        if rating >= 4.8 and price_gap > 0:
            rules.append(("high_rating", "机会", "高评分低价竞品", f"评分 {rating}，价格低 ¥{ours_price - comp_price:g}"))

        for rule_key, severity, title, detail in rules:
            payload = {
                "我方SKU": competitor["our_sku"],
                "我方价格": f"¥{ours_price:g}",
                "竞品": f"{competitor['brand']} {competitor['product']}",
                "竞品价格": f"¥{comp_price:g}",
                "价差": f"{price_gap}%",
                "销量变化": f"+{sales_growth}%",
                "评分": rating,
                "竞品链接": competitor["url"],
                "建议动作": "复核价格策略并补充差异化卖点",
            }
            result = create_alert(
                "competitor",
                severity,
                competitor["our_sku"],
                f"【服饰竞品预警】{competitor['product']} · {severity}",
                detail,
                payload,
                f"competitor:{competitor['competitor_id']}:{rule_key}",
                auto_push=auto_push,
                store_id=store,
            )
            triggered.append({"id": result["alert"]["id"], "title": title, "deduped": result["deduped"]})

        rows_result.append(
            {
                "competitor_id": competitor["competitor_id"],
                "brand": competitor["brand"],
                "product": competitor["product"],
                "price_gap": price_gap,
                "sales_growth": sales_growth,
                "rating": rating,
                "rules": [rule[0] for rule in rules],
            }
        )

    return {"evaluated": len(rows_result), "rows": rows_result, "triggered": triggered, "store_id": store}
