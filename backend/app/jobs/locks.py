"""分布式锁与幂等窗口：Redis 优先，单进程开发环境内存回退。"""

import asyncio
import uuid
from contextlib import asynccontextmanager

from .. import config


class LockBusy(Exception):
    pass


class MemoryLockBackend:
    def __init__(self) -> None:
        self._held: set[str] = set()
        self._guard = asyncio.Lock()

    @asynccontextmanager
    async def acquire(self, key: str, ttl: int):
        async with self._guard:
            if key in self._held:
                raise LockBusy(key)
            self._held.add(key)
        try:
            yield
        finally:
            async with self._guard:
                self._held.discard(key)


class RedisLockBackend:
    def __init__(self, client) -> None:
        self.client = client

    @asynccontextmanager
    async def acquire(self, key: str, ttl: int):
        token = uuid.uuid4().hex
        acquired = await self.client.set(key, token, nx=True, ex=ttl)
        if not acquired:
            raise LockBusy(key)
        try:
            yield
        finally:
            lua = (
                "if redis.call('get', KEYS[1]) == ARGV[1] then "
                "return redis.call('del', KEYS[1]) else return 0 end"
            )
            try:
                await self.client.eval(lua, 1, key, token)
            except Exception:
                pass


_memory_backend = MemoryLockBackend()


def get_backend(client=None):
    if client is not None:
        return RedisLockBackend(client)
    if not config.ENABLE_WORKER:
        return _memory_backend
    try:
        import redis.asyncio as async_redis

        return RedisLockBackend(async_redis.Redis.from_url(config.REDIS_URL))
    except Exception:
        return _memory_backend


@asynccontextmanager
async def job_lock(job_name: str, store_id: str, client=None, ttl: int | None = None):
    backend = get_backend(client)
    key = f"lock:job:{store_id}:{job_name}"
    async with backend.acquire(key, ttl or config.JOB_LOCK_TTL_SECONDS):
        yield key
