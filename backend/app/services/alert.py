"""告警生成、去重与推送服务（store 内去重，避免跨店误命中）。"""

import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .. import config
from ..db.models import Alert
from ..db.session import get_session, now_iso
from ..integrations.feishu import FeishuAdapter

SEVERITY_RANK = {"提示": 0, "机会": 1, "预警": 2, "紧急": 3}


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def _as_dict(row: Alert) -> dict:
    result = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    result["payload"] = json.loads(result.get("payload") or "{}")
    return result


def create_alert(
    alert_type: str,
    severity: str,
    sku: str,
    title: str,
    message: str,
    payload: dict,
    dedupe_key: str,
    auto_push: bool = True,
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    since = (
        datetime.now(tz=timezone(timedelta(hours=8))) - timedelta(minutes=config.ALERT_DEDUPE_MINUTES)
    ).isoformat(timespec="seconds")
    with get_session() as session:
        existing = session.execute(
            select(Alert)
            .where(Alert.store_id == store, Alert.dedupe_key == dedupe_key, Alert.created_at >= since)
            .order_by(Alert.created_at.desc())
        ).scalars().first()
        if existing and SEVERITY_RANK.get(existing.severity, 0) >= SEVERITY_RANK.get(severity, 0):
            return {"alert": _as_dict(existing), "deduped": True, "pushed": False}
        if existing:
            existing.severity = severity
            existing.title = title
            existing.message = message
            existing.created_at = now_iso()
            alert_id = existing.id
        else:
            alert_id = f"ALT-{uuid.uuid4().hex[:10]}"
            session.add(
                Alert(
                    id=alert_id,
                    store_id=store,
                    type=alert_type,
                    severity=severity,
                    sku=sku,
                    title=title,
                    message=message,
                    payload=json.dumps(payload, ensure_ascii=False),
                    status="created",
                    dedupe_key=dedupe_key,
                    created_at=now_iso(),
                )
            )
    pushed = False
    if auto_push:
        push_alert(alert_id, store_id=store)
        pushed = True
    return {"alert": get_alert(alert_id, store_id=store), "deduped": False, "pushed": pushed}


def get_alert(alert_id: str, store_id: str | None = None) -> dict | None:
    store = _store_id(store_id)
    with get_session() as session:
        row = session.get(Alert, alert_id)
        if not row or row.store_id != store:
            return None
        return _as_dict(row)


def push_alert(
    alert_id: str,
    adapter: FeishuAdapter | None = None,
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    alert = get_alert(alert_id, store_id=store)
    if not alert:
        raise ValueError("告警不存在")
    receipt = (adapter or FeishuAdapter()).send_alert(alert)
    with get_session() as session:
        row = session.get(Alert, alert_id)
        if row and row.store_id == store:
            row.status = "pushed"
            row.pushed_at = now_iso()
            row.push_status = "success" if receipt.get("ok") else "failed"
    return receipt


def list_alerts(
    alert_type: str | None = None,
    status: str | None = None,
    sku: str | None = None,
    limit: int = 50,
    store_id: str | None = None,
) -> list[dict]:
    store = _store_id(store_id)
    statement = select(Alert).where(Alert.store_id == store)
    if alert_type:
        statement = statement.where(Alert.type == alert_type)
    if status:
        statement = statement.where(Alert.status == status)
    if sku:
        statement = statement.where(Alert.sku == sku)
    statement = statement.order_by(Alert.created_at.desc()).limit(limit)
    with get_session() as session:
        return [_as_dict(row) for row in session.execute(statement).scalars().all()]
