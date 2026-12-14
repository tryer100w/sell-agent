"""分层记忆：会话、运行历史、工作记忆与长期记忆。"""

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select

from .. import config
from ..db.models import AgentSession, MemoryItem, SessionContext, TaskRun
from ..db.session import get_session, now_iso

CONTEXT_KEYS = (
    "sku_ids",
    "candidate_ids",
    "listing_ids",
    "draft_ids",
    "job_ids",
    "sync_run_ids",
    "alert_ids",
)


def _as_dict(row) -> dict:
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def _parse(value: str | None, default):
    try:
        return json.loads(value) if value else default
    except (ValueError, TypeError):
        return default


def _context_dict(row: SessionContext | None) -> dict:
    if not row:
        return {key: [] for key in CONTEXT_KEYS} | {"notes": ""}
    payload = _parse(row.payload, {})
    result = {key: [] for key in CONTEXT_KEYS}
    result.update(payload if isinstance(payload, dict) else {})
    result.setdefault("notes", "")
    return result


def create_session(store_id: str, user_id: str, role_id: str, title: str | None = None) -> dict:
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    stamp = now_iso()
    with get_session() as session:
        session.add(
            AgentSession(
                id=session_id,
                store_id=store_id,
                user_id=user_id,
                role_id=role_id,
                title=(title or "").strip()[:200] or None,
                status="active",
                created_at=stamp,
                updated_at=stamp,
            )
        )
        session.add(
            SessionContext(
                session_id=session_id,
                store_id=store_id,
                payload=json.dumps({key: [] for key in CONTEXT_KEYS} | {"notes": ""}, ensure_ascii=False),
                updated_at=stamp,
            )
        )
    return get_session_detail(session_id, store_id)


def get_session_detail(session_id: str, store_id: str) -> dict | None:
    with get_session() as session:
        row = session.execute(
            select(AgentSession).where(AgentSession.id == session_id, AgentSession.store_id == store_id)
        ).scalars().first()
        return _as_dict(row) if row else None


def list_sessions(store_id: str, user_id: str, limit: int = 50) -> list[dict]:
    with get_session() as session:
        rows = session.execute(
            select(AgentSession)
            .where(AgentSession.store_id == store_id, AgentSession.user_id == user_id)
            .order_by(AgentSession.updated_at.desc())
            .limit(limit)
        ).scalars().all()
        return [_as_dict(row) for row in rows]


def archive_session(session_id: str, store_id: str) -> dict | None:
    with get_session() as session:
        row = session.execute(
            select(AgentSession).where(AgentSession.id == session_id, AgentSession.store_id == store_id)
        ).scalars().first()
        if not row:
            return None
        row.status = "archived"
        row.updated_at = now_iso()
        return _as_dict(row)


def record_run(
    *,
    run_id: str,
    store_id: str,
    session_id: str | None,
    user_id: str,
    role_id: str,
    task_id: str | None,
    command: str,
    ok: bool,
    error_code: str | None = None,
    error: str | None = None,
    result: dict | None = None,
    trace: list[dict] | None = None,
    dry_run: bool = False,
    duration_ms: int = 0,
) -> None:
    with get_session() as session:
        session.add(
            TaskRun(
                id=run_id,
                store_id=store_id,
                session_id=session_id,
                user_id=user_id,
                role_id=role_id,
                task_id=task_id,
                command=command,
                ok=ok,
                error_code=error_code,
                error=error,
                result_json=json.dumps(result, ensure_ascii=False) if result is not None else None,
                trace_json=json.dumps(trace, ensure_ascii=False) if trace is not None else None,
                dry_run=dry_run,
                duration_ms=duration_ms,
                created_at=now_iso(),
            )
        )
        if session_id:
            agent_session = session.get(AgentSession, session_id)
            if agent_session and agent_session.store_id == store_id:
                agent_session.updated_at = now_iso()


def _run_dict(row: TaskRun, include_result: bool = True) -> dict:
    payload = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    if include_result:
        payload["result"] = _parse(payload.get("result_json"), None)
        payload["trace"] = _parse(payload.get("trace_json"), [])
    else:
        payload.pop("result_json", None)
        payload.pop("trace_json", None)
    return payload


def list_runs(
    store_id: str,
    session_id: str | None = None,
    user_id: str | None = None,
    role_id: str | None = None,
    limit: int = 50,
    include_result: bool = True,
) -> list[dict]:
    statement = select(TaskRun).where(TaskRun.store_id == store_id)
    if session_id:
        statement = statement.where(TaskRun.session_id == session_id)
    if user_id:
        statement = statement.where(TaskRun.user_id == user_id)
    if role_id:
        statement = statement.where(TaskRun.role_id == role_id)
    statement = statement.order_by(TaskRun.created_at.desc()).limit(limit)
    with get_session() as session:
        return [_run_dict(row, include_result) for row in session.execute(statement).scalars().all()]


def summarize_runs(session_id: str, store_id: str, limit: int | None = None) -> list[dict]:
    limit = limit or config.MEMORY_PRIOR_RUNS_LIMIT
    rows = list_runs(store_id, session_id=session_id, limit=limit, include_result=False)
    return [
        {
            "id": row["id"],
            "task_id": row["task_id"],
            "ok": row["ok"],
            "error_code": row["error_code"],
            "command": row["command"][:120],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def get_context(session_id: str, store_id: str) -> dict:
    with get_session() as session:
        row = session.execute(
            select(SessionContext).where(SessionContext.session_id == session_id, SessionContext.store_id == store_id)
        ).scalars().first()
        return _context_dict(row)


def update_context(session_id: str, store_id: str, updates: dict) -> dict:
    current = get_context(session_id, store_id)
    for key, value in (updates or {}).items():
        if key in CONTEXT_KEYS and isinstance(value, list):
            merged = list(current.get(key, []))
            for item in value:
                if item not in merged:
                    merged.append(item)
            current[key] = merged[-50:]
        else:
            current[key] = value
    with get_session() as session:
        row = session.execute(
            select(SessionContext).where(SessionContext.session_id == session_id, SessionContext.store_id == store_id)
        ).scalars().first()
        if row:
            row.payload = json.dumps(current, ensure_ascii=False)
            row.updated_at = now_iso()
    return current


def extract_working_updates(result: dict) -> dict:
    """从任务结果中抽取可追问的业务实体 ID。"""
    updates: dict[str, list[str]] = {key: [] for key in CONTEXT_KEYS}

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in CONTEXT_KEYS:
                    values = item if isinstance(item, list) else [item]
                    for entry in values:
                        if isinstance(entry, (str, int)):
                            updates[key].append(str(entry))
                        elif isinstance(entry, dict):
                            identifier = entry.get("id") or entry.get("sku") or entry.get("job_id")
                            if identifier:
                                updates[key].append(str(identifier))
                elif key in {"run_id", "sync_run_id"} and isinstance(item, str):
                    updates["sync_run_ids"].append(item)
                elif key == "job_id" and isinstance(item, str):
                    updates["job_ids"].append(item)
                elif key == "draft_id" and isinstance(item, str):
                    updates["draft_ids"].append(item)
                elif key == "alert_id" and isinstance(item, str):
                    updates["alert_ids"].append(item)
                elif key == "sku" and isinstance(item, str):
                    updates["sku_ids"].append(item)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(result)
    return {key: list(dict.fromkeys(values)) for key, values in updates.items() if values}


def inject_memory(session_id: str | None, store_id: str, user_id: str, role_id: str) -> dict:
    if not session_id:
        return {"prior_runs": [], "working": _context_dict(None), "long_term": []}
    session_detail = get_session_detail(session_id, store_id)
    if not session_detail:
        return {"prior_runs": [], "working": _context_dict(None), "long_term": []}
    return {
        "prior_runs": summarize_runs(session_id, store_id),
        "working": get_context(session_id, store_id),
        "long_term": list_memory_items(store_id, user_id, role_id),
    }


def list_memory_items(store_id: str, user_id: str | None = None, role_id: str | None = None) -> list[dict]:
    statement = select(MemoryItem).where(MemoryItem.store_id == store_id)
    if user_id:
        statement = statement.where(or_(MemoryItem.user_id == "", MemoryItem.user_id == user_id))
    else:
        statement = statement.where(MemoryItem.user_id == "")
    if role_id:
        statement = statement.where(or_(MemoryItem.role_id == "", MemoryItem.role_id == role_id))
    else:
        statement = statement.where(MemoryItem.role_id == "")
    statement = statement.order_by(MemoryItem.updated_at.desc())
    with get_session() as session:
        return [_as_dict(row) for row in session.execute(statement).scalars().all()]


def upsert_memory_item(
    store_id: str,
    key: str,
    value: Any,
    item_type: str = "fact",
    user_id: str | None = None,
    role_id: str | None = None,
    source_run_id: str | None = None,
    expires_at: str | None = None,
) -> dict:
    user_key = user_id or ""
    role_key = role_id or ""
    now = now_iso()
    with get_session() as session:
        row = session.execute(
            select(MemoryItem).where(
                MemoryItem.store_id == store_id,
                MemoryItem.user_key == user_key,
                MemoryItem.role_key == role_key,
                MemoryItem.key == key,
            )
        ).scalars().first()
        if row:
            row.value = json.dumps(value, ensure_ascii=False)
            row.type = item_type
            row.source_run_id = source_run_id
            row.expires_at = expires_at
            row.updated_at = now
            item_id = row.id
        else:
            item_id = f"MEM-{uuid.uuid4().hex[:12]}"
            session.add(
                MemoryItem(
                    id=item_id,
                    store_id=store_id,
                    user_id=user_key,
                    user_key=user_key,
                    role_id=role_key,
                    role_key=role_key,
                    type=item_type,
                    key=key,
                    value=json.dumps(value, ensure_ascii=False),
                    source_run_id=source_run_id,
                    expires_at=expires_at,
                    created_at=now,
                    updated_at=now,
                )
            )
    with get_session() as session:
        row = session.get(MemoryItem, item_id)
        result = _as_dict(row)
        result["value"] = _parse(result["value"], None)
    return result


def delete_memory_item(item_id: str, store_id: str) -> bool:
    with get_session() as session:
        row = session.get(MemoryItem, item_id)
        if not row or row.store_id != store_id:
            return False
        session.delete(row)
        return True
