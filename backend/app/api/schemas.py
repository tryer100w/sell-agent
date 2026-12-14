"""v1 API 请求与响应模型。"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..models import TaskResult


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class AssumeRoleRequest(BaseModel):
    role_id: str = Field(min_length=1, max_length=32)


class StoreResponse(BaseModel):
    id: str
    name: str
    platform: Optional[str] = None
    category: Optional[str] = None
    role_ids: list[str]


class LoginResponse(BaseModel):
    ok: bool = True
    access_token: str
    refresh_token: str
    user: dict[str, Any]
    stores: list[StoreResponse]


class RefreshResponse(BaseModel):
    ok: bool = True
    access_token: str
    refresh_token: str


class ExecuteTaskV1Request(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=64)
    role_id: Optional[str] = Field(default=None, max_length=32)
    command: str = Field(min_length=1, max_length=500)
    task_id: Optional[str] = Field(default=None, max_length=64)
    dry_run: bool = False


class ExecuteV1Success(BaseModel):
    ok: bool = True
    result: TaskResult


class SessionCreateRequest(BaseModel):
    role_id: str = Field(min_length=1, max_length=32)
    title: Optional[str] = Field(default=None, max_length=200)


class ContextUpdateRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    notes: Optional[str] = None


class MemoryItemRequest(BaseModel):
    type: Literal["preference", "fact", "decision", "artifact"] = "fact"
    key: str = Field(min_length=1, max_length=128)
    value: Any = None
    expires_at: Optional[str] = None
    role_id: Optional[str] = None
