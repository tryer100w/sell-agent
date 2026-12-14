"""v2 任务引擎兼容层：统一委托给 v3 TaskOrchestrator。"""

from . import auth
from .api.deps import CurrentUser
from .fixtures import ROLES
from .tasks import ALL_TASKS
from .task_types import TaskDefinition


class TaskEngineError(Exception):
    def __init__(self, error_code: str, message: str, denied: bool = False):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.denied = denied


def get_role(role_id: str) -> dict | None:
    return next((role for role in ROLES if role["id"] == role_id), None)


def get_task(task_id: str) -> TaskDefinition | None:
    return next((task for task in ALL_TASKS if task.id == task_id), None)


def tasks_for_role(role_id: str) -> list[TaskDefinition]:
    return [task for task in ALL_TASKS if task.role == role_id]


def role_permission_summary(role_id: str) -> dict:
    role = get_role(role_id)
    if not role:
        raise TaskEngineError("ROLE_NOT_FOUND", "运营身份不存在")
    return {
        "role": role["name"],
        "allowed": list(role["permissions"]),
        "denied": list(role["denied"]),
        "tasks": [task.name for task in tasks_for_role(role_id)],
    }


def infer_task(command: str) -> TaskDefinition:
    lowered = (command or "").lower()
    best: TaskDefinition | None = None
    best_score = 0
    for task in ALL_TASKS:
        score = 0
        if task.name.lower() in lowered:
            score += 100
        for keyword in task.keywords:
            if keyword.lower() in lowered:
                score += max(2, len(keyword))
        if score > best_score:
            best_score = score
            best = task
    if not best:
        raise TaskEngineError("TASK_UNRECOGNIZED", "未识别到可执行的运营任务，请从任务库选择或输入更明确的指令。")
    return best


def execute_task(role_id: str, command: str, task_id: str | None = None) -> dict:
    """保留 v2 签名；不再写舞台 trace，也不接受未授权角色。"""
    from . import config, orchestrator

    if not get_role(role_id):
        return {
            "ok": False,
            "denied": False,
            "error_code": "INVALID_ROLE",
            "error": "无效的运营身份",
            "role": None,
            "command": command,
        }
    identity = auth.service.system_context()
    user = CurrentUser(
        id=identity["id"],
        email=identity["email"],
        display_name=identity["display_name"],
        store_id=config.DEFAULT_STORE_ID,
        store_name=identity["store_name"],
        role_ids=tuple(role["id"] for role in ROLES),
        role_id=role_id,
    )
    result = orchestrator.execute(
        orchestrator.TaskExecutionRequest(
            user=user,
            command=command,
            task_id=task_id,
            role_id=role_id,
            persist=False,
            legacy=True,
        )
    )
    if result["ok"]:
        return {"ok": True, "result": result["result"]}
    return {
        "ok": False,
        "denied": result.get("denied", False),
        "error_code": result.get("error_code"),
        "error": result.get("error"),
        "role": result.get("role"),
        "command": command,
    }
