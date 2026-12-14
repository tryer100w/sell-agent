"""API 请求与响应模型。"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Store(BaseModel):
    name: str
    platform: str
    category: str
    period: str
    owner: str


class Role(BaseModel):
    id: str
    name: str
    glyph: str
    tagline: str
    accent: str
    short: str
    capabilities: list[str]
    permissions: list[str]
    denied: list[str]


class Kpi(BaseModel):
    label: str
    value: str
    delta: str
    tone: Literal["up", "down", "warn", "neutral"]


class TaskMeta(BaseModel):
    id: str
    name: str
    role: str
    permission: str
    description: str
    example: str


class PermissionSummary(BaseModel):
    role: str
    allowed: list[str]
    denied: list[str]
    tasks: list[str]


class BootstrapMeta(BaseModel):
    role_count: int
    task_count: int
    api_version: str


class BootstrapResponse(BaseModel):
    store: Store
    roles: list[Role]
    kpis: dict[str, list[Kpi]]
    tasks: list[TaskMeta]
    permissions: dict[str, PermissionSummary]
    meta: BootstrapMeta


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    time: str


class ExecuteTaskRequest(BaseModel):
    role_id: str = Field(min_length=1, max_length=64)
    command: str = Field(min_length=1, max_length=500)
    task_id: Optional[str] = Field(default=None, max_length=64)


class Verdict(BaseModel):
    label: str
    tone: Literal["good", "warn", "danger", "info", "neutral"]
    text: str


class Metric(BaseModel):
    label: str
    value: str
    note: str = ""


class Section(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str
    type: Literal["table", "list", "steps", "code", "text"]
    headers: Optional[list[str]] = None
    rows: Optional[list[list[Any]]] = None
    items: Optional[list[Any]] = None
    ordered: bool = False
    language: Optional[str] = None
    content: Optional[Any] = None


class Warning(BaseModel):
    message: str


class Action(BaseModel):
    priority: Literal["P0", "P1", "P2"]
    task: str
    owner: str
    deadline: str


class TraceStep(BaseModel):
    label: str
    detail: str
    state: str = "done"
    duration_ms: Optional[int] = None


class TaskResult(BaseModel):
    task_id: str
    task_name: str
    role_id: str
    role_name: str
    command: str
    executed_at: str
    title: str
    subtitle: str
    verdict: Verdict
    metrics: list[Metric]
    sections: list[Section]
    warnings: list[str]
    actions: list[Action]
    trace: list[TraceStep]
    confidence: str
    run_id: Optional[str] = None
    session_id: Optional[str] = None
    data_sources: list[str] = Field(default_factory=list)


class ExecuteSuccess(BaseModel):
    ok: bool = True
    result: TaskResult


class ExecuteFailure(BaseModel):
    ok: bool = False
    denied: bool = False
    error_code: str
    error: str
    role: Optional[str] = None
    command: str = ""


class ErrorResponse(BaseModel):
    ok: bool = False
    error_code: str
    error: str
    details: dict[str, Any] = Field(default_factory=dict)


class CatalogSyncRequest(BaseModel):
    platform: str = Field(default="京东", pattern="^(京东|淘宝)$")
    keyword: str = Field(default="服饰", min_length=1, max_length=64)
    limit: int = Field(default=50, ge=1, le=200)


class InventoryRuleRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=32)
    safety_stock: int = Field(ge=0)
    cover_days_warning: float = Field(default=7, ge=0)
    cover_days_critical: float = Field(default=3, ge=0)
    size_break_rate: float = Field(default=30, ge=0, le=100)


class ContentDraftRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=32)
    platform: str = Field(default="xiaohongshu", pattern="^xiaohongshu$")
    style: str = Field(default="通勤", min_length=1, max_length=32)


class PublishRequest(BaseModel):
    draft_id: str = Field(min_length=1, max_length=64)
    platform: str = Field(default="xiaohongshu", pattern="^xiaohongshu$")
