"""认证、店铺清单与角色扮演。"""

from dataclasses import asdict

from fastapi import APIRouter, Depends, Header

from ... import auth, observability
from ..deps import CurrentUser, current_user
from ..errors import AppError
from ..schemas import (
    AssumeRoleRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
)

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _identity(authorization: str | None):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "UNAUTHORIZED", "请先登录")
    try:
        payload = auth.tokens.decode_token(authorization.split(" ", 1)[1].strip(), "access")
    except ValueError as error:
        raise AppError(401, "TOKEN_INVALID", str(error))
    user = auth.service.get_user(payload["sub"])
    if not user or user["status"] != "active":
        raise AppError(401, "USER_DISABLED", "账号不可用")
    return user


@router.post("/auth/login")
def login(payload: LoginRequest):
    observability.increment("auth_login_total")
    try:
        result = auth.service.login(payload.email, payload.password)
    except auth.service.AuthError as error:
        observability.increment("auth_fail_total")
        raise AppError(error.status, error.error_code, error.message)
    observability.audit(
        "login",
        result.user["id"],
        payload={"stores": [store.id for store in result.stores]},
    )
    return {
        "ok": True,
        "access_token": result.access_token,
        "refresh_token": result.refresh_token,
        "user": result.user,
        "stores": [asdict(store) for store in result.stores],
    }


@router.post("/auth/refresh")
def refresh(payload: RefreshRequest):
    try:
        access, refresh_token = auth.service.refresh(payload.refresh_token)
    except (auth.service.AuthError, ValueError) as error:
        code = error.error_code if isinstance(error, auth.service.AuthError) else "TOKEN_INVALID"
        status = error.status if isinstance(error, auth.service.AuthError) else 401
        raise AppError(status, code, str(error))
    return {"ok": True, "access_token": access, "refresh_token": refresh_token}


@router.post("/auth/logout")
def logout(payload: LogoutRequest):
    try:
        claims = auth.tokens.decode_token(payload.refresh_token, "refresh")
    except ValueError as error:
        raise AppError(401, "TOKEN_INVALID", str(error))
    auth.service.revoke_refresh(claims["jti"], claims["sub"])
    observability.audit("logout", claims["sub"], payload={"jti": claims["jti"]})
    return {"ok": True}


@router.get("/auth/me")
def me(authorization: str | None = Header(default=None)):
    user = _identity(authorization)
    return {
        "ok": True,
        "user": {"id": user["id"], "email": user["email"], "display_name": user["display_name"]},
    }


@router.get("/stores")
def my_stores(authorization: str | None = Header(default=None)):
    user = _identity(authorization)
    stores = auth.service.stores_for_user(user["id"])
    return {
        "stores": [
            {"id": store.id, "name": store.name, "platform": store.platform, "category": store.category, "role_ids": store.role_ids}
            for store in stores
        ]
    }


@router.post("/auth/assume-role")
def assume_role(payload: AssumeRoleRequest, user: CurrentUser = Depends(current_user)):
    if payload.role_id not in user.role_ids:
        raise AppError(403, "ROLE_NOT_ASSUMABLE", "当前店铺不允许扮演该身份")
    observability.audit(
        "assume_role",
        user.id,
        store_id=user.store_id,
        target_type="role",
        target_id=payload.role_id,
    )
    return {"ok": True, "role_id": payload.role_id}
