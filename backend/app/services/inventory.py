"""服饰库存监控、断码判断与告警服务（store 隔离，规则与检查同源）。"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .. import config
from ..db.models import InventoryItem, InventoryRule
from ..db.session import get_session, now_iso
from .alert import create_alert


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def _as_dict(row) -> dict:
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def list_inventory(
    limit: int = 100,
    sku: str | None = None,
    size: str | None = None,
    store_id: str | None = None,
) -> list[dict]:
    store = _store_id(store_id)
    statement = select(InventoryItem).where(InventoryItem.store_id == store)
    if sku:
        statement = statement.where(InventoryItem.sku == sku)
    if size:
        statement = statement.where(InventoryItem.size == size)
    statement = statement.order_by(InventoryItem.sku).limit(limit)
    with get_session() as session:
        return [_as_dict(row) for row in session.execute(statement).scalars().all()]


def update_rules(
    sku: str,
    safety_stock: int,
    cover_days_warning: float = 7,
    cover_days_critical: float = 3,
    size_break_rate: float = 30,
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    stamp = now_iso()
    with get_session() as session:
        rule_id = f"{store}:{sku}"
        rule = session.get(InventoryRule, rule_id)
        if rule:
            rule.safety_stock = safety_stock
            rule.cover_days_warning = cover_days_warning
            rule.cover_days_critical = cover_days_critical
            rule.size_break_rate = size_break_rate
            rule.updated_at = stamp
        else:
            session.add(
                InventoryRule(
                    id=rule_id,
                    store_id=store,
                    sku=sku,
                    safety_stock=safety_stock,
                    cover_days_warning=cover_days_warning,
                    cover_days_critical=cover_days_critical,
                    size_break_rate=size_break_rate,
                    updated_at=stamp,
                )
            )
    return {"sku": sku, "store_id": store, "safety_stock": safety_stock, "updated_at": stamp}


def check_inventory(
    auto_push: bool = True,
    promotion_factor: float = 1.0,
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    items = list_inventory(limit=500, store_id=store)
    with get_session() as session:
        rules = {
            row.sku: _as_dict(row)
            for row in session.execute(
                select(InventoryRule).where(InventoryRule.store_id == store)
            ).scalars().all()
        }

    groups: dict[tuple[str, str], list[dict]] = {}
    for item in items:
        groups.setdefault((item["spu"], item["color"]), []).append(item)

    computed = []
    triggered = []

    for item in items:
        rule = rules.get(item["sku"], {})
        safety = int(rule.get("safety_stock") or item["safety_stock"] or 30)
        warning_days = float(rule.get("cover_days_warning") or 7)
        critical_days = float(rule.get("cover_days_critical") or 3)
        break_threshold = float(rule.get("size_break_rate") or 30)
        available = int(item["stock"]) - int(item["reserved"])
        daily = max(item["sales_7d"] / 7 * promotion_factor, 0.01)
        cover = available / daily

        group = groups.get((item["spu"], item["color"]), [])
        below = sum(1 for row in group if row["stock"] - row["reserved"] < safety)
        break_rate = below / len(group) * 100 if group else 0

        level = "紧急" if cover < critical_days else "预警" if cover < warning_days else "健康"
        if item["age_days"] > 30 and cover > 30:
            level = "积压"
        if break_rate > break_threshold and level == "健康":
            level = "预警"

        suggest = (
            "暂不补货，考虑促销"
            if level == "积压"
            else f"建议补货 {max(30, int(daily * 14 - available))} 件"
            if level in {"紧急", "预警"}
            else "维持"
        )
        computed.append(
            {
                "sku": item["sku"],
                "spu": item["spu"],
                "name": item["name"],
                "color": item["color"],
                "size": item["size"],
                "available": available,
                "safety_stock": safety,
                "cover_days": round(cover, 1),
                "break_rate": round(break_rate, 1),
                "incoming": item["incoming"],
                "age_days": item["age_days"],
                "level": level,
                "suggest": suggest,
            }
        )

        rules_to_fire = []
        if cover < critical_days:
            rules_to_fire.append(("critical", "紧急", "可售天数低于紧急阈值", f"可售 {cover:.1f} 天，低于 {critical_days} 天"))
        elif cover < warning_days:
            rules_to_fire.append(("cover", "预警", "可售天数低于预警阈值", f"可售 {cover:.1f} 天，低于 {warning_days} 天"))
        if break_rate > break_threshold:
            rules_to_fire.append(("size_break", "预警", "尺码断码率过高", f"断码率 {break_rate:.1f}%，超过 {break_threshold}%"))
        if item["age_days"] > 30 and cover > 30:
            rules_to_fire.append(("overstock", "提示", "库龄积压", f"库龄 {item['age_days']} 天，可售 {cover:.1f} 天"))

        for rule_key, severity, title, detail in rules_to_fire:
            payload = {
                "SKU": item["sku"],
                "款式": item["name"],
                "规格": f"{item['color']}/{item['size']}",
                "可用库存": available,
                "安全库存": safety,
                "可售天数": f"{cover:.1f} 天",
                "断码率": f"{break_rate:.1f}%",
                "在途库存": item["incoming"],
                "建议动作": suggest,
            }
            result = create_alert(
                "inventory",
                severity,
                item["sku"],
                f"【库存预警】{item['name']} · {severity}",
                detail,
                payload,
                f"inventory:{item['sku']}:{rule_key}",
                auto_push=auto_push,
                store_id=store,
            )
            triggered.append(
                {
                    "alert_id": result["alert"]["id"],
                    "sku": item["sku"],
                    "rule": rule_key,
                    "deduped": result["deduped"],
                }
            )

    return {"checked": len(computed), "rows": computed, "triggered": triggered, "store_id": store}
