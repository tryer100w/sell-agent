"""统一任务编排：能力校验 → 记忆注入 → 服务执行 → 运行归档。"""

import time
import uuid
from dataclasses import dataclass, field

from . import auth, memory, observability
from .api.deps import CurrentUser
from .fixtures import ROLES
from .memory.trace import TraceRecorder
from .models import TaskResult
from .task_engine import TaskEngineError, get_task, infer_task


class OrchestrationError(Exception):
    def __init__(self, error_code: str, message: str, status: int = 400, denied: bool = False):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.status = status
        self.denied = denied


@dataclass
class TaskExecutionRequest:
    user: CurrentUser
    command: str
    task_id: str | None = None
    role_id: str | None = None
    session_id: str | None = None
    dry_run: bool = False
    persist: bool = True
    legacy: bool = False
    trace: TraceRecorder = field(default_factory=TraceRecorder)


def _role_name(role_id: str) -> str:
    return next((role["name"] for role in ROLES if role["id"] == role_id), role_id)


def _resolve_task(request: TaskExecutionRequest):
    if request.task_id:
        task = get_task(request.task_id)
        if not task:
            raise OrchestrationError("TASK_NOT_FOUND", "任务不存在")
        return task
    return infer_task(request.command)


def _authorize(request: TaskExecutionRequest, task) -> None:
    if request.role_id not in request.user.role_ids:
        code = "ROLE_NOT_ASSUMABLE" if not request.legacy else "TASK_FORBIDDEN"
        raise OrchestrationError(code, "当前店铺不允许扮演该身份", 403, denied=True)
    if not auth.capabilities.capability_allowed(request.role_id, task.permission):
        code = "CAPABILITY_DENIED" if not request.legacy else "TASK_FORBIDDEN"
        if request.legacy:
            owner = _role_name(task.role)
            detail = (
                f"「{task.name}」属于「{owner}」权限范围，当前身份「{_role_name(request.role_id)}」"
                "无执行权限。请切换身份后再试。"
            )
        else:
            detail = f"「{task.name}」需要能力 {task.permission}，当前身份未被授权。"
        raise OrchestrationError(code, detail, 403, denied=True)


def _validate_session(request: TaskExecutionRequest) -> None:
    if not request.session_id:
        return
    session = memory.service.get_session_detail(request.session_id, request.user.store_id)
    if not session or session["user_id"] != request.user.id:
        raise OrchestrationError("SESSION_NOT_FOUND", "会话不存在或不属于当前店铺", 404)


def execute(request: TaskExecutionRequest) -> dict:
    """返回 {"ok": bool, "result": TaskResult|None, "error_code":..., "error":..., "run_id":...}。"""
    started = time.perf_counter()
    command = (request.command or "").strip()
    role_id = request.role_id or request.user.role_id
    request.role_id = role_id
    request.trace = TraceRecorder()
    trace = request.trace
    run_id = f"run_{uuid.uuid4().hex[:14]}"
    task = None
    task_id = None

    try:
        if not command:
            raise OrchestrationError("EMPTY_COMMAND", "请先输入任务指令。")

        with trace.step("resolve_task", "按指令识别任务"):
            task = _resolve_task(request)
            task_id = task.id
            trace.steps[-1]["detail"] = f"{task.id} · {task.name}"

        with trace.step("authorize", f"校验能力 {task.permission}"):
            _authorize(request, task)

        with trace.step("load_memory", f"session={request.session_id or 'none'}"):
            _validate_session(request)
            injected = memory.service.inject_memory(
                request.session_id,
                request.user.store_id,
                request.user.id,
                role_id,
            )

        ctx = {
            "command": command,
            "role": next((item for item in ROLES if item["id"] == role_id), {"id": role_id, "name": role_id}),
            "role_id": role_id,
            "user": request.user,
            "store": {
                "id": request.user.store_id,
                "name": request.user.store_name,
            },
            "store_id": request.user.store_id,
            "session_id": request.session_id,
            "task": task,
            "dry_run": request.dry_run,
            "memory": injected,
            "trace": trace,
            "working_updates": {},
        }

        with trace.step(task.id, f"执行 {task.name}"):
            raw_result = task.handler(ctx)

        data_sources = raw_result.pop("data_sources", [])
        working_updates = dict(ctx.get("working_updates") or {})
        working_updates.update(raw_result.pop("working_updates", {}) or {})
        payload = {
            "task_id": task.id,
            "task_name": task.name,
            "role_id": role_id,
            "role_name": _role_name(role_id),
            "command": command,
            "executed_at": memory.service.now_iso(),
            "run_id": run_id,
            "session_id": request.session_id,
            "data_sources": data_sources,
            "trace": trace.as_list(),
            **raw_result,
        }
        validated = TaskResult.model_validate(payload)
        result = validated.model_dump(mode="json")
        duration_ms = round((time.perf_counter() - started) * 1000, 1)

        if request.persist:
            memory.service.record_run(
                run_id=run_id,
                store_id=request.user.store_id,
                session_id=request.session_id,
                user_id=request.user.id,
                role_id=role_id,
                task_id=task.id,
                command=command,
                ok=True,
                result=result,
                trace=result["trace"],
                dry_run=request.dry_run,
                duration_ms=int(duration_ms),
            )
            if request.session_id:
                updates = dict(working_updates)
                updates.update(memory.service.extract_working_updates(result))
                memory.service.update_context(request.session_id, request.user.store_id, updates)
            observability.audit(
                "task_execute",
                request.user.id,
                store_id=request.user.store_id,
                target_type="task",
                target_id=task.id,
                payload={"run_id": run_id, "dry_run": request.dry_run, "ok": True},
            )

        observability.increment("task_execute_total", task=task.id, status="ok")
        observability.observe_duration("task_execute_duration_ms", duration_ms)
        return {"ok": True, "result": result, "run_id": run_id}

    except OrchestrationError as error:
        return _failure(request, run_id, task_id, command, error, trace, started)
    except TaskEngineError as error:
        wrapped = OrchestrationError(error.error_code, error.message, 400, denied=error.denied)
        return _failure(request, run_id, task_id, command, wrapped, trace, started)
    except Exception as error:
        observability.log_event("task_error", error_type=type(error).__name__, task_id=task_id)
        wrapped = OrchestrationError("TASK_EXECUTION_FAILED", f"任务执行失败：{type(error).__name__}")
        return _failure(request, run_id, task_id, command, wrapped, trace, started)


def _failure(request, run_id, task_id, command, error, trace, started) -> dict:
    duration_ms = round((time.perf_counter() - started) * 1000, 1)
    if trace.steps and trace.steps[-1]["state"] == "running":
        trace.steps[-1]["state"] = "error"
        trace.steps[-1]["duration_ms"] = duration_ms
    if request.persist:
        memory.service.record_run(
            run_id=run_id,
            store_id=request.user.store_id,
            session_id=request.session_id,
            user_id=request.user.id,
            role_id=request.role_id or request.user.role_id,
            task_id=task_id,
            command=command,
            ok=False,
            error_code=error.error_code,
            error=error.message,
            trace=trace.as_list(),
            dry_run=request.dry_run,
            duration_ms=int(duration_ms),
        )
    observability.increment("task_execute_total", task=task_id or "unknown", status="error")
    observability.observe_duration("task_execute_duration_ms", duration_ms)
    return {
        "ok": False,
        "denied": error.denied,
        "error_code": error.error_code,
        "error": error.message,
        "run_id": run_id,
        "trace": trace.as_list(),
        "role": _role_name(request.role_id or request.user.role_id),
        "command": command,
    }
