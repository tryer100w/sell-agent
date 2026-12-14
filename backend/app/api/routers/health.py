"""健康检查与指标。"""

from fastapi import APIRouter, Depends

from ... import config, observability
from ..deps import CurrentUser, current_user

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health():
    checks = observability.health_checks()
    status = "ok" if checks.get("database") == "ok" else "degraded"
    return {
        "status": status,
        "version": config.APP_VERSION,
        "checks": checks,
    }


@router.get("/metrics")
def metrics(user: CurrentUser = Depends(current_user)):
    return {"ok": True, "metrics": observability.metrics_snapshot()}
