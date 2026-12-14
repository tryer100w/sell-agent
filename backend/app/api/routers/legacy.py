"""v2 `/api` 兼容层：保留旧客户端至少一个小版本，内部走 v3 服务。"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ... import config, services
from ...fixtures import PUBLISH_PLATFORMS, ROLES, ROLE_KPIS, STORE
from ...integrations.feishu import FeishuAdapter
from ...models import (
    BootstrapResponse,
    CatalogSyncRequest,
    ContentDraftRequest,
    ExecuteSuccess,
    ExecuteTaskRequest,
    HealthResponse,
    InventoryRuleRequest,
    PublishRequest,
)
from ...task_engine import execute_task, role_permission_summary, tasks_for_role
from ...tasks import ALL_TASKS

router = APIRouter(prefix="/api", tags=["legacy-v2"])


def error_response(status: int, error_code: str, error: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"ok": False, "error_code": error_code, "error": error, "details": details or {}},
    )


@router.get("/health", response_model=HealthResponse)
def legacy_health():
    from ...db.session import now_iso

    return {
        "status": "ok",
        "service": "ops-agent-api",
        "version": config.APP_VERSION,
        "time": now_iso(),
    }


@router.get("/bootstrap", response_model=BootstrapResponse)
def legacy_bootstrap():
    permissions = {role["id"]: role_permission_summary(role["id"]) for role in ROLES}
    payload = {
        "store": STORE,
        "roles": ROLES,
        "kpis": ROLE_KPIS,
        "tasks": [task.metadata() for task in ALL_TASKS],
        "permissions": permissions,
        "meta": {"role_count": len(ROLES), "task_count": len(ALL_TASKS), "api_version": "v2-compat"},
    }
    return BootstrapResponse.model_validate(payload).model_dump(mode="json")


@router.get("/roles")
def legacy_roles():
    return {"roles": ROLES}


@router.get("/roles/{role_id}/permissions")
def legacy_permissions(role_id: str):
    if not any(role["id"] == role_id for role in ROLES):
        return error_response(404, "ROLE_NOT_FOUND", "运营身份不存在")
    return role_permission_summary(role_id)


@router.get("/tasks")
def legacy_tasks(role_id: str | None = None):
    if role_id and not any(role["id"] == role_id for role in ROLES):
        return error_response(404, "ROLE_NOT_FOUND", "运营身份不存在")
    tasks = tasks_for_role(role_id) if role_id else ALL_TASKS
    return {"tasks": [task.metadata() for task in tasks]}


@router.post("/tasks/execute")
def legacy_execute(payload: ExecuteTaskRequest):
    result = execute_task(payload.role_id, payload.command, payload.task_id)
    if result["ok"]:
        return ExecuteSuccess.model_validate(result).model_dump(mode="json")
    status = 403 if result.get("denied") else 400
    return JSONResponse(status_code=status, content=result)


@router.post("/catalog/sync")
def legacy_catalog_sync(payload: CatalogSyncRequest):
    try:
        summary = services.catalog.sync_market_data(payload.platform, payload.keyword, payload.limit)
    except ValueError as error:
        return error_response(400, "INVALID_PLATFORM", str(error))
    return {"ok": True, "sync": summary}


@router.get("/catalog/listings")
def legacy_listings(platform: str | None = None, keyword: str | None = None, limit: int = 50):
    return {"listings": services.catalog.list_listings(platform, keyword, limit)}


@router.get("/catalog/candidates")
def legacy_candidates(limit: int = 50):
    generated = services.catalog.build_candidates()
    return {"candidates": generated[:limit], "generated": len(generated)}


@router.get("/inventory")
def legacy_inventory(sku: str | None = None, size: str | None = None, limit: int = 100):
    return {"items": services.inventory.list_inventory(limit, sku, size)}


@router.post("/inventory/rules")
def legacy_rules(payload: InventoryRuleRequest):
    return {
        "ok": True,
        "rule": services.inventory.update_rules(
            payload.sku,
            payload.safety_stock,
            payload.cover_days_warning,
            payload.cover_days_critical,
            payload.size_break_rate,
        ),
    }


@router.post("/inventory/check")
def legacy_inventory_check(auto_push: bool = True, promotion_factor: float = 1.0):
    return {
        "ok": True,
        "check": services.inventory.check_inventory(
            auto_push=auto_push, promotion_factor=promotion_factor
        ),
    }


@router.get("/alerts")
def legacy_alerts(
    alert_type: str | None = None,
    status: str | None = None,
    sku: str | None = None,
    limit: int = 50,
):
    return {"alerts": services.alert.list_alerts(alert_type, status, sku, limit)}


@router.post("/alerts/evaluate-competitors")
def legacy_competitors(auto_push: bool = True):
    try:
        return {"ok": True, "evaluation": services.competitor.evaluate_competitors(auto_push=auto_push)}
    except ValueError as error:
        return error_response(400, "ALERT_ERROR", str(error))


@router.post("/alerts/{alert_id}/push")
def legacy_push(alert_id: str):
    try:
        return {"ok": True, "receipt": services.alert.push_alert(alert_id)}
    except ValueError as error:
        return error_response(404, "ALERT_NOT_FOUND", str(error))


@router.post("/content/drafts")
def legacy_create_draft(payload: ContentDraftRequest):
    return {
        "ok": True,
        "draft": services.content.create_draft(payload.sku, payload.platform, payload.style),
    }


@router.get("/content/drafts")
def legacy_list_drafts(status: str | None = None, limit: int = 50):
    return {"drafts": services.content.list_drafts(limit, status)}


@router.post("/content/drafts/{draft_id}/approve")
def legacy_approve(draft_id: str):
    try:
        return {"ok": True, "draft": services.content.approve_draft(draft_id)}
    except ValueError as error:
        return error_response(400, "DRAFT_NOT_APPROVABLE", str(error))


@router.post("/content/publish")
def legacy_publish(payload: PublishRequest):
    try:
        result = services.publisher.submit_publish(payload.draft_id, payload.platform)
        return {"ok": result["status"] != "failed", **result}
    except ValueError as error:
        return error_response(400, "PUBLISH_ERROR", str(error))


@router.get("/content/jobs/{job_id}")
def legacy_job(job_id: str):
    job = services.publisher.get_job(job_id)
    if not job:
        return error_response(404, "JOB_NOT_FOUND", "发布任务不存在")
    return {"job": job}


@router.get("/content/jobs")
def legacy_jobs(limit: int = 50):
    return {"jobs": services.publisher.list_jobs(limit)}


@router.post("/content/jobs/poll")
def legacy_poll():
    return {"ok": True, "results": services.publisher.poll_jobs()}


@router.get("/content/platforms")
def legacy_platforms():
    return {"platforms": PUBLISH_PLATFORMS}


@router.get("/integrations/feishu/status")
def legacy_feishu():
    return FeishuAdapter().health_check()
