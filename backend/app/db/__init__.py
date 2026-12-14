"""数据层门面：对旧代码保持 db.execute/fetch_one/log_event/init_db 接口。"""

from .models import Base  # noqa: E402
from .seed import seed_once  # noqa: E402
from .session import (  # noqa: E402
    SessionLocal,
    engine,
    execute,
    executemany,
    fetch_all,
    fetch_one,
    get_session,
    log_event,
    migrate,
    now_iso,
)

__all__ = [
    "Base",
    "SessionLocal",
    "engine",
    "execute",
    "executemany",
    "fetch_all",
    "fetch_one",
    "get_session",
    "init_db",
    "log_event",
    "migrate",
    "now_iso",
    "seed_once",
]


def init_db() -> None:
    """迁移 + 幂等种子，可重复调用。"""
    migrate()
    seed_once()
