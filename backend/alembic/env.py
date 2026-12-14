"""Alembic 环境：同一套迁移覆盖 SQLite 与 Postgres。"""

import os
import sys
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, engine_from_config, pool

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import config  # noqa: E402
from backend.app.db.models import Base  # noqa: E402

config_ctx = context.config
url = os.getenv("DATABASE_URL") or config.DATABASE_URL
if url.startswith("sqlite:///") and not os.path.isabs(url[len("sqlite:///"):]):
    project_root = PROJECT_ROOT
    relative = url[len("sqlite:///"):]
    url = f"sqlite:///{project_root / relative}"
config_ctx.set_main_option("sqlalchemy.url", url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config_ctx.get_section(config_ctx.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
