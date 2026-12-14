"""进程内周期调度：默认关闭，适合单实例部署。"""

import asyncio

from .. import config, db
from .catalog import sync_market_data
from .competitor import evaluate_competitors
from .inventory import check_inventory
from .publisher import poll_jobs


def _log(name: str, message: str) -> None:
    db.log_event("scheduler", name, {"message": message})


async def _run_periodic(name: str, interval_seconds: int, func) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await asyncio.to_thread(func)
            _log(name, "success")
        except Exception as error:
            _log(name, f"failed: {error}")


def start_scheduler() -> list[asyncio.Task]:
    if not config.ENABLE_SCHEDULER:
        return []

    tasks = [
        asyncio.create_task(_run_periodic("hot_sync", config.HOT_SYNC_INTERVAL_MINUTES * 60, lambda: sync_market_data("京东", "服饰", 50))),
        asyncio.create_task(_run_periodic("daily_sync", config.DAILY_SYNC_INTERVAL_MINUTES * 60, lambda: sync_market_data("淘宝", "服饰", 100))),
        asyncio.create_task(_run_periodic("competitor_evaluate", config.HOT_SYNC_INTERVAL_MINUTES * 60, lambda: evaluate_competitors(auto_push=True))),
        asyncio.create_task(_run_periodic("inventory_check", config.HOT_SYNC_INTERVAL_MINUTES * 60, lambda: check_inventory(auto_push=True))),
        asyncio.create_task(_run_periodic("publish_poll", config.PUBLISH_POLL_MINUTES * 60, poll_jobs)),
    ]
    return tasks


async def stop_scheduler(tasks: list[asyncio.Task]) -> None:
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
