"""服饰内容草稿生成、合规检查与审核（store 隔离）。"""

import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .. import config
from ..db.models import ContentDraft, InventoryItem
from ..db.session import get_session, now_iso
from ..fixtures import PRODUCTS

BANNED_WORDS = ["最", "第一", "绝对", "100%", "治疗", "医用"]


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def check_compliance(title: str, body: str) -> dict:
    text = f"{title} {body}"
    issues = [word for word in BANNED_WORDS if word in text]
    return {"passed": not issues, "issues": issues}


def _product_info(sku: str, store: str) -> dict:
    with get_session() as session:
        row = session.execute(
            select(InventoryItem).where(InventoryItem.store_id == store, InventoryItem.sku == sku)
        ).scalars().first()
        if row:
            return {
                "sku": row.sku,
                "spu": row.spu,
                "name": row.name,
                "color": row.color,
                "material": row.material,
                "season": row.season,
            }
    return next((item for item in PRODUCTS if item["sku"] == sku), {"sku": sku, "name": sku, "color": "", "material": "", "category": "服饰"})


def create_draft(
    sku: str,
    platform: str = "xiaohongshu",
    style: str = "通勤",
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    product = _product_info(sku, store)
    title = f"{style}穿搭｜{product['name']}真的显高又省心"
    body = (
        f"身高162也能驾驭的{product['name']}，{product.get('color') or '经典'}配色很适合秋冬通勤。\n"
        f"面料：{product.get('material') or '精选面料'}；版型：利落不挑身材。\n"
        f"尺码建议：平时穿什么码就选什么码，介于两码之间建议咨询客服。"
    )
    topics = [product.get("category") or "服饰", "秋冬穿搭", "通勤穿搭", "小个子穿搭"]
    images = json.dumps(
        [f"https://assets.example.com/{sku}/1.jpg", f"https://assets.example.com/{sku}/2.jpg"],
        ensure_ascii=False,
    )
    compliance = check_compliance(title, body)
    status = (
        "rejected"
        if not compliance["passed"]
        else "pending_review"
        if config.CONTENT_REQUIRE_APPROVAL
        else "approved"
    )
    draft_id = f"DR-{uuid.uuid4().hex[:10]}"
    with get_session() as session:
        session.add(
            ContentDraft(
                id=draft_id,
                store_id=store,
                sku=sku,
                title=title,
                body=body,
                topics=json.dumps(topics, ensure_ascii=False),
                images=images,
                status=status,
                compliance=json.dumps(compliance, ensure_ascii=False),
                created_at=now_iso(),
            )
        )
    return get_draft(draft_id, store_id=store)


def get_draft(draft_id: str, store_id: str | None = None) -> dict | None:
    store = _store_id(store_id)
    with get_session() as session:
        row = session.get(ContentDraft, draft_id)
        if not row or row.store_id != store:
            return None
        return {
            **{column.name: getattr(row, column.name) for column in row.__table__.columns},
            "topics": json.loads(row.topics or "[]"),
            "images": json.loads(row.images or "[]"),
            "compliance": json.loads(row.compliance or "{}"),
        }


def approve_draft(draft_id: str, store_id: str | None = None) -> dict:
    store = _store_id(store_id)
    draft = get_draft(draft_id, store_id=store)
    if not draft:
        raise ValueError("草稿不存在")
    if not draft["compliance"].get("passed"):
        raise ValueError("合规检查未通过，不能审核")
    with get_session() as session:
        row = session.get(ContentDraft, draft_id)
        if row and row.store_id == store:
            row.status = "approved"
    return get_draft(draft_id, store_id=store)


def list_drafts(limit: int = 50, status: str | None = None, store_id: str | None = None) -> list[dict]:
    store = _store_id(store_id)
    statement = select(ContentDraft.id).where(ContentDraft.store_id == store)
    if status:
        statement = statement.where(ContentDraft.status == status)
    statement = statement.order_by(ContentDraft.created_at.desc()).limit(limit)
    with get_session() as session:
        ids = [row[0] for row in session.execute(statement).all()]
    return [get_draft(draft_id, store_id=store) for draft_id in ids]
