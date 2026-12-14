"""统一安全错误：不向客户端暴露堆栈。"""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, status: int, error_code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status = status
        self.error_code = error_code
        self.message = message
        self.details = details or {}


def error_response(status: int, error_code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "ok": False,
            "error_code": error_code,
            "error": message,
            "details": details or {},
        },
    )


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status, exc.error_code, exc.message, exc.details)


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "VALIDATION_ERROR", "请求参数校验失败", {"errors": exc.errors()})


async def unexpected_error_handler(_: Request, exc: Exception) -> JSONResponse:
    from ..observability import increment, log_event

    increment("internal_errors_total")
    log_event("internal_error", error_type=type(exc).__name__)
    return error_response(500, "INTERNAL_ERROR", "服务内部错误，请稍后重试")
