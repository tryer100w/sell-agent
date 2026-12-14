"""v3 数据模型：所有业务表均带 store_id，JSON 字段统一以 TEXT 存储以兼容 SQLite/Postgres。"""

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    status = Column(String(16), nullable=False, default="active")
    created_at = Column(Text, nullable=False)


class Store(Base):
    __tablename__ = "stores"

    id = Column(String(64), primary_key=True)
    tenant_id = Column(String(64), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    platform = Column(String(128))
    category = Column(String(128))
    period = Column(String(64))
    owner = Column(String(64))
    status = Column(String(16), default="active")
    created_at = Column(Text, nullable=False)


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True)
    email = Column(String(160), unique=True, nullable=False, index=True)
    display_name = Column(String(128), nullable=False)
    password_hash = Column(Text, nullable=False)
    status = Column(String(16), default="active")
    created_at = Column(Text, nullable=False)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "store_id", name="uq_membership_user_store"),)

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    store_id = Column(String(64), nullable=False, index=True)
    role_ids = Column(Text, nullable=False)
    status = Column(String(16), default="active")
    created_at = Column(Text, nullable=False)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    jti = Column(String(64), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    expires_at = Column(Text, nullable=False)
    revoked_at = Column(Text)
    created_at = Column(Text, nullable=False)


class SyncRun(Base):
    __tablename__ = "sync_runs"
    __table_args__ = (Index("ix_sync_runs_store_created", "store_id", "started_at"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    platform = Column(String(32), nullable=False)
    keyword = Column(String(128), nullable=False)
    status = Column(String(16), nullable=False)
    records = Column(Integer, default=0)
    data_source = Column(String(32), nullable=False)
    started_at = Column(Text, nullable=False)
    finished_at = Column(Text)
    error = Column(Text)


class MarketListing(Base):
    __tablename__ = "market_listings"
    __table_args__ = (
        UniqueConstraint("store_id", "platform", "item_id", name="uq_listing_store_platform_item"),
        Index("ix_market_listings_store_captured", "store_id", "captured_at"),
    )

    id = Column(String(128), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    platform = Column(String(32), nullable=False)
    item_id = Column(String(64), nullable=False)
    title = Column(String(256), nullable=False)
    price = Column(Float, nullable=False)
    list_price = Column(Float)
    sales_est = Column(Integer, default=0)
    rating = Column(Float, default=0)
    reviews = Column(Integer, default=0)
    shop = Column(String(128))
    brand = Column(String(128))
    category = Column(String(128))
    color = Column(String(64))
    size = Column(String(64))
    material = Column(String(64))
    season = Column(String(64))
    url = Column(Text)
    data_source = Column(String(32), nullable=False)
    confidence = Column(Float, default=0)
    captured_at = Column(Text, nullable=False)


class SelectionCandidate(Base):
    __tablename__ = "selection_candidates"
    __table_args__ = (Index("ix_candidates_store_score", "store_id", "score"),)

    id = Column(String(128), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    listing_id = Column(String(128), nullable=False)
    sku = Column(String(64))
    score = Column(Float, nullable=False)
    reasons = Column(Text, nullable=False)
    status = Column(String(32), nullable=False)
    created_at = Column(Text, nullable=False)


class CompetitorSnapshot(Base):
    __tablename__ = "competitor_snapshots"
    __table_args__ = (
        UniqueConstraint("store_id", "competitor_id", "captured_date", name="uq_competitor_store_day"),
        Index("ix_competitor_store_captured", "store_id", "captured_at"),
    )

    id = Column(String(160), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    competitor_id = Column(String(64), nullable=False)
    captured_date = Column(String(16), nullable=False, default="", server_default="")
    brand = Column(String(128), nullable=False)
    product = Column(String(256), nullable=False)
    platform = Column(String(32), nullable=False)
    our_sku = Column(String(64))
    price = Column(Float, nullable=False)
    price_prev = Column(Float)
    sales_7d = Column(Integer, nullable=False)
    sales_prev = Column(Integer)
    rating = Column(Float, nullable=False)
    url = Column(Text)
    captured_at = Column(Text, nullable=False)


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    __table_args__ = (UniqueConstraint("store_id", "sku", name="uq_inventory_store_sku"),)

    id = Column(String(128), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    spu = Column(String(64))
    name = Column(String(256), nullable=False)
    color = Column(String(64))
    size = Column(String(32))
    stock = Column(Integer, nullable=False)
    reserved = Column(Integer, default=0)
    incoming = Column(Integer, default=0)
    safety_stock = Column(Integer, nullable=False)
    sales_7d = Column(Integer, nullable=False)
    sales_30d = Column(Integer, default=0)
    age_days = Column(Integer, default=0)
    price = Column(Float, default=0)
    cost = Column(Float, default=0)
    rating = Column(Float, default=0)
    reviews = Column(Integer, default=0)
    material = Column(String(64))
    season = Column(String(64))
    status = Column(String(32), default="on_sale")
    category = Column(String(64))
    updated_at = Column(Text, nullable=False)


class InventoryRule(Base):
    __tablename__ = "inventory_rules"
    __table_args__ = (UniqueConstraint("store_id", "sku", name="uq_inventory_rule_store_sku"),)

    id = Column(String(128), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    safety_stock = Column(Integer, nullable=False)
    cover_days_warning = Column(Float, default=7)
    cover_days_critical = Column(Float, default=3)
    size_break_rate = Column(Float, default=30)
    updated_at = Column(Text, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_store_dedupe_created", "store_id", "dedupe_key", "created_at"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    type = Column(String(32), nullable=False)
    severity = Column(String(16), nullable=False)
    sku = Column(String(64), nullable=False)
    title = Column(String(256), nullable=False)
    message = Column(Text, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String(32), nullable=False)
    dedupe_key = Column(String(160), nullable=False)
    created_at = Column(Text, nullable=False)
    pushed_at = Column(Text)
    push_status = Column(String(32))


class ContentDraft(Base):
    __tablename__ = "content_drafts"
    __table_args__ = (Index("ix_drafts_store_status", "store_id", "status"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    title = Column(String(256), nullable=False)
    body = Column(Text, nullable=False)
    topics = Column(Text, nullable=False)
    images = Column(Text, nullable=False)
    status = Column(String(32), nullable=False)
    compliance = Column(Text, nullable=False)
    created_at = Column(Text, nullable=False)


class PublishJob(Base):
    __tablename__ = "publish_jobs"
    __table_args__ = (Index("ix_publish_jobs_store_status", "store_id", "status"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    draft_id = Column(String(64), nullable=False)
    platform = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False)
    platform_note_id = Column(String(128))
    note_url = Column(Text)
    attempts = Column(Integer, default=0)
    error = Column(Text)
    created_at = Column(Text, nullable=False)
    published_at = Column(Text)


class IntegrationEvent(Base):
    __tablename__ = "integration_events"
    __table_args__ = (Index("ix_integration_events_store_created", "store_id", "created_at"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(64), nullable=False, default="", index=True)
    channel = Column(String(64), nullable=False)
    event = Column(String(64), nullable=False)
    payload = Column(Text, nullable=False)
    created_at = Column(Text, nullable=False)


class AgentSession(Base):
    __tablename__ = "agent_sessions"
    __table_args__ = (Index("ix_sessions_store_user_updated", "store_id", "user_id", "updated_at"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(64), nullable=False)
    role_id = Column(String(32), nullable=False)
    title = Column(String(256))
    status = Column(String(16), default="active")
    created_at = Column(Text, nullable=False)
    updated_at = Column(Text, nullable=False)


class TaskRun(Base):
    __tablename__ = "task_runs"
    __table_args__ = (
        Index("ix_runs_session_created", "session_id", "created_at"),
        Index("ix_runs_store_created", "store_id", "created_at"),
        Index("ix_runs_store_user_created", "store_id", "user_id", "created_at"),
    )

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    session_id = Column(String(64))
    user_id = Column(String(64), nullable=False)
    role_id = Column(String(32), nullable=False)
    task_id = Column(String(64))
    command = Column(Text, nullable=False)
    ok = Column(Boolean, nullable=False)
    error_code = Column(String(64))
    error = Column(Text)
    result_json = Column(Text)
    trace_json = Column(Text)
    dry_run = Column(Boolean, default=False)
    duration_ms = Column(Integer)
    created_at = Column(Text, nullable=False)


class SessionContext(Base):
    __tablename__ = "session_context"

    session_id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    payload = Column(Text, nullable=False)
    updated_at = Column(Text, nullable=False)


class MemoryItem(Base):
    __tablename__ = "memory_items"
    __table_args__ = (
        UniqueConstraint("store_id", "user_key", "role_key", "key", name="uq_memory_scope_key"),
        Index("ix_memory_store_key", "store_id", "key"),
    )

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(64), nullable=False, default="")
    user_key = Column(String(64), nullable=False, default="")
    role_id = Column(String(32), nullable=False, default="")
    role_key = Column(String(32), nullable=False, default="")
    type = Column(String(32), nullable=False)
    key = Column(String(128), nullable=False)
    value = Column(Text, nullable=False)
    source_run_id = Column(String(64))
    expires_at = Column(Text)
    created_at = Column(Text, nullable=False)
    updated_at = Column(Text, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_store_created", "store_id", "created_at"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), default="", index=True)
    user_id = Column(String(64), nullable=False)
    action = Column(String(64), nullable=False)
    target_type = Column(String(64))
    target_id = Column(String(128))
    payload = Column(Text, nullable=False)
    request_id = Column(String(64))
    created_at = Column(Text, nullable=False)


class StoreJobConfig(Base):
    __tablename__ = "store_job_configs"
    __table_args__ = (UniqueConstraint("store_id", "job_name", name="uq_store_job"),)

    id = Column(String(64), primary_key=True)
    store_id = Column(String(64), nullable=False, index=True)
    job_name = Column(String(64), nullable=False)
    enabled = Column(Boolean, default=True)
    cron_or_interval = Column(Text)
    params = Column(Text)
    created_at = Column(Text, nullable=False)
