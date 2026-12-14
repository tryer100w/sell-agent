"""API 侧入队助手：Redis 不可用时返回 None，由调用方回退同步执行。"""

from .. import config


async def enqueue_catalog_sync(store_id: str) -> str | None:
    if not config.ENQUEUE_SYNC:
        return None
    try:
        from arq.connections import create_pool

        redis = await create_pool(config.REDIS_URL)
        job = await redis.enqueue_job("catalog_hot_sync", store_id)
        await redis.close()
        return job.job_id if job else None
    except Exception:
        return None
