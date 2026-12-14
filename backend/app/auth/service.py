"""登录、令牌生命周期与 membership 查询。"""

import json
from dataclasses import dataclass

from sqlalchemy import select

from .. import config
from ..db.models import Membership, RefreshToken, Store, User
from ..db.session import get_session, now_iso
from .passwords import verify_password
from .tokens import create_access_token, create_refresh_token, decode_token


class AuthError(Exception):
    def __init__(self, error_code: str, message: str, status: int = 401):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.status = status


@dataclass
class StoreAccess:
    id: str
    name: str
    platform: str | None
    category: str | None
    role_ids: list[str]


@dataclass
class LoginResult:
    access_token: str
    refresh_token: str
    user: dict
    stores: list[StoreAccess]


def _active_stores(session, user_id: str) -> list[StoreAccess]:
    rows = session.execute(
        select(Membership, Store)
        .join(Store, Store.id == Membership.store_id)
        .where(Membership.user_id == user_id, Membership.status == "active", Store.status == "active")
    ).all()
    result = []
    for membership, store in rows:
        role_ids = [role for role in json.loads(membership.role_ids) if role]
        if role_ids:
            result.append(
                StoreAccess(
                    id=store.id,
                    name=store.name,
                    platform=store.platform,
                    category=store.category,
                    role_ids=role_ids,
                )
            )
    return result


def login(email: str, password: str) -> LoginResult:
    with get_session() as session:
        user = session.execute(select(User).where(User.email == email.strip().lower())).scalar_one_or_none()
        if not user or user.status != "active" or not verify_password(user.password_hash, password):
            raise AuthError("INVALID_CREDENTIALS", "邮箱或密码错误")
        stores = _active_stores(session, user.id)
        if not stores:
            raise AuthError("NO_STORE_ACCESS", "账号没有可访问店铺", 403)
        access = create_access_token(user.id)
        refresh, jti, expires_at = create_refresh_token(user.id)
        session.add(RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at, created_at=now_iso()))
        return LoginResult(
            access_token=access,
            refresh_token=refresh,
            user={"id": user.id, "email": user.email, "display_name": user.display_name},
            stores=stores,
        )


def refresh(refresh_token: str) -> tuple[str, str]:
    payload = decode_token(refresh_token, "refresh")
    with get_session() as session:
        record = session.execute(select(RefreshToken).where(RefreshToken.jti == payload["jti"])).scalar_one_or_none()
        if not record or record.revoked_at or record.user_id != payload["sub"]:
            raise AuthError("REFRESH_REVOKED", "刷新令牌已吊销")
        user = session.execute(select(User).where(User.id == record.user_id)).scalar_one_or_none()
        if not user or user.status != "active":
            raise AuthError("USER_DISABLED", "账号已禁用", 403)
        access = create_access_token(user.id)
        new_refresh, new_jti, expires_at = create_refresh_token(user.id)
        record.revoked_at = now_iso()
        session.add(RefreshToken(jti=new_jti, user_id=user.id, expires_at=expires_at, created_at=now_iso()))
    return access, new_refresh


def logout(refresh_token: str) -> None:
    try:
        payload = decode_token(refresh_token, "refresh")
    except ValueError:
        return
    with get_session() as session:
        record = session.execute(select(RefreshToken).where(RefreshToken.jti == payload["jti"])).scalar_one_or_none()
        if record and not record.revoked_at:
            record.revoked_at = now_iso()


def get_user(user_id: str) -> dict | None:
    with get_session() as session:
        user = session.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if not user:
            return None
        return {"id": user.id, "email": user.email, "display_name": user.display_name, "status": user.status}


def get_membership(user_id: str, store_id: str) -> Membership | None:
    with get_session() as session:
        return session.execute(
            select(Membership).where(
                Membership.user_id == user_id,
                Membership.store_id == store_id,
                Membership.status == "active",
            )
        ).scalar_one_or_none()


def get_store(store_id: str) -> Store | None:
    with get_session() as session:
        return session.execute(select(Store).where(Store.id == store_id)).scalar_one_or_none()


def accessible_stores(user_id: str) -> list[StoreAccess]:
    with get_session() as session:
        return _active_stores(session, user_id)


def revoke_refresh(jti: str, user_id: str) -> None:
    with get_session() as session:
        record = session.execute(select(RefreshToken).where(RefreshToken.jti == jti)).scalar_one_or_none()
        if record and record.user_id == user_id and not record.revoked_at:
            record.revoked_at = now_iso()


def stores_for_user(user_id: str) -> list[StoreAccess]:
    return accessible_stores(user_id)


def system_context(store_id: str | None = None) -> dict:
    """兼容层/后台任务使用的系统身份，不具备客户端伪造权限。"""
    store = get_store(store_id or config.DEFAULT_STORE_ID)
    return {
        "id": "system",
        "email": "system@internal",
        "display_name": "系统",
        "store_id": store_id or config.DEFAULT_STORE_ID,
        "store_name": store.name if store else "系统店铺",
        "role_ids": list(ROLE_SYSTEM),
        "role_id": "selection",
        "is_system": True,
    }


def get_store(store_id: str) -> Store | None:
    with get_session() as session:
        return session.get(Store, store_id)


ROLE_SYSTEM = ["selection", "goods", "content", "service", "growth"]
