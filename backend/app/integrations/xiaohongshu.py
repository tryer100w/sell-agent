"""小红书发布适配器：默认测试模式，凭证就绪后走真实接口。"""

import os
import uuid

import httpx

from .. import config, db
from .base import IntegrationError, IntegrationNotConfigured
from .http import create_client

API_BASE = os.getenv("XHS_API_BASE", "https://open.xiaohongshu.com/api")


class XiaohongshuAdapter:
    platform = "xiaohongshu"

    def __init__(self, client=None, test_mode: bool | None = None):
        self.client = client
        self.test_mode = config.XHS_TEST_MODE if test_mode is None else test_mode

    def health_check(self) -> dict:
        return {
            "platform": self.platform,
            "configured": config.xhs_configured(),
            "mode": "test" if self.test_mode else "api",
            "account_set": bool(config.XHS_ACCOUNT_ID),
        }

    def _auth_headers(self) -> dict:
        return {
            "X-App-Id": config.XHS_APP_ID,
            "X-App-Secret": config.XHS_APP_SECRET,
            "X-Account-Id": config.XHS_ACCOUNT_ID,
        }

    def publish_note(self, draft: dict) -> dict:
        if self.test_mode:
            note_id = f"XHS-TEST-{uuid.uuid4().hex[:10]}"
            receipt = {
                "ok": True, "test_mode": True, "status": "published",
                "platform_note_id": note_id,
                "note_url": f"https://www.xiaohongshu.com/test-note/{note_id}",
                "message": "测试回执：未真实发布",
            }
            db.log_event("xiaohongshu", "publish_test", {"draft_id": draft.get("id"), "note_id": note_id})
            return receipt

        if not config.xhs_configured():
            raise IntegrationNotConfigured("小红书发布凭证未配置")

        client = self.client or create_client()
        own_client = self.client is None
        try:
            response = client.post(
                f"{API_BASE}/notes",
                headers=self._auth_headers(),
                json={
                    "title": draft["title"],
                    "body": draft["body"],
                    "topics": draft.get("topics", []),
                    "images": draft.get("images", []),
                    "sku": draft.get("sku"),
                },
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("code", 0) != 0:
                raise IntegrationError(f"小红书发布失败：{payload.get('msg')}", "XHS_PUBLISH_FAILED")
            receipt = {
                "ok": True, "test_mode": False, "status": "reviewing",
                "platform_note_id": payload.get("note_id") or payload.get("data", {}).get("note_id"),
                "note_url": payload.get("note_url") or payload.get("data", {}).get("note_url"),
            }
            db.log_event("xiaohongshu", "publish_success", {"draft_id": draft.get("id"), "note_id": receipt["platform_note_id"]})
            return receipt
        finally:
            if own_client:
                client.close()

    def poll_status(self, platform_note_id: str) -> dict:
        if self.test_mode:
            return {"ok": True, "test_mode": True, "status": "published", "note_id": platform_note_id}
        if not config.xhs_configured():
            raise IntegrationNotConfigured("小红书发布凭证未配置")
        client = self.client or create_client()
        own_client = self.client is None
        try:
            response = client.get(f"{API_BASE}/notes/{platform_note_id}", headers=self._auth_headers())
            response.raise_for_status()
            payload = response.json()
            return {"ok": True, "test_mode": False, "status": payload.get("status", "reviewing"), "note_id": platform_note_id}
        finally:
            if own_client:
                client.close()
