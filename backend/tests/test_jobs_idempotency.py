"""队列幂等：同 store 同 job 并发只执行一次；告警推送不重复。"""

import asyncio
import uuid

import pytest

from backend.app import services
from backend.app.jobs.definitions import alerts_push
from backend.app.jobs.locks import LockBusy, job_lock


def test_job_lock_blocks_second_worker():
    async def scenario():
        acquired = []

        async def worker(name: str):
            try:
                async with job_lock("test.lock", "store_sgyc", ttl=10):
                    await asyncio.sleep(0.05)
                    acquired.append(name)
            except LockBusy:
                acquired.append(f"{name}-busy")

        await asyncio.gather(worker("a"), worker("b"))
        return acquired

    result = asyncio.run(scenario())
    assert len(result) == 2
    assert sum(1 for item in result if item.endswith("-busy")) == 1
    assert sum(1 for item in result if item in {"a", "b"}) == 1


@pytest.mark.asyncio
async def test_alert_push_is_idempotent():
    key = f"test:job:push:{uuid.uuid4().hex[:8]}"
    created = services.alert.create_alert(
        "inventory",
        "预警",
        "F1001",
        "【库存预警】幂等测试",
        "测试重复推送保护",
        {},
        key,
        auto_push=False,
        store_id="store_sgyc",
    )
    alert_id = created["alert"]["id"]
    ctx = {"redis": None}
    first = await alerts_push(ctx, alert_id, "store_sgyc")
    second = await alerts_push(ctx, alert_id, "store_sgyc")
    assert first["ok"] is True
    assert second.get("skipped") == "already_pushed"
