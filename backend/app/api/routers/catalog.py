"""v1 选品数据 API。"""

from fastapi import APIRouter, Depends

from ... import observability, services
from ...models import CatalogSyncRequest
from ..deps import CurrentUser, current_user, require_capability
from ..errors import AppError

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


@router.post("/sync")
async def catalog_sync(
    payload: CatalogSyncRequest,
    user: CurrentUser = Depends(require_capability("catalog:sync")),
):
    from ...jobs.enqueue import enqueue_catalog_sync

    queued = await enqueue_catalog_sync(user.store_id)
    if queued:
        observability.increment("catalog_sync_total", store=user.store_id, source="queue", status="queued")
        return {"ok": True, "queued": True, "job_id": queued}
    try:
        summary = services.catalog.sync_market_data(
            payload.platform, payload.keyword, payload.limit, store_id=user.store_id
        )
    except ValueError as error:
        raise AppError(400, "INVALID_PLATFORM", str(error))
    observability.audit(
        "catalog_sync",
        user.id,
        store_id=user.store_id,
        target_type="sync_run",
        target_id=summary["run_id"],
        payload={"source": summary["source"], "records": summary["records"]},
    )
    observability.increment(
        "catalog_sync_total",
        store=user.store_id,
        source=summary["source"],
        status="success",
    )
    return {"ok": True, "sync": summary}


@router.get("/listings")
def catalog_listings(
    platform: str | None = None,
    keyword: str | None = None,
    limit: int = 50,
    user: CurrentUser = Depends(require_capability("market:read")),
):
    return {
        "listings": services.catalog.list_listings(
            platform, keyword, limit, store_id=user.store_id
        )
    }


@router.get("/candidates")
def catalog_candidates(
    limit: int = 50,
    user: CurrentUser = Depends(require_capability("market:read", "selection:write")),
):
    candidates = services.catalog.list_candidates(limit, store_id=user.store_id)
    return {"candidates": candidates, "generated": len(candidates), "read_only": True}


@router.post("/candidates/rebuild")
def rebuild_candidates(user: CurrentUser = Depends(require_capability("selection:write"))):
    candidates = services.catalog.build_candidates(store_id=user.store_id)
    return {"ok": True, "candidates": candidates, "generated": len(candidates)}
