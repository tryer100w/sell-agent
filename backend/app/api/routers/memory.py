"""会话、运行历史、工作记忆与长期记忆 API。"""

from fastapi import APIRouter, Depends

from ... import memory, observability
from ..deps import CurrentUser, current_user
from ..errors import AppError
from ..schemas import ContextUpdateRequest, MemoryItemRequest, SessionCreateRequest

router = APIRouter(prefix="/api/v1", tags=["memory"])


def _require_session(session_id: str, user: CurrentUser) -> dict:
    session = memory.service.get_session_detail(session_id, user.store_id)
    if not session or session["user_id"] != user.id:
        raise AppError(404, "SESSION_NOT_FOUND", "会话不存在或不属于当前店铺")
    return session


@router.post("/sessions")
def create_session(payload: SessionCreateRequest, user: CurrentUser = Depends(current_user)):
    if payload.role_id not in user.role_ids:
        raise AppError(403, "ROLE_NOT_ASSUMABLE", "当前店铺不允许扮演该身份")
    return {"ok": True, "session": memory.service.create_session(
        user.store_id, user.id, payload.role_id, payload.title
    )}


@router.get("/sessions")
def list_sessions(user: CurrentUser = Depends(current_user)):
    return {"sessions": memory.service.list_sessions(user.store_id, user.id)}


@router.get("/sessions/{session_id}")
def get_session(session_id: str, user: CurrentUser = Depends(current_user)):
    return {"session": _require_session(session_id, user)}


@router.post("/sessions/{session_id}/archive")
def archive_session(session_id: str, user: CurrentUser = Depends(current_user)):
    _require_session(session_id, user)
    return {"ok": True, "session": memory.service.archive_session(session_id, user.store_id)}


@router.get("/sessions/{session_id}/runs")
def session_runs(session_id: str, user: CurrentUser = Depends(current_user)):
    _require_session(session_id, user)
    return {"runs": memory.service.list_runs(user.store_id, session_id=session_id)}


@router.get("/runs")
def store_runs(
    session_id: str | None = None,
    user_id: str | None = None,
    role_id: str | None = None,
    limit: int = 50,
    user: CurrentUser = Depends(current_user),
):
    return {
        "runs": memory.service.list_runs(
            user.store_id,
            session_id=session_id,
            user_id=user_id,
            role_id=role_id,
            limit=limit,
        )
    }


@router.get("/sessions/{session_id}/context")
def get_context(session_id: str, user: CurrentUser = Depends(current_user)):
    _require_session(session_id, user)
    return {"context": memory.service.get_context(session_id, user.store_id)}


@router.put("/sessions/{session_id}/context")
def update_context(
    session_id: str,
    payload: ContextUpdateRequest,
    user: CurrentUser = Depends(current_user),
):
    _require_session(session_id, user)
    updates = dict(payload.payload)
    if payload.notes:
        updates["notes"] = payload.notes
    return {"ok": True, "context": memory.service.update_context(session_id, user.store_id, updates)}


@router.get("/memory-items")
def list_memory_items(user: CurrentUser = Depends(current_user)):
    return {
        "items": memory.service.list_memory_items(user.store_id, user.id, user.role_id)
    }


@router.post("/memory-items")
def upsert_memory_item(
    payload: MemoryItemRequest,
    user: CurrentUser = Depends(current_user),
):
    item = memory.service.upsert_memory_item(
        user.store_id,
        payload.key,
        payload.value,
        item_type=payload.type,
        user_id=user.id,
        role_id=payload.role_id or user.role_id,
        expires_at=payload.expires_at,
    )
    observability.audit(
        "memory_item_change",
        user.id,
        store_id=user.store_id,
        target_type="memory_item",
        target_id=item["id"],
        payload={"key": payload.key, "type": payload.type},
    )
    return {"ok": True, "item": item}


@router.delete("/memory-items/{item_id}")
def delete_memory_item(item_id: str, user: CurrentUser = Depends(current_user)):
    if not memory.service.delete_memory_item(item_id, user.store_id):
        raise AppError(404, "MEMORY_ITEM_NOT_FOUND", "长期记忆不存在")
    return {"ok": True}
