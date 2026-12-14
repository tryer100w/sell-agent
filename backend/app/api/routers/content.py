"""v1 内容草稿与发布 API。"""

from fastapi import APIRouter, Depends

from ... import observability, services
from ...models import ContentDraftRequest, PublishRequest
from ...fixtures import PUBLISH_PLATFORMS
from ..deps import CurrentUser, current_user, require_capability
from ..errors import AppError

router = APIRouter(prefix="/api/v1/content", tags=["content"])


@router.post("/drafts")
def create_draft(
    payload: ContentDraftRequest,
    user: CurrentUser = Depends(require_capability("content:write")),
):
    draft = services.content.create_draft(
        payload.sku, payload.platform, payload.style, store_id=user.store_id
    )
    observability.audit(
        "draft_create",
        user.id,
        store_id=user.store_id,
        target_type="draft",
        target_id=draft["id"],
    )
    return {"ok": True, "draft": draft}


@router.get("/drafts")
def list_drafts(
    status: str | None = None,
    limit: int = 50,
    user: CurrentUser = Depends(require_capability("content:write", "content:publish")),
):
    return {"drafts": services.content.list_drafts(limit, status, store_id=user.store_id)}


@router.post("/drafts/{draft_id}/approve")
def approve_draft(
    draft_id: str,
    user: CurrentUser = Depends(require_capability("content:publish")),
):
    try:
        draft = services.content.approve_draft(draft_id, store_id=user.store_id)
    except ValueError as error:
        raise AppError(400, "DRAFT_NOT_APPROVABLE", str(error))
    observability.audit(
        "approve",
        user.id,
        store_id=user.store_id,
        target_type="draft",
        target_id=draft_id,
    )
    return {"ok": True, "draft": draft}


@router.post("/publish")
def publish(
    payload: PublishRequest,
    user: CurrentUser = Depends(require_capability("content:publish")),
):
    try:
        result = services.publisher.submit_publish(
            payload.draft_id, payload.platform, store_id=user.store_id
        )
    except ValueError as error:
        raise AppError(400, "PUBLISH_ERROR", str(error))
    observability.audit(
        "publish",
        user.id,
        store_id=user.store_id,
        target_type="publish_job",
        target_id=result["job_id"],
        payload={"status": result["status"]},
    )
    observability.increment(
        "publish_job_total",
        store=user.store_id,
        status=result["status"],
    )
    return {"ok": result["status"] != "failed", **result}


@router.get("/jobs")
def list_jobs(
    limit: int = 50,
    user: CurrentUser = Depends(require_capability("content:publish")),
):
    return {"jobs": services.publisher.list_jobs(limit, store_id=user.store_id)}


@router.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    user: CurrentUser = Depends(require_capability("content:publish")),
):
    job = services.publisher.get_job(job_id, store_id=user.store_id)
    if not job:
        raise AppError(404, "JOB_NOT_FOUND", "发布任务不存在")
    return {"job": job}


@router.post("/jobs/poll")
def poll_jobs(user: CurrentUser = Depends(require_capability("content:publish"))):
    return {"ok": True, "results": services.publisher.poll_jobs(store_id=user.store_id)}


@router.get("/platforms")
def platforms(user: CurrentUser = Depends(current_user)):
    return {"platforms": PUBLISH_PLATFORMS}
