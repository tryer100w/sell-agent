"""请求链路中间件：request_id 生成/透传、结构化访问日志、耗时指标。"""

import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from ..observability import (
    increment,
    log_event,
    new_request_id,
    observe_duration,
    request_id_var,
    store_id_var,
    user_id_var,
)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-Id") or new_request_id()
        request.state.request_id = request_id
        request_id_token = request_id_var.set(request_id)
        user_token = user_id_var.set("")
        store_token = store_id_var.set("")
        started = time.perf_counter()
        try:
            response = await call_next(request)
            status = response.status_code
        except Exception:
            status = 500
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            user_id_var.reset(user_token)
            store_id_var.reset(store_token)
            request_id_var.reset(request_id_token)
            increment("http_requests_total", method=request.method, status=str(status))
            log_event(
                "http_request",
                path=request.url.path,
                method=request.method,
                status=status,
                duration_ms=duration_ms,
            )
        response.headers["X-Request-Id"] = request_id
        observe_duration("http_request_duration_ms", duration_ms)
        return response
