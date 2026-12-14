"""选品运营任务处理函数：副作用任务调用 services，纯分析优先读 DB。"""

from .. import services
from ..fixtures import COMPETITORS, MARKET_SEEDS, PRODUCTS
from ..task_types import TaskDefinition
from ..utils import action, extract_platform, fmt_money, metric, table
from .common import make_result


def _trace(ctx):
    return getattr(ctx, "get", lambda key, default=None: default)("trace", None)


def _step(trace, label, detail):
    if trace:
        return trace.step(label, detail)
    return _NullStep(detail)


class _NullStep:
    def __init__(self, detail):
        self.detail = detail

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def sync_market_data(ctx: dict) -> dict:
    platform = extract_platform(ctx["command"])
    store_id = ctx.get("store_id")
    trace = _trace(ctx)

    if ctx.get("dry_run"):
        with _step(trace, "catalog.sync_market_data", "dry_run=预览，不写库"):
            items = [
                item
                for item in MARKET_SEEDS
                if platform in {"天猫", "淘宝"} or item["platform"] == platform
            ] or MARKET_SEEDS
        summary = {"source": "seed", "records": len(items)}
        warnings = ["dry_run=true：仅预览同步计划，未写库"]
    else:
        with _step(trace, "catalog.sync_market_data", f"platform={platform}") as step:
            summary = services.catalog.sync_market_data(
                platform=platform, keyword="服饰", limit=50, store_id=store_id
            )
            items = summary["items"]
            step["detail"] = f"platform={platform} source={summary['source']} records={summary['records']}"
        warnings = []

    rows = [
        [
            item["platform"],
            item["item_id"],
            item["title"],
            fmt_money(item["price"]),
            str(item.get("sales_est", 0)),
            str(item.get("rating", 0)),
            summary["source"],
        ]
        for item in items
    ]
    return make_result(
        ctx,
        title=f"京东 / 淘宝选品数据同步（{platform}）",
        label="同步计划已生成" if ctx.get("dry_run") else "数据已入库",
        summary=f"本轮 {summary['records']} 条，来源 {summary['source']}；同步记录可在运行历史中追溯。",
        metrics=[
            metric("采集商品", str(summary["records"]), "单批上限 200"),
            metric("同步单号", summary.get("run_id", "-"), "store 内唯一"),
            metric("数据来源", summary["source"], "官方/公开页/种子"),
        ],
        sections=[{"title": "采集结果", **table(["平台", "商品ID", "标题", "价格", "销量", "评分", "来源"], rows)}],
        warnings=warnings,
        actions=[action("P0", "复核候选款并加入选品池", "选品运营", "今日 18:00")],
        data_sources=[summary["source"]],
    )


def selection_candidates(ctx: dict) -> dict:
    store_id = ctx.get("store_id")
    trace = _trace(ctx)
    with _step(trace, "catalog.candidates", "按 store 读取候选池") as step:
        candidates = (
            services.catalog.list_candidates(limit=50, store_id=store_id)
            if ctx.get("dry_run")
            else services.catalog.build_candidates(store_id=store_id)
        )
        step["detail"] = f"records={len(candidates)} dry_run={bool(ctx.get('dry_run'))}"
    ranked = [(item["score"], item) for item in candidates]
    ranked.sort(key=lambda x: x[0], reverse=True)
    rows = [
        [
            item.get("platform", "-"),
            item.get("title", item.get("sku", "-")),
            fmt_money(item.get("price", 0)),
            str(item.get("sales_est", 0)),
            f"{score} 分",
            "价格/销量/评分综合",
        ]
        for score, item in ranked
    ]
    return make_result(
        ctx,
        title="服饰选品候选池",
        label=f"{len(ranked)} 款可评估",
        summary="候选评分由销量、评分与折扣计算，候选池按店铺隔离。",
        metrics=[
            metric("候选款", str(len(ranked)), "按评分排序"),
            metric("最高评分", f"{ranked[0][0]} 分" if ranked else "-", "候选池 TOP1"),
            metric("价格带", "¥169-¥299", "主流冬装带"),
        ],
        sections=[{"title": "候选清单", **table(["平台", "商品", "价格", "估算销量", "评分", "主要依据"], rows)}],
        warnings=["dry_run=true：仅读取已有候选，未重算写库。"] if ctx.get("dry_run") else [],
        actions=[action("P0", "复核 TOP2 候选款并申请样品", "选品运营", "明日 12:00")],
        data_sources=["db"],
    )


def trend_report(ctx: dict) -> dict:
    trace = _trace(ctx)
    with _step(trace, "catalog.listings", "按类目汇总在库商品") as step:
        listings = services.catalog.list_listings(limit=200, store_id=ctx.get("store_id"))
        step["detail"] = f"records={len(listings)}"
    source = "db" if listings else "seed"
    groups: dict[str, list[dict]] = {}
    for item in listings:
        groups.setdefault(item.get("category") or "其他", []).append(item)
    rows = [
        [
            category,
            f"+{min(40, len(items) * 8)}%",
            items[0].get("material") or "通勤",
            "上升" if len(items) > 1 else "观察",
            "优先布局" if len(items) > 1 else "保持观察",
        ]
        for category, items in groups.items()
    ] or [
        ["外套", "+32.4%", "轻量防风 / 通勤", "上升", "优先布局"],
        ["裤装", "+18.7%", "垂感 / 羊毛混纺", "稳定上升", "加大内容曝光"],
        ["卫衣", "+9.2%", "抓绒 / 复古", "机会", "测试低价带"],
        ["裙装", "-4.1%", "格纹", "衰退", "清仓去库存"],
    ]
    return make_result(
        ctx,
        title="服饰趋势机会报告",
        label="外套与裤装优先",
        summary="按店铺在库商品与公开选品数据汇总类目机会，衰退类目建议控制补货。",
        metrics=[
            metric("监控类目", str(len(rows)), "秋冬主力"),
            metric("上升类目", str(sum(1 for row in rows if row[3] in {"上升", "稳定上升"})), "类目动能"),
            metric("数据来源", source, "DB / seed"),
        ],
        sections=[{"title": "类目趋势", **table(["类目", "环比", "关键词", "判断", "建议"], rows)}],
        actions=[action("P0", "将外套候选款提交选品评审", "选品运营", "明日 10:00")],
        data_sources=[source if source == "db" else "seed"],
    )


def competitor_price_watch(ctx: dict) -> dict:
    trace = _trace(ctx)
    auto_push = not ctx.get("dry_run", False)
    with _step(trace, "competitor.evaluate_competitors", f"auto_push={auto_push}") as step:
        evaluation = services.competitor.evaluate_competitors(
            auto_push=auto_push, store_id=ctx.get("store_id")
        )
        step["detail"] = f"evaluated={evaluation['evaluated']} triggered={len(evaluation['triggered'])}"
        ctx["working_updates"] = {
            "alert_ids": [item["id"] for item in evaluation["triggered"]],
        }
    rows = [
        [
            item["brand"],
            item["product"],
            f"{item['price_gap']}%",
            f"+{item['sales_growth']}%",
            str(item["rating"]),
            " / ".join(item["rules"]) or "无触发规则",
        ]
        for item in evaluation["rows"]
    ]
    return make_result(
        ctx,
        title="竞品价格与销量监控",
        label=f"{len(evaluation['triggered'])} 条规则触发",
        summary="竞品评估已写入告警表；推送与否按 dry_run 与能力校验决定。",
        metrics=[
            metric("监控竞品", str(evaluation["evaluated"]), "覆盖核心品类"),
            metric("触发规则", str(len(evaluation["triggered"])), "30 分钟去重"),
            metric("飞书推送", "关闭" if not auto_push else "按配置", "dry_run 时不推送"),
        ],
        sections=[{"title": "竞品对照", **table(["品牌", "商品", "价差", "销量环比", "评分", "触发规则"], rows)}],
        warnings=[] if auto_push else ["dry_run=true：已计算并落库告警，未推送飞书。"],
        actions=[action("P0", "复核防风外套价格策略", "选品运营 / 商品运营", "今日 18:00")],
        data_sources=["db"],
    )


TASKS = [
    TaskDefinition("market-sync", "京东淘宝数据同步", "selection", "catalog:sync", "从京东/淘宝获取真实选品数据并标准化入库", "同步京东淘宝选品数据", ("同步", "采集", "京东", "淘宝"), sync_market_data),
    TaskDefinition("selection-candidates", "选品候选池生成", "selection", "selection:write", "基于销量、价格和评分生成服饰候选款评分", "生成选品候选池", ("选品", "候选", "评分", "候选池"), selection_candidates),
    TaskDefinition("apparel-trend", "服饰趋势报告", "selection", "market:read", "汇总类目趋势、关键词机会与清仓风险", "生成本周服饰趋势报告", ("趋势", "类目", "机会"), trend_report),
    TaskDefinition("competitor-watch", "竞品价格监控", "selection", "competitor:read", "监控竞品价格、销量和评分变化", "监控竞品价格", ("竞品", "价格", "监控"), competitor_price_watch),
]
