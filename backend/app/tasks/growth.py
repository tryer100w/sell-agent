"""数据投放运营任务处理函数（分析 + 广告 ROI）。"""

from ..fixtures import CAMPAIGNS, COMPETITORS, FUNNEL, TRAFFIC
from ..task_types import TaskDefinition
from ..utils import action, code_block, extract_budget, fmt_money, fmt_num, fmt_pct, metric, table
from .common import make_result


def traffic_summary(ctx: dict) -> dict:
    total_gmv = sum(c["gmv"] for c in TRAFFIC)
    rows = [[c["channel"], fmt_num(c["visitors"]), fmt_num(c["orders"]), fmt_money(c["gmv"]), f"{c['cr']}%", c["change"]] for c in TRAFFIC]
    return make_result(
        ctx, title="服饰销售与流量汇总", label="增长健康",
        summary="小红书渠道增速 31.4%，搜索仍贡献最高 GMV。",
        metrics=[metric("GMV", fmt_money(total_gmv), "+14.2%"), metric("访客", "91,800", "+11.6%")],
        sections=[{"title": "渠道明细", **table(["渠道", "访客", "订单", "GMV", "转化率", "环比"], rows)}],
    )


def funnel_analysis(ctx: dict) -> dict:
    rows = [[s["stage"], fmt_num(s["count"]), s["rate"]] for s in FUNNEL]
    return make_result(
        ctx, title="服饰转化漏斗诊断", label="瓶颈在加购环节", tone="warn",
        summary="点击到加购流失 82.7%，尺码不确定是主要顾虑，需强化尺码推荐。",
        metrics=[metric("整体转化率", "0.64%", "支付/曝光"), metric("点击→加购", "17.3%", "低于类目 22%")],
        sections=[{"title": "漏斗明细", **table(["环节", "人数", "环节转化率"], rows)}],
        actions=[action("P0", "上线尺码推荐组件", "商品运营", "明日 10:00")],
    )


def competitor_compare(ctx: dict) -> dict:
    rows = [[c["brand"], c["product"], fmt_money(c["price"]), fmt_num(c["sales_7d"]), f"{c['rating']} 分", c["advantage"]] for c in COMPETITORS]
    return make_result(
        ctx, title="服饰竞品对比", label="差异化机会明确",
        summary="我方在外套面料和尺码服务上有优势，竞品价格与内容声量领先。",
        metrics=[metric("对标竞品", "3 款", "核心品类"), metric("价格差距", "-¥30 ~ +¥30", "主流带")],
        sections=[{"title": "竞品矩阵", **table(["品牌", "商品", "竞品价", "7日销量", "评分", "优势"], rows)}],
    )


def weekly_report(ctx: dict) -> dict:
    gmv = sum(c["gmv"] for c in TRAFFIC)
    ad_gmv = sum(c["gmv"] for c in CAMPAIGNS)
    ad_spend = sum(c["spend"] for c in CAMPAIGNS)
    return make_result(
        ctx, title="服饰店铺周期经营报告", label="达成预期，风险可控",
        summary=f"本周 GMV {fmt_money(gmv)}，广告 ROAS {ad_gmv/ad_spend:.2f}；重点是外套补货和小红书放量。",
        metrics=[metric("GMV", fmt_money(gmv), "+14.2%"), metric("广告 ROAS", f"{ad_gmv/ad_spend:.2f}", "+0.36")],
        sections=[{"title": "核心结论", **code_block("text", "1. 小红书渠道贡献高增长\n2. 外套类目为 GMV 主力\n3. 断码与竞品降价为主要风险")}],
    )


def campaign_create(ctx: dict) -> dict:
    budget = extract_budget(ctx["command"]) or 1800
    rows = [
        ["核心词搜索", fmt_money(round(budget * 0.4)), "40%", "防风外套/阔腿裤"],
        ["小红书种草", fmt_money(round(budget * 0.3)), "30%", "达人实测"],
        ["人群重定向", fmt_money(round(budget * 0.2)), "20%", "加购未付"],
        ["测款探索", fmt_money(round(budget * 0.1)), "10%", "新素材"],
    ]
    return make_result(
        ctx, title=f"服饰广告计划（{fmt_money(budget)}）", label="可创建",
        summary="预算按 4:3:2:1 分配，优先搜索成交与小红书种草。",
        metrics=[metric("日预算", fmt_money(budget), "目标 ROAS ≥ 4.5"), metric("计划组", "4", "2 主力 + 2 探索")],
        sections=[{"title": "预算分配", **table(["分组", "预算", "占比", "定向"], rows)}],
    )


def roi_analysis(ctx: dict) -> dict:
    rows = [[c["name"], fmt_money(c["spend"]), fmt_money(c["gmv"]), f"{c['gmv']/c['spend']:.2f}", f"{c['ctr']}%"] for c in CAMPAIGNS]
    return make_result(
        ctx, title="投放 ROI 与优化建议", label="预算应向小红书迁移",
        summary="小红书达人计划 ROAS 8.16，万相台全店拉新 ROAS 2.25，建议削减低效计划。",
        metrics=[metric("整体 ROAS", "5.18", "健康线 4.0"), metric("最优计划", "小红书达人", "8.16")],
        sections=[{"title": "计划 ROI", **table(["计划", "消耗", "成交", "ROAS", "CTR"], rows)}],
        actions=[action("P0", "削减万相台预算 200 元并迁移至小红书", "数据投放运营", "今日 21:00")],
    )


TASKS = [
    TaskDefinition("traffic-summary", "销售与流量数据汇总", "growth", "data:read", "汇总渠道访客、订单与 GMV", "汇总本周销售和流量数据", ("销售", "流量", "汇总", "渠道"), traffic_summary),
    TaskDefinition("funnel-analysis", "转化漏斗分析", "growth", "funnel:read", "定位服饰转化漏斗瓶颈", "分析转化漏斗", ("漏斗", "转化", "流失"), funnel_analysis),
    TaskDefinition("competitor-compare", "竞品对比", "growth", "competitor:read", "从价格销量评分对标服饰竞品", "做一次竞品对比", ("竞品", "对比", "同行"), competitor_compare),
    TaskDefinition("weekly-report", "周期性经营报告", "growth", "report:write", "生成周度经营结论与行动清单", "生成本周经营报告", ("周报", "经营报告", "周期报告"), weekly_report),
    TaskDefinition("campaign-create", "广告计划与预算分配", "growth", "ads:write", "按预算生成服饰投放计划", "创建 2000 元预算广告计划", ("广告计划", "预算分配", "投放计划"), campaign_create),
    TaskDefinition("roi-analysis", "ROI 与优化建议", "growth", "ads:read", "分析 ROAS 并输出预算迁移建议", "分析广告 ROI", ("ROI", "ROAS", "投产", "优化建议"), roi_analysis),
]
