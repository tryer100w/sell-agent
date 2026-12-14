"""JWT access / refresh 签发与校验。"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from .. import config


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _encode(payload: dict) -> str:
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def create_access_token(user_id: str) -> str:
    now = _now()
    return _encode(
        {
            "sub": user_id,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=config.ACCESS_TOKEN_TTL_MINUTES),
            "jti": uuid4().hex[:16],
        }
    )


def create_refresh_token(user_id: str) -> tuple[str, str, str]:
    """返回 (token, jti, expires_at_iso)。"""
    now = _now()
    expires = now + timedelta(days=config.REFRESH_TOKEN_TTL_DAYS)
    jti = uuid4().hex[:16]
    token = _encode(
        {
            "sub": user_id,
            "type": "refresh",
            "iat": now,
            "exp": expires,
            "jti": jti,
        }
    )
    return token, jti, expires.isoformat()


def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
    except jwt.PyJWTError as error:
        raise ValueError("令牌无效或已过期") from error
    if payload.get("type") != expected_type or not payload.get("sub"):
        raise ValueError("令牌类型不匹配")
    return payload
