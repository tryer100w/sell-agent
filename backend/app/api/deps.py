"""认证、店铺作用域与能力鉴权依赖。"""

import json
from dataclasses import dataclass

from fastapi import Depends, Header, Request

from .. import auth
from ..observability import increment, store_id_var, user_id_var
from .errors import AppError


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str
    display_name: str
    store_id: str
    store_name: str
    role_ids: tuple[str, ...]
    role_id: str

    @property
    def permissions(self) -> frozenset[str]:
        return auth.capabilities.role_capabilities(self.role_id)

    @property
    def denied(self) -> frozenset[str]:
        return auth.capabilities.role_denied(self.role_id)

    def can(self, capability: str) -> bool:
        return capability in self.permissions and capability not in self.denied


def _bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "UNAUTHORIZED", "请先登录")
    return authorization.split(" ", 1)[1].strip()


def resolve_user(request: Request, authorization: str | None, x_store_id: str | None, x_role_id: str | None) -> CurrentUser:
    token = _bearer_token(authorization)
    increment("auth_attempts_total")
    try:
        payload = auth.tokens.decode_token(token, "access")
    except ValueError as error:
        increment("auth_fail_total")
        raise AppError(401, "TOKEN_INVALID", str(error))

    user = auth.service.get_user(payload["sub"])
    if not user or user.get("status") != "active":
        increment("auth_fail_total")
        raise AppError(401, "USER_DISABLED", "账号不可用")

    if not x_store_id:
        raise AppError(400, "STORE_REQUIRED", "缺少 X-Store-Id 请求头")
    membership = auth.service.get_membership(user["id"], x_store_id)
    store = auth.service.get_store(x_store_id)
    if not membership or not store or store.status != "active":
        increment("auth_fail_total")
        raise AppError(403, "STORE_FORBIDDEN", "无权访问该店铺")
    role_ids = tuple(role for role in json.loads(membership.role_ids) if role)
    requested = x_role_id or role_ids[0] if role_ids else None
    if requested not in role_ids:
        raise AppError(403, "ROLE_NOT_ASSUMABLE", "当前账号在该店铺不能扮演此身份")

    current = CurrentUser(
        id=user["id"],
        email=user["email"],
        display_name=user["display_name"],
        store_id=x_store_id,
        store_name=store.name,
        role_ids=role_ids,
        role_id=requested,
    )
    request.state.current_user = current
    user_id_var.set(current.id)
    store_id_var.set(current.store_id)
    return current


def current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    x_store_id: str | None = Header(default=None, alias="X-Store-Id"),
    x_role_id: str | None = Header(default=None, alias="X-Role-Id"),
) -> CurrentUser:
    return resolve_user(request, authorization, x_store_id, x_role_id)


def require_capability(*capabilities: str):
    async def dependency(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        for capability in capabilities:
            if user.can(capability):
                return user
        increment("authz_denied_total", capability="|".join(capabilities))
        raise AppError(403, "CAPABILITY_DENIED", f"缺少能力：{' / '.join(capabilities)}")

    return dependency
