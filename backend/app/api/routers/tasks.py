"""v1 任务执行与工作台 bootstrap。"""

from fastapi import APIRouter, Depends

from ... import orchestrator
from ...api.deps import CurrentUser, current_user
from ...fixtures import ROLES, ROLE_KPIS
from ...task_engine import tasks_for_role
from ...tasks import ALL_TASKS
from ..errors import AppError
from ..schemas import ExecuteTaskV1Request

router = APIRouter(prefix="/api/v1", tags=["tasks"])


def _permission_summary(role_id: str) -> dict:
    from ...auth.capabilities import role_capabilities, role_denied

    role = next((item for item in ROLES if item["id"] == role_id), None)
    if not role:
        return {"role": role_id, "allowed": [], "denied": [], "tasks": []}
    return {
        "role": role["name"],
        "allowed": sorted(role_capabilities(role_id)),
        "denied": sorted(role_denied(role_id)),
        "tasks": [task.name for task in tasks_for_role(role_id)],
    }


@router.get("/bootstrap")
def bootstrap(user: CurrentUser = Depends(current_user)):
    return {
        "ok": True,
        "store": {
            "id": user.store_id,
            "name": user.store_name,
            "platform": "多平台",
            "category": "服饰",
            "period": "当前周期",
        },
        "user": {
            "id": user.id,
            "display_name": user.display_name,
            "role_ids": list(user.role_ids),
            "role_id": user.role_id,
        },
        "roles": [role for role in ROLES if role["id"] in user.role_ids],
        "kpis": {role_id: kpis for role_id, kpis in ROLE_KPIS.items() if role_id in user.role_ids},
        "tasks": [task.metadata() for task in ALL_TASKS if task.role in user.role_ids],
        "permissions": {role_id: _permission_summary(role_id) for role_id in user.role_ids},
        "meta": {
            "role_count": len(user.role_ids),
            "task_count": len([task for task in ALL_TASKS if task.role in user.role_ids]),
            "api_version": "v1",
        },
    }


@router.get("/tasks")
def list_tasks(user: CurrentUser = Depends(current_user)):
    return {"tasks": [task.metadata() for task in ALL_TASKS if task.role in user.role_ids]}


@router.post("/tasks/execute")
def run_task(payload: ExecuteTaskV1Request, user: CurrentUser = Depends(current_user)):
    result = orchestrator.execute(
        orchestrator.TaskExecutionRequest(
            user=user,
            command=payload.command,
            task_id=payload.task_id,
            role_id=payload.role_id or user.role_id,
            session_id=payload.session_id,
            dry_run=payload.dry_run,
        )
    )
    if result["ok"]:
        return result
    raise AppError(
        status=403 if result.get("denied") else 400,
        error_code=result.get("error_code") or "TASK_FAILED",
        message=result.get("error") or "任务执行失败",
        details={"run_id": result.get("run_id"), "trace": result.get("trace", [])},
    )
