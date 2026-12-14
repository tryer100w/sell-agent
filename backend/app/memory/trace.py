"""真实执行轨迹记录器：只记录实际发生的步骤与耗时。"""

import time
from contextlib import contextmanager


class TraceRecorder:
    def __init__(self) -> None:
        self.steps: list[dict] = []

    def add(self, label: str, detail: str = "", state: str = "done", duration_ms: int | None = None) -> dict:
        step = {
            "label": label,
            "detail": detail,
            "state": state,
            "duration_ms": duration_ms if duration_ms is not None else 0,
        }
        self.steps.append(step)
        return step

    @contextmanager
    def step(self, label: str, detail: str = ""):
        entry = self.add(label, detail, state="running", duration_ms=0)
        started = time.perf_counter()
        try:
            yield entry
        except Exception as error:
            entry["state"] = "error"
            entry["detail"] = f"{detail} · {type(error).__name__}: {error}"
            entry["duration_ms"] = round((time.perf_counter() - started) * 1000)
            raise
        else:
            entry["state"] = "done"
            entry["duration_ms"] = round((time.perf_counter() - started) * 1000)

    def skip(self, label: str, detail: str = "") -> None:
        self.add(label, detail, state="skipped")

    def as_list(self) -> list[dict]:
        return [dict(step) for step in self.steps]
