"""任务处理函数共用的解析、格式化和结果构造工具。"""

import re
from typing import Any

from .fixtures import ORDERS, PRODUCTS


def fmt_money(value: float | int, digits: int = 0) -> str:
    return "¥" + f"{float(value):,.{digits}f}"


def fmt_num(value: float | int, digits: int = 0) -> str:
    return f"{float(value):,.{digits}f}"


def fmt_pct(value: float | int, digits: int = 1) -> str:
    return f"{float(value):.{digits}f}%"


def round2(value: float) -> float:
    return round(value + 1e-9, 2)


def extract_sku(text: str) -> str | None:
    match = re.search(r"[SF]\d{4}", text or "", re.I)
    return match.group(0).upper() if match else None


def extract_order_id(text: str) -> str | None:
    match = re.search(r"O\d{8,}", text or "", re.I)
    return match.group(0).upper() if match else None


def extract_budget(text: str) -> int | float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(万元|万|w|元)?", text or "", re.I)
    if not match:
        return None
    value = float(match.group(1))
    unit = (match.group(2) or "").lower()
    if unit in {"万", "万元", "w"}:
        value *= 10000
    return int(value) if value.is_integer() else value


def extract_discount(text: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*折", text or "")
    return float(match.group(1)) if match else None


def extract_days(text: str) -> int | None:
    match = re.search(r"(\d+)\s*天", text or "")
    return int(match.group(1)) if match else None


def extract_platform(text: str) -> str:
    platforms = ["京东", "淘宝", "抖音", "小红书", "天猫", "视频号", "私域"]
    for platform in platforms:
        if platform in (text or ""):
            return platform
    return "天猫"


def extract_question(text: str) -> str:
    match = re.search(r"(?:问：|问题：|咨询：)\s*(.+)", text or "")
    if match:
        return match.group(1).strip()
    return (text or "").strip()


def pick_product(sku: str | None) -> dict[str, Any]:
    if sku:
        for product in PRODUCTS:
            if product["sku"] == sku:
                return product
    return PRODUCTS[2]


def pick_order(order_id: str | None) -> dict[str, Any]:
    if order_id:
        for order in ORDERS:
            if order["id"] == order_id:
                return order
    return ORDERS[0]


def table(headers: list[str], rows: list[list[Any]]) -> dict[str, Any]:
    return {"type": "table", "headers": headers, "rows": rows}


def bullet(items: list[dict[str, Any]], ordered: bool = False) -> dict[str, Any]:
    return {"type": "list", "items": items, "ordered": ordered}


def steps(items: list[dict[str, str]]) -> dict[str, Any]:
    return {"type": "steps", "items": items}


def code_block(language: str, content: str) -> dict[str, Any]:
    return {"type": "code", "language": language, "content": content}


def text_block(content: list[str]) -> dict[str, Any]:
    return {"type": "text", "content": content}


def metric(label: str, value: str, note: str = "") -> dict[str, str]:
    return {"label": label, "value": value, "note": note}


def verdict(label: str, tone: str, text: str) -> dict[str, str]:
    return {"label": label, "tone": tone, "text": text}


def action(priority: str, task: str, owner: str, deadline: str) -> dict[str, str]:
    return {"priority": priority, "task": task, "owner": owner, "deadline": deadline}
