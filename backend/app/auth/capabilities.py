"""能力矩阵：REST 与任务共用，禁止使用客户端自报 role 作为权威。"""

from functools import lru_cache

from ..fixtures import ROLES

# v3 新增：告警推送可由选品/商品岗位触发
ROLE_EXTRA_PERMISSIONS = {
    "selection": ["alert:push"],
    "goods": ["alert:push"],
}


@lru_cache(maxsize=None)
def role_capabilities(role_id: str) -> frozenset[str]:
    role = next((item for item in ROLES if item["id"] == role_id), None)
    if not role:
        return frozenset()
    allowed = set(role["permissions"]) | set(ROLE_EXTRA_PERMISSIONS.get(role_id, []))
    return frozenset(allowed)


def role_denied(role_id: str) -> frozenset[str]:
    role = next((item for item in ROLES if item["id"] == role_id), None)
    return frozenset(role["denied"]) if role else frozenset()


def capability_allowed(role_id: str, capability: str) -> bool:
    return capability in role_capabilities(role_id) and capability not in role_denied(role_id)


def any_capability_allowed(role_ids: list[str], capabilities: list[str]) -> bool:
    return any(capability_allowed(role_id, cap) for role_id in role_ids for cap in capabilities)


def role_ids_for_capability(role_ids: list[str], capabilities: list[str]) -> list[str]:
    return [role_id for role_id in role_ids if any(capability_allowed(role_id, cap) for cap in capabilities)]
