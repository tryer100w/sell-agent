"""外部集成状态。"""

from fastapi import APIRouter, Depends

from ...integrations.feishu import FeishuAdapter
from ..deps import CurrentUser, current_user

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])


@router.get("/feishu/status")
def feishu_status(user: CurrentUser = Depends(current_user)):
    return FeishuAdapter().health_check()
