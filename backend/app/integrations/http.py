"""HTTP 客户端工厂：统一超时、UA 与重试参数。"""

import httpx

DEFAULT_HEADERS = {
    "User-Agent": "OpsAgentApparel/2.0 (+compliant-data-collection)",
    "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
}


def create_client(timeout: float = 12.0, headers: dict | None = None) -> httpx.Client:
    return httpx.Client(
        timeout=timeout,
        headers={**DEFAULT_HEADERS, **(headers or {})},
        follow_redirects=True,
    )
