"""数据库会话、迁移入口与兼容旧调用方式的 SQL 助手。"""

import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .. import config

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"

_connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine: Engine = create_engine(config.DATABASE_URL, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


def now_iso() -> str:
    return datetime.now(tz=timezone(timedelta(hours=8))).isoformat(timespec="seconds")


@contextmanager
def get_session() -> Session:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


LEGACY_TABLES = (
    "sync_runs",
    "market_listings",
    "selection_candidates",
    "competitor_snapshots",
    "inventory_items",
    "inventory_rules",
    "alerts",
    "content_drafts",
    "publish_jobs",
    "integration_events",
)


def _archive_legacy_sqlite_schema() -> None:
    """v2 裸 SQL 库升级到 v3：旧表改名归档，再由 Alembic 重建，不覆盖数据。"""
    if not config.DATABASE_URL.startswith("sqlite"):
        return
    from sqlalchemy import inspect

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "alembic_version" in tables or "sync_runs" not in tables:
        return
    if "store_id" in {column["name"] for column in inspector.get_columns("sync_runs")}:
        return
    with engine.begin() as connection:
        for name in LEGACY_TABLES:
            if name in tables:
                connection.execute(text(f'ALTER TABLE "{name}" RENAME TO "v2_{name}"'))


def migrate() -> None:
    """通过 Alembic 管理全部 schema 变更，可重复执行。"""
    from alembic import command
    from alembic.config import Config

    _archive_legacy_sqlite_schema()
    alembic_cfg = Config(str(ALEMBIC_INI))
    alembic_cfg.set_main_option("script_location", str(ALEMBIC_INI.parent / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", config.DATABASE_URL)
    command.upgrade(alembic_cfg, "head")


def _bind_params(sql: str, params: tuple | list | dict | None):
    """把旧式 ? 占位符转成 SQLAlchemy 命名参数，兼容 SQLite/Postgres。"""
    if params is None:
        return sql, {}
    if isinstance(params, dict):
        return sql, dict(params)
    bound = {}
    parts = []
    index = 0
    for char in sql:
        if char == "?":
            name = f"p{index}"
            bound[name] = params[index]
            parts.append(f":{name}")
            index += 1
        else:
            parts.append(char)
    return "".join(parts), bound


def execute(sql: str, params: tuple | list | dict = ()) -> None:
    sql, params = _inject_default_store(sql, params)
    statement, bound = _bind_params(sql, params)
    with get_session() as session:
        session.execute(text(statement), bound)


def executemany(sql: str, rows: list[tuple]) -> None:
    for row in rows:
        execute(sql, row)


def fetch_all(sql: str, params: tuple | list | dict = ()) -> list[dict]:
    statement, bound = _bind_params(sql, params)
    with get_session() as session:
        result = session.execute(text(statement), bound)
        return [dict(row._mapping) for row in result.fetchall()]


def fetch_one(sql: str, params: tuple | list | dict = ()) -> dict | None:
    statement, bound = _bind_params(sql, params)
    with get_session() as session:
        result = session.execute(text(statement), bound)
        row = result.fetchone()
        return dict(row._mapping) if row else None


_SCOPED_TABLES = {
    "sync_runs",
    "market_listings",
    "selection_candidates",
    "competitor_snapshots",
    "inventory_items",
    "inventory_rules",
    "alerts",
    "content_drafts",
    "publish_jobs",
    "integration_events",
    "agent_sessions",
    "task_runs",
    "session_context",
    "memory_items",
    "audit_events",
    "store_job_configs",
}
_INSERT_TABLE = re.compile(r"^\s*INSERT\s+INTO\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.I)


def _inject_default_store(sql: str, params: tuple | list | dict | None):
    """兼容 v2 裸 SQL 写入：未显式指定 store_id 时补默认店铺。"""
    if not isinstance(params, (tuple, list)) or "store_id" in sql.lower():
        return sql, params
    match = _INSERT_TABLE.match(sql)
    if not match or match.group(1) not in _SCOPED_TABLES:
        return sql, params
    column_end = sql.find(")", match.end())
    if column_end < 0:
        return sql, params
    sql = sql[:column_end] + ", store_id" + sql[column_end:]
    close = sql.rfind(")")
    if close < 0:
        return sql, params
    return sql[:close] + ", ?" + sql[close:], tuple(params) + (config.DEFAULT_STORE_ID,)


def log_event(channel: str, event: str, payload: dict, store_id: str | None = None) -> None:
    from .. import config as app_config
    from .models import IntegrationEvent

    with get_session() as session:
        session.add(
            IntegrationEvent(
                store_id=store_id or app_config.DEFAULT_STORE_ID,
                channel=channel,
                event=event,
                payload=__import__("json").dumps(payload, ensure_ascii=False),
                created_at=now_iso(),
            )
        )
