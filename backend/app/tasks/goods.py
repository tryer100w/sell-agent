"""商品运营任务处理函数（服饰 SKU / 尺码 / 颜色）。"""

from math import ceil

from ..fixtures import PRODUCTS, TRAFFIC
from ..task_types import TaskDefinition
from ..utils import action, code_block, extract_sku, fmt_money, fmt_num, metric, table
from .common import make_result


def goods_status(ctx: dict) -> dict:
    sku = extract_sku(ctx["command"])
    want_down = "下架" in ctx["command"]
    product = next((p for p in PRODUCTS if p["sku"] == sku), None) if sku else None
    safety = ceil(product["sales_7d"] / 7 * 3) if product else 0
    blocked = bool(product and not want_down and product["stock"] - product.get("reserved", 0) < safety)
    rows = product and [[product["sku"], product["name"], product["color"], product["size"], product["status"], "暂缓" if blocked else ("下架" if want_down else "上架")]] or [
        [p["sku"], p["name"], p["color"], p["size"], p["status"], "补货后上架" if p["stock"] == 0 else "保持"] for p in PRODUCTS
    ]
    return make_result(
        ctx,
        title="服饰商品上下架方案",
        label="需先处理库存" if blocked else "可执行",
        tone="warn" if blocked else "good",
        summary="按 SKU、尺码和颜色维度校验可用库存，低于 3 天销量时阻断上架。",
        metrics=[metric("目标 SKU", sku or "全部", "按指令识别"), metric("安全库存", str(safety), "近 7 日销量 × 3 天"), metric("阻断项", "1" if blocked else "0", "库存校验")],
        sections=[{"title": "执行明细", **table(["SKU", "商品", "颜色", "尺码", "当前状态", "目标动作"], rows)}],
        actions=[action("P0", "提交补货单并回传到仓时间", "商品运营", "今日 16:00")],
    )


def inventory_alert(ctx: dict) -> dict:
    from .. import services

    store_id = ctx.get("store_id")
    auto_push = not ctx.get("dry_run", False)
    trace = ctx.get("trace")
    trace_context = trace.step("inventory.check_inventory", f"auto_push={auto_push}") if trace else None
    if trace_context:
        trace_context.__enter__()
    check = services.inventory.check_inventory(auto_push=auto_push, store_id=store_id)
    if trace_context:
        trace_context.__exit__(None, None, None)
        trace.steps[-1]["detail"] = f"checked={check['checked']} triggered={len(check['triggered'])}"
    ctx["working_updates"] = {"alert_ids": [item["alert_id"] for item in check["triggered"]]}
    urgent = sum(1 for row in check["rows"] if row["level"] == "紧急")
    warning = sum(1 for row in check["rows"] if row["level"] == "预警")
    rows = [
        [
            row["sku"],
            row["name"],
            f"{row['color']}/{row['size']}",
            row["available"],
            row["safety_stock"],
            f"{row['cover_days']} 天",
            row["level"],
            row["suggest"],
        ]
        for row in check["rows"]
    ]
    return make_result(
        ctx,
        title="服饰库存监控与补货预警",
        label=f"{urgent + warning} 个 SKU 需处理",
        tone="warn" if urgent or warning else "good",
        summary=f"按店铺实时库存计算：紧急 {urgent} 项、预警 {warning} 项，告警已写入 alerts 表。",
        metrics=[
            metric("监控 SKU", str(check["checked"]), "尺码/颜色维度"),
            metric("紧急/预警", f"{urgent}/{warning}", "按可售天数"),
            metric("触发告警", str(len(check["triggered"])), "30 分钟去重"),
        ],
        sections=[{"title": "库存明细", **table(["SKU", "商品", "规格", "可用库存", "安全库存", "可售天数", "等级", "建议"], rows)}],
        warnings=[] if auto_push else ["dry_run=true：告警已落库，未推送飞书。"],
        actions=[action("P0", "复核紧急补货单并推送负责人", "商品运营", "今日 16:00")],
        data_sources=["db"],
    )


def size_break_alert(ctx: dict) -> dict:
    from .. import services

    store_id = ctx.get("store_id")
    auto_push = not ctx.get("dry_run", False)
    trace = ctx.get("trace")
    trace_context = trace.step("inventory.check_inventory", "dimension=size_break") if trace else None
    if trace_context:
        trace_context.__enter__()
    check = services.inventory.check_inventory(auto_push=auto_push, store_id=store_id)
    if trace_context:
        trace_context.__exit__(None, None, None)
        trace.steps[-1]["detail"] = f"checked={check['checked']} size_break={len([r for r in check['triggered'] if r['rule'] == 'size_break'])}"
    break_rows = [row for row in check["rows"] if row["break_rate"] > 30]
    rows = [
        [row["spu"], row["color"], row["size"], f"{row['break_rate']}%", row["level"], row["suggest"]]
        for row in break_rows
    ]
    triggered = sum(1 for item in check["triggered"] if item["rule"] == "size_break")
    ctx["working_updates"] = {
        "alert_ids": [item["alert_id"] for item in check["triggered"] if item["rule"] == "size_break"]
    }
    return make_result(
        ctx,
        title="尺码断码风险监控",
        label=f"{triggered} 条断码告警",
        tone="warn" if triggered else "good",
        summary="断码率按 SKU 分组实时计算，超过阈值的款式已触发告警。",
        metrics=[
            metric("监控 SKU", str(check["checked"]), "尺码/颜色维度"),
            metric("断码告警", str(triggered), "超过 30% 阈值"),
            metric("最高断码率", f"{max((r['break_rate'] for r in break_rows), default=0)}%", "实时计算"),
        ],
        sections=[{"title": "断码明细", **table(["SPU", "颜色", "尺码", "断码率", "等级", "建议"], rows)}],
        warnings=[] if auto_push else ["dry_run=true：断码告警已落库，未推送飞书。"],
        actions=[action("P0", "催办高断码SKU补货", "商品运营", "今日 18:00")],
        data_sources=["db"],
    )


def promotion_config(ctx: dict) -> dict:
    rows = [
        ["F1001", "¥329", "¥279", "8.5 折", "59.1%", "通过"],
        ["F1003", "¥269", "¥229", "8.5 折", "52.8%", "通过"],
        ["F1006", "¥239", "¥199", "8.3 折", "52.8%", "补货后生效"],
    ]
    return make_result(
        ctx,
        title="服饰冬季促销活动配置",
        label="可执行",
        summary="折后毛利率均高于 50%，F1006 需补货到仓后生效。",
        metrics=[metric("活动商品", "3 款", "主推款"), metric("折扣", "8.5 折", "会员可叠加"), metric("毛利风险", "0 项", "阈值 25%")],
        sections=[
            {"title": "价格校验", **table(["SKU", "原价", "活动价", "折扣", "毛利率", "结果"], rows)},
            {"title": "活动配置", **code_block("json", '{"name":"冬日上新专场","type":"DISCOUNT","discount":8.5,"stock_guard":20,"channels":["tmall","douyin"]}')},
        ],
        actions=[action("P0", "导入活动配置并测试下单", "商品运营", "今日 20:00")],
    )


def shop_overview(ctx: dict) -> dict:
    total_gmv = sum(c["gmv"] for c in TRAFFIC)
    rows = [[c["channel"], fmt_num(c["visitors"]), fmt_num(c["orders"]), fmt_money(c["gmv"]), f"{c['cr']}%", c["change"]] for c in TRAFFIC]
    return make_result(
        ctx,
        title="服饰店铺经营概览",
        label="整体增长",
        summary="小红书渠道增速 31.4%，搜索仍是 GMV 基本盘；外套类目贡献最高。",
        metrics=[metric("GMV", fmt_money(total_gmv), "+14.2%"), metric("访客", "91,800", "+11.6%"), metric("转化率", "3.46%", "+0.28pp")],
        sections=[{"title": "渠道表现", **table(["渠道", "访客", "订单", "GMV", "转化率", "环比"], rows)}],
        actions=[action("P1", "复盘小红书转化链路", "内容运营 / 数据投放运营", "本周五")],
    )


TASKS = [
    TaskDefinition("goods-status", "商品上下架管理", "goods", "goods:write", "按尺码库存校验商品上下架动作", "把 F1006 上架，先补齐库存", ("上下架", "上架", "下架", "商品状态"), goods_status),
    TaskDefinition("inventory-alert", "库存监控与预警", "goods", "stock:read", "按可售天数与安全库存生成补货预警", "监控库存，预测缺货风险", ("库存", "补货", "缺货", "预警"), inventory_alert),
    TaskDefinition("size-break-alert", "尺码断码监控", "goods", "stock:read", "监控主推款尺码断码率并生成补货建议", "检查尺码断码风险", ("断码", "尺码", "缺码"), size_break_alert),
    TaskDefinition("promotion-config", "价格与促销活动配置", "goods", "promo:write", "校验折后毛利并生成促销配置", "配置 8.5 折促销活动", ("促销", "优惠", "折扣", "满减"), promotion_config),
    TaskDefinition("shop-overview", "店铺数据概览", "goods", "shop:read", "汇总 GMV、流量、转化与商品结构", "看一下店铺数据概览", ("概览", "店铺数据", "经营看板"), shop_overview),
]
