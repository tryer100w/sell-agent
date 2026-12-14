"""v1 告警 API。"""

from fastapi import APIRouter, Depends

from ... import observability, services
from ..deps import CurrentUser, current_user, require_capability
from ..errors import AppError

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("")
def alerts_list(
    alert_type: str | None = None,
    status: str | None = None,
    sku: str | None = None,
    limit: int = 50,
    user: CurrentUser = Depends(
        require_capability("competitor:read", "stock:read", "market:read", "alert:push")
    ),
):
    return {
        "alerts": services.alert.list_alerts(
            alert_type, status, sku, limit, store_id=user.store_id
        )
    }


@router.post("/evaluate-competitors")
def evaluate_competitors(
    auto_push: bool = True,
    user: CurrentUser = Depends(require_capability("competitor:read")),
):
    if auto_push and not user.can("alert:push"):
        raise AppError(403, "CAPABILITY_DENIED", "推送告警需要 alert:push 能力")
    try:
        result = services.competitor.evaluate_competitors(
            auto_push=auto_push, store_id=user.store_id
        )
    except ValueError as error:
        raise AppError(400, "ALERT_ERROR", str(error))
    return {"ok": True, "evaluation": result}


@router.post("/{alert_id}/push")
def push_alert(
    alert_id: str,
    user: CurrentUser = Depends(require_capability("alert:push")),
):
    try:
        receipt = services.alert.push_alert(alert_id, store_id=user.store_id)
    except ValueError as error:
        raise AppError(404, "ALERT_NOT_FOUND", str(error))
    observability.audit(
        "push",
        user.id,
        store_id=user.store_id,
        target_type="alert",
        target_id=alert_id,
        payload={"test_mode": receipt.get("test_mode", False)},
    )
    observability.increment(
        "alert_push_total",
        store=user.store_id,
        status="success" if receipt.get("ok") else "failed",
    )
    return {"ok": True, "receipt": receipt}
