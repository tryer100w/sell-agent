"""v1 库存 API。"""

from fastapi import APIRouter, Depends

from ... import observability, services
from ...models import InventoryRuleRequest
from ..deps import CurrentUser, current_user, require_capability
from ..errors import AppError

router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"])


@router.get("")
def inventory_list(
    sku: str | None = None,
    size: str | None = None,
    limit: int = 100,
    user: CurrentUser = Depends(require_capability("stock:read")),
):
    return {"items": services.inventory.list_inventory(limit, sku, size, store_id=user.store_id)}


@router.post("/rules")
def inventory_rules(
    payload: InventoryRuleRequest,
    user: CurrentUser = Depends(require_capability("stock:write")),
):
    rule = services.inventory.update_rules(
        payload.sku,
        payload.safety_stock,
        payload.cover_days_warning,
        payload.cover_days_critical,
        payload.size_break_rate,
        store_id=user.store_id,
    )
    observability.audit(
        "rule_change",
        user.id,
        store_id=user.store_id,
        target_type="inventory_rule",
        target_id=payload.sku,
        payload={"safety_stock": payload.safety_stock},
    )
    return {"ok": True, "rule": rule}


@router.post("/check")
def inventory_check(
    auto_push: bool = True,
    promotion_factor: float = 1.0,
    user: CurrentUser = Depends(require_capability("stock:read")),
):
    if auto_push and not user.can("alert:push"):
        raise AppError(403, "CAPABILITY_DENIED", "推送告警需要 alert:push 能力")
    result = services.inventory.check_inventory(
        auto_push=auto_push, promotion_factor=promotion_factor, store_id=user.store_id
    )
    if auto_push:
        observability.audit("push", user.id, store_id=user.store_id, payload={"source": "inventory_check"})
    return {"ok": True, "check": result}
