"""ARQ worker 配置与 cron 调度。"""

from arq import cron
from arq.connections import RedisSettings

from .. import config, observability
from .definitions import JOBS, alerts_evaluate_competitors, catalog_daily_snapshot, catalog_hot_sync, catalog_routine_sync, content_poll_publish_jobs, inventory_check


async def startup(ctx: dict) -> None:
    from ..db import init_db

    init_db()
    observability.log_event("worker_started")


async def shutdown(ctx: dict) -> None:
    observability.log_event("worker_stopped")


class WorkerSettings:
    functions = JOBS
    cron_jobs = [
        cron(catalog_hot_sync, hour=set(range(9, 24, 2)), minute=0, run_at_startup=False),
        cron(catalog_routine_sync, hour={0, 6, 12, 18}, minute=0, run_at_startup=False),
        cron(catalog_daily_snapshot, hour=2, minute=0, run_at_startup=False),
        cron(alerts_evaluate_competitors, hour={1, 5, 9, 13, 17, 21}, minute=15, run_at_startup=False),
        cron(inventory_check, hour={3, 8, 12, 16, 20}, minute=30, run_at_startup=False),
        cron(content_poll_publish_jobs, minute=set(range(0, 60, 5)), run_at_startup=False),
    ]
    redis_settings = RedisSettings.from_dsn(config.REDIS_URL)
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 20
    job_timeout = 300
