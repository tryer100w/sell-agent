"""外部平台适配器统一接口。"""


class IntegrationError(Exception):
    def __init__(self, message: str, code: str = "INTEGRATION_ERROR"):
        super().__init__(message)
        self.code = code


class IntegrationNotConfigured(IntegrationError):
    def __init__(self, message: str):
        super().__init__(message, "INTEGRATION_NOT_CONFIGURED")


class ListingAdapter:
    platform = "unknown"

    def fetch_listings(self, keyword: str, limit: int = 50) -> list[dict]:
        raise NotImplementedError

    def normalize(self, raw: dict) -> dict:
        raise NotImplementedError

    def health_check(self) -> dict:
        return {"platform": self.platform, "configured": False, "mode": "unknown"}
