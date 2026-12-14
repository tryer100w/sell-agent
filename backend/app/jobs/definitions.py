"""ARQ Job 定义：全部带 store_id，长任务与 cron 均走同一套服务。"""

import asyncio
from datetime import datetime, timedelta, timezone

from .. import observability, services
from ..db.session import now_iso
from .locks import LockBusy, job_lock


def _store_ids(store_id: str | None) -> list[str]:
    if store_id:
        return [store_id]
    from sqlalchemy import select

    from ..db.models import Store
    from ..db.session import get_session

    with get_session() as session:
        return list(session.execute(select(Store.id).where(Store.status == "active")).scalars().all())


async def catalog_hot_sync(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        try:
            async with job_lock("catalog.hot_sync", store, client=ctx.get("redis")):
                summary = await asyncio.to_thread(
                    services.catalog.sync_market_data, "京东", "服饰", 50, store
                )
                results.append({"store_id": store, **summary})
                observability.increment("catalog_sync_total", store=store, source=summary["source"], status="success")
        except LockBusy:
            results.append({"store_id": store, "skipped": "locked"})
    return {"job": "catalog.hot_sync", "results": results}


async def catalog_routine_sync(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        try:
            async with job_lock("catalog.routine_sync", store, client=ctx.get("redis")):
                summary = await asyncio.to_thread(
                    services.catalog.sync_market_data, "淘宝", "服饰", 100, store
                )
                results.append({"store_id": store, **summary})
        except LockBusy:
            results.append({"store_id": store, "skipped": "locked"})
    return {"job": "catalog.routine_sync", "results": results}


async def catalog_daily_snapshot(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        async with job_lock("catalog.daily_snapshot", store, client=ctx.get("redis")):
            candidates = await asyncio.to_thread(services.catalog.build_candidates, store)
            results.append({"store_id": store, "candidates": len(candidates)})
    return {"job": "catalog.daily_snapshot", "results": results}


async def alerts_evaluate_competitors(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        try:
            async with job_lock("alerts.evaluate_competitors", store, client=ctx.get("redis")):
                evaluation = await asyncio.to_thread(
                    services.competitor.evaluate_competitors, True, store
                )
                results.append({"store_id": store, **evaluation})
        except LockBusy:
            results.append({"store_id": store, "skipped": "locked"})
    return {"job": "alerts.evaluate_competitors", "results": results}


async def inventory_check(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        try:
            async with job_lock("inventory.check", store, client=ctx.get("redis")):
                check = await asyncio.to_thread(services.inventory.check_inventory, True, 1.0, store)
                results.append({"store_id": store, **check})
        except LockBusy:
            results.append({"store_id": store, "skipped": "locked"})
    return {"job": "inventory.check", "results": results}


async def content_poll_publish_jobs(ctx, store_id: str | None = None) -> dict:
    results = []
    for store in _store_ids(store_id):
        try:
            async with job_lock("content.poll_publish_jobs", store, client=ctx.get("redis")):
                polled = await asyncio.to_thread(services.publisher.poll_jobs, None, store)
                results.append({"store_id": store, "results": polled})
        except LockBusy:
            results.append({"store_id": store, "skipped": "locked"})
    return {"job": "content.poll_publish_jobs", "results": results}


async def alerts_push(ctx, alert_id: str, store_id: str) -> dict:
    """单条告警推送：锁 + 已推送状态双保险，双 worker 不重复成功推送。"""
    async with job_lock(f"alerts.push:{alert_id}", store_id, client=ctx.get("redis")):
        alert = await asyncio.to_thread(services.alert.get_alert, alert_id, store_id)
        if not alert:
            return {"job": "alerts.push", "alert_id": alert_id, "skipped": "not_found"}
        if alert.get("status") == "pushed" and alert.get("push_status") == "success":
            return {"job": "alerts.push", "alert_id": alert_id, "skipped": "already_pushed"}
        receipt = await asyncio.to_thread(services.alert.push_alert, alert_id, None, store_id)
        observability.increment(
            "alert_push_total",
            store=store_id,
            status="success" if receipt.get("ok") else "failed",
        )
        return {"job": "alerts.push", "alert_id": alert_id, **receipt}


JOBS = [
    catalog_hot_sync,
    catalog_routine_sync,
    catalog_daily_snapshot,
    alerts_evaluate_competitors,
    inventory_check,
    content_poll_publish_jobs,
    alerts_push,
]
