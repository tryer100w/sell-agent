"""内容发布编排与状态轮询；草稿状态与 job 创建同事务。"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .. import config
from ..db.models import ContentDraft, PublishJob
from ..db.session import get_session, log_event, now_iso
from ..integrations.xiaohongshu import XiaohongshuAdapter
from .content import get_draft

SUPPORTED_PLATFORMS = {"xiaohongshu"}


def _store_id(store_id: str | None) -> str:
    return store_id or config.DEFAULT_STORE_ID


def _adapter(platform: str, adapter=None):
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"暂不支持平台：{platform}")
    return adapter or XiaohongshuAdapter()


def _as_dict(row) -> dict:
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def submit_publish(
    draft_id: str,
    platform: str = "xiaohongshu",
    adapter=None,
    store_id: str | None = None,
) -> dict:
    store = _store_id(store_id)
    publisher = _adapter(platform, adapter)
    draft = get_draft(draft_id, store_id=store)
    if not draft:
        raise ValueError("草稿不存在")

    job_id = f"PB-{uuid.uuid4().hex[:10]}"
    with get_session() as session:
        session.add(
            PublishJob(
                id=job_id,
                store_id=store,
                draft_id=draft_id,
                platform=platform,
                status="queued",
                attempts=0,
                created_at=now_iso(),
            )
        )
        row = session.get(ContentDraft, draft_id)
        if row and row.store_id == store and draft["status"] != "approved":
            row.status = "pending_review"

    if draft["status"] != "approved":
        with get_session() as session:
            job = session.get(PublishJob, job_id)
            if job:
                job.status = "pending_review"
                job.error = "等待人工审核"
        return {"job_id": job_id, "status": "pending_review", "published": False, "reason": "草稿未审核通过"}

    last_error = None
    for attempt in range(1, 4):
        with get_session() as session:
            job = session.get(PublishJob, job_id)
            if job:
                job.attempts = attempt
        try:
            receipt = publisher.publish_note(draft)
            if not receipt.get("ok"):
                raise RuntimeError(receipt.get("message") or "发布失败")
            status = receipt.get("status", "reviewing")
            with get_session() as session:
                job = session.get(PublishJob, job_id)
                if job:
                    job.status = status
                    job.platform_note_id = receipt.get("platform_note_id")
                    job.note_url = receipt.get("note_url")
                    job.error = None
                    job.published_at = now_iso() if status == "published" else None
                row = session.get(ContentDraft, draft_id)
                if row and row.store_id == store:
                    row.status = "published" if status == "published" else "reviewing"
            log_event(
                "xiaohongshu",
                "publish",
                {"job_id": job_id, "status": status, "test_mode": receipt.get("test_mode", False)},
                store_id=store,
            )
            return {"job_id": job_id, "status": status, "published": status == "published", "receipt": receipt}
        except Exception as error:
            last_error = error

    with get_session() as session:
        job = session.get(PublishJob, job_id)
        if job:
            job.status = "failed"
            job.error = str(last_error)
    return {"job_id": job_id, "status": "failed", "published": False, "error": str(last_error)}


def get_job(job_id: str, store_id: str | None = None) -> dict | None:
    store = _store_id(store_id)
    with get_session() as session:
        row = session.get(PublishJob, job_id)
        if not row or row.store_id != store:
            return None
        return _as_dict(row)


def list_jobs(limit: int = 50, store_id: str | None = None) -> list[dict]:
    store = _store_id(store_id)
    with get_session() as session:
        rows = session.execute(
            select(PublishJob)
            .where(PublishJob.store_id == store)
            .order_by(PublishJob.created_at.desc())
            .limit(limit)
        ).scalars().all()
        return [_as_dict(row) for row in rows]


def poll_jobs(adapter=None, store_id: str | None = None) -> list[dict]:
    store = _store_id(store_id)
    with get_session() as session:
        jobs = session.execute(
            select(PublishJob).where(
                PublishJob.store_id == store,
                PublishJob.status.in_(("queued", "reviewing")),
                PublishJob.platform_note_id.is_not(None),
            )
        ).scalars().all()
        snapshots = [_as_dict(row) for row in jobs]

    results = []
    for job in snapshots:
        status = _adapter(job["platform"], adapter).poll_status(job["platform_note_id"]).get("status", "reviewing")
        with get_session() as session:
            row = session.get(PublishJob, job["id"])
            if row and row.store_id == store:
                row.status = status
                row.published_at = now_iso() if status == "published" else None
        results.append({"job_id": job["id"], "status": status, "test_mode": adapter is not None and getattr(adapter, "test_mode", False)})
    return results
