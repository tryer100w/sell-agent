"""任务结果构造公共助手。"""

from ..fixtures import STORE
from ..utils import action, metric, table, text_block, verdict


def _store_info(ctx: dict) -> dict:
    store = ctx.get("store")
    if store:
        return {"name": store.get("name") or STORE["name"], "period": store.get("period") or STORE["period"]}
    return STORE


def make_result(
    ctx: dict,
    *,
    title: str,
    subtitle: str = "",
    label: str = "可执行",
    tone: str = "good",
    summary: str = "",
    metrics: list[dict] | None = None,
    sections: list[dict] | None = None,
    rows: tuple[list[str], list[list]] | None = None,
    paragraphs: list[str] | None = None,
    warnings: list[str] | None = None,
    actions: list[dict] | None = None,
    confidence: str = "高",
    data_sources: list[str] | None = None,
) -> dict:
    task = ctx.get("task")
    store = _store_info(ctx)
    final_sections = list(sections or [])
    if rows:
        final_sections.append({"title": "数据明细", **table(rows[0], rows[1])})
    if paragraphs:
        final_sections.append({"title": "执行说明", **text_block(paragraphs)})
    if not final_sections:
        final_sections.append({"title": "执行说明", **text_block([summary or "任务已完成。"])})
    final_warnings = list(warnings or [])
    sources = data_sources if data_sources is not None else ctx.get("data_sources", ["fixtures"])
    if not any(item.startswith("data_source=") for item in final_warnings):
        final_warnings.append(f"data_source={'/'.join(sources)}")
    return {
        "title": title,
        "subtitle": subtitle or f"店铺：{store['name']} ｜ 周期：{store['period']}",
        "verdict": verdict(label, tone, summary or "任务已完成。"),
        "metrics": metrics or [metric("任务", task.name if task else "运营任务", "由后端生成")],
        "sections": final_sections,
        "warnings": final_warnings,
        "actions": actions or [action("P1", "复核任务结果并执行", "对应岗位负责人", "今日 18:00")],
        "confidence": confidence,
        "data_sources": sources,
    }
