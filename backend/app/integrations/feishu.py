"""飞书群机器人 webhook 适配器。"""

import base64
import hashlib
import hmac
import time
import uuid

import httpx

from .. import config, db
from .base import IntegrationError, IntegrationNotConfigured
from .http import create_client

COLOR_BY_SEVERITY = {"紧急": "red", "预警": "orange", "机会": "green", "提示": "blue"}


def build_card(alert: dict) -> dict:
    severity = alert.get("severity", "提示")
    fields = []
    for key, value in (alert.get("payload") or {}).items():
        fields.append({"tag": "div", "text": {"tag": "lark_md", "content": f"**{key}**：{value}"}})
    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": alert.get("title", "服饰运营预警")},
                "template": COLOR_BY_SEVERITY.get(severity, "blue"),
            },
            "elements": [
                *fields,
                {"tag": "hr"},
                {"tag": "note", "elements": [{"tag": "plain_text", "content": f"去重Key：{alert.get('dedupe_key', '')} ｜ 时间：{alert.get('created_at', '')}"}]},
            ],
        },
    }


class FeishuAdapter:
    def __init__(self, client=None, test_mode: bool | None = None):
        self.client = client
        self.test_mode = config.FEISHU_TEST_MODE if test_mode is None else test_mode

    def health_check(self) -> dict:
        return {
            "configured": bool(config.FEISHU_WEBHOOK) and not self.test_mode,
            "mode": "test" if self.test_mode else "webhook",
            "webhook_set": bool(config.FEISHU_WEBHOOK),
        }

    def _signed_payload(self, card: dict) -> dict:
        payload = dict(card)
        if config.FEISHU_SECRET:
            timestamp = str(int(time.time()))
            sign_text = f"{timestamp}\n{config.FEISHU_SECRET}"
            hmac_code = hmac.new(sign_text.encode("utf-8"), digestmod=hashlib.sha256).digest()
            sign = base64.b64encode(hmac_code).decode("utf-8")
            payload.update({"timestamp": timestamp, "sign": sign})
        return payload

    def send_alert(self, alert: dict) -> dict:
        card = build_card(alert)
        message_id = f"FSH-{uuid.uuid4().hex[:10]}"

        if self.test_mode:
            receipt = {"ok": True, "test_mode": True, "message_id": message_id, "card": card}
            db.log_event("feishu", "send_test", {"alert_id": alert.get("id"), "message_id": message_id})
            return receipt

        if not config.FEISHU_WEBHOOK:
            raise IntegrationNotConfigured("飞书 webhook 未配置")

        client = self.client or create_client()
        own_client = self.client is None
        last_error = None
        try:
            for attempt in range(1, 4):
                try:
                    response = client.post(config.FEISHU_WEBHOOK, json=self._signed_payload(card))
                    response.raise_for_status()
                    body = response.json()
                    if body.get("code", 0) != 0:
                        raise IntegrationError(f"飞书返回错误：{body.get('msg')}", "FEISHU_REJECTED")
                    receipt = {"ok": True, "test_mode": False, "message_id": message_id, "response": body}
                    db.log_event("feishu", "send_success", {"alert_id": alert.get("id"), "message_id": message_id, "attempt": attempt})
                    return receipt
                except Exception as error:
                    last_error = error
            db.log_event("feishu", "send_failed", {"alert_id": alert.get("id"), "error": str(last_error)})
            raise IntegrationError(f"飞书推送失败：{last_error}", "FEISHU_SEND_FAILED")
        finally:
            if own_client:
                client.close()
