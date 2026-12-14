"""结构化日志、request_id 上下文、审计事件与最低指标集。"""

import json
import logging
import threading
import uuid
from contextvars import ContextVar
from datetime import datetime

from sqlalchemy import text

from . import config
from .db.session import get_session, now_iso

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
user_id_var: ContextVar[str] = ContextVar("user_id", default="")
store_id_var: ContextVar[str] = ContextVar("store_id", default="")

logger = logging.getLogger("ops.audit")
logger.setLevel(logging.INFO)

_LOCK = threading.Lock()
_COUNTERS: dict[tuple, int] = {}
_DURATIONS: dict[str, list[float]] = {}


def new_request_id() -> str:
    return uuid.uuid4().hex[:16]


def increment(name: str, **labels) -> None:
    key = (name, tuple(sorted(labels.items())))
    with _LOCK:
        _COUNTERS[key] = _COUNTERS.get(key, 0) + 1


def observe_duration(name: str, duration_ms: float) -> None:
    with _LOCK:
        _DURATIONS.setdefault(name, []).append(duration_ms)


def _percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(len(ordered) * ratio))], 1)


def metrics_snapshot() -> dict:
    with _LOCK:
        counters = {
            f"{name}{'{' + ','.join(f'{k}={v}' for k, v in labels) + '}' if labels else ''}": value
            for (name, labels), value in sorted(_COUNTERS.items())
        }
        durations = {
            name: {
                "count": len(values),
                "p95_ms": _percentile(values, 0.95),
                "max_ms": round(max(values), 1),
            }
            for name, values in sorted(_DURATIONS.items())
        }
    return {"counters": counters, "durations": durations}


def log_event(name: str, **fields) -> None:
    payload = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "event": name,
        "request_id": request_id_var.get(),
        "user_id": user_id_var.get(),
        "store_id": store_id_var.get(),
        **fields,
    }
    if config.LOG_JSON:
        logger.info(json.dumps(payload, ensure_ascii=False))
    else:
        logger.info("%s %s", name, payload)


def audit(
    action: str,
    user_id: str,
    *,
    store_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    payload: dict | None = None,
) -> None:
    if not config.AUDIT_LOG_ENABLED:
        return
    from .db.models import AuditEvent

    with get_session() as session:
        session.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:12]}",
                store_id=store_id or "",
                user_id=user_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                payload=json.dumps(payload or {}, ensure_ascii=False),
                request_id=request_id_var.get(),
                created_at=now_iso(),
            )
        )
    increment("audit_events_total", action=action)


def health_checks() -> dict:
    from .integrations.feishu import FeishuAdapter
    from .integrations.jd import JDAdapter
    from .integrations.taobao import TaobaoAdapter
    from .integrations.xiaohongshu import XiaohongshuAdapter

    checks: dict = {}
    try:
        with get_session() as session:
            session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as error:
        checks["database"] = f"error: {type(error).__name__}"

    if config.REDIS_URL:
        try:
            import redis

            client = redis.Redis.from_url(config.REDIS_URL, socket_connect_timeout=1, socket_timeout=1)
            checks["redis"] = "ok" if client.ping() else "error"
        except Exception:
            checks["redis"] = "unavailable"

    checks["feishu"] = {"mode": "test" if FeishuAdapter().health_check()["mode"] == "test" else "webhook"}
    checks["xiaohongshu"] = {"mode": "test" if XiaohongshuAdapter().health_check()["mode"] == "test" else "api"}
    checks["jd"] = {"configured": JDAdapter().health_check()["configured"]}
    checks["taobao"] = {"configured": TaobaoAdapter().health_check()["configured"]}
    return checks
