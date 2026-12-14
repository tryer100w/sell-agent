"""FastAPI 应用入口：v1 主 API + v2 兼容层。"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api.errors import (
    AppError,
    app_error_handler,
    error_response,
    unexpected_error_handler,
    validation_error_handler,
)
from .api.middleware import RequestContextMiddleware
from .api.routers import (
    alerts,
    auth,
    catalog,
    content,
    health,
    integrations,
    inventory,
    legacy,
    memory,
    tasks,
)
from .db import init_db
from .services.scheduler import start_scheduler, stop_scheduler

init_db()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduled = [] if config.ENABLE_WORKER else start_scheduler()
    try:
        yield
    finally:
        await stop_scheduler(scheduled)


app = FastAPI(title=config.APP_NAME, version=config.APP_VERSION, lifespan=lifespan)
app.add_middleware(RequestContextMiddleware)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unexpected_error_handler)

for router in (
    health.router,
    auth.router,
    tasks.router,
    catalog.router,
    inventory.router,
    alerts.router,
    content.router,
    integrations.router,
    memory.router,
    legacy.router,
):
    app.include_router(router)

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            return error_response(404, "API_NOT_FOUND", "API 路由不存在")
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return error_response(404, "FRONTEND_NOT_BUILT", "前端构建产物不存在")
