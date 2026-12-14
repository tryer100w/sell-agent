"""后端配置：所有外部凭证只从环境变量读取。"""

import os


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


APP_NAME = "拾光衣橱 OPS Agent API"
APP_VERSION = "3.0.0"
API_PREFIX = "/api"
API_V1_PREFIX = "/api/v1"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

# 生产模式下由 FastAPI 托管的 Vue 构建产物目录
FRONTEND_DIST = "frontend/dist"

# 数据层：生产 Postgres，本地默认 SQLite 兼容模式
DB_PATH = os.getenv("OPS_DB_PATH", "backend/data/apparel_ops.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")
OPS_SEED = _env_bool("OPS_SEED", False)

# 认证与租户
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TTL_MINUTES = int(os.getenv("ACCESS_TOKEN_TTL_MINUTES", "30"))
REFRESH_TOKEN_TTL_DAYS = int(os.getenv("REFRESH_TOKEN_TTL_DAYS", "7"))
DEFAULT_STORE_ID = os.getenv("OPS_DEFAULT_STORE_ID", "store_sgyc")

# 记忆、审计与可观测
MEMORY_PRIOR_RUNS_LIMIT = int(os.getenv("MEMORY_PRIOR_RUNS_LIMIT", "5"))
AUDIT_LOG_ENABLED = _env_bool("AUDIT_LOG_ENABLED", True)
LOG_JSON = _env_bool("LOG_JSON", True)

# 任务队列（Redis + ARQ）
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
ENABLE_WORKER = _env_bool("ENABLE_WORKER", False)
ENQUEUE_SYNC = _env_bool("ENQUEUE_SYNC", False)
JOB_LOCK_TTL_SECONDS = int(os.getenv("JOB_LOCK_TTL_SECONDS", "600"))


# 京东 / 淘宝开放平台
JD_APP_KEY = os.getenv("JD_APP_KEY", "")
JD_APP_SECRET = os.getenv("JD_APP_SECRET", "")
TAOBAO_APP_KEY = os.getenv("TAOBAO_APP_KEY", "")
TAOBAO_APP_SECRET = os.getenv("TAOBAO_APP_SECRET", "")

# 合规公开页采集：默认关闭，遵守 robots.txt 与服务条款
ENABLE_PUBLIC_CRAWL = _env_bool("ENABLE_PUBLIC_CRAWL", False)
CRAWL_RATE_LIMIT_SECONDS = float(os.getenv("CRAWL_RATE_LIMIT_SECONDS", "3"))
CRAWL_MAX_ITEMS = int(os.getenv("CRAWL_MAX_ITEMS", "200"))

# 飞书机器人
FEISHU_WEBHOOK = os.getenv("FEISHU_WEBHOOK", "")
FEISHU_SECRET = os.getenv("FEISHU_SECRET", "")
FEISHU_TEST_MODE = _env_bool("FEISHU_TEST_MODE", not bool(FEISHU_WEBHOOK))

# 小红书发布
XHS_APP_ID = os.getenv("XHS_APP_ID", "")
XHS_APP_SECRET = os.getenv("XHS_APP_SECRET", "")
XHS_ACCOUNT_ID = os.getenv("XHS_ACCOUNT_ID", "")
XHS_TEST_MODE = _env_bool("XHS_TEST_MODE", not bool(XHS_APP_ID and XHS_APP_SECRET))
CONTENT_REQUIRE_APPROVAL = _env_bool("CONTENT_REQUIRE_APPROVAL", True)

# 告警与发布任务
ALERT_DEDUPE_MINUTES = int(os.getenv("ALERT_DEDUPE_MINUTES", "30"))
PUBLISH_POLL_MINUTES = int(os.getenv("PUBLISH_POLL_MINUTES", "5"))

# 周期调度：默认关闭，由部署环境显式开启
ENABLE_SCHEDULER = _env_bool("ENABLE_SCHEDULER", False)
HOT_SYNC_INTERVAL_MINUTES = int(os.getenv("HOT_SYNC_INTERVAL_MINUTES", "120"))
DAILY_SYNC_INTERVAL_MINUTES = int(os.getenv("DAILY_SYNC_INTERVAL_MINUTES", "1440"))


def jd_configured() -> bool:
    return bool(JD_APP_KEY and JD_APP_SECRET)


def taobao_configured() -> bool:
    return bool(TAOBAO_APP_KEY and TAOBAO_APP_SECRET)


def feishu_configured() -> bool:
    return bool(FEISHU_WEBHOOK) and not FEISHU_TEST_MODE


def xhs_configured() -> bool:
    return bool(XHS_APP_ID and XHS_APP_SECRET and XHS_ACCOUNT_ID) and not XHS_TEST_MODE
