"""客服运营任务处理函数（服饰尺码、退换货、物流、口碑）。"""

from ..fixtures import FAQS, ORDERS, REVIEWS
from ..task_types import TaskDefinition
from ..utils import action, code_block, extract_order_id, extract_question, metric, pick_order, table, text_block
from .common import make_result


def faq_reply(ctx: dict) -> dict:
    question = extract_question(ctx["command"]).replace("问：", "").replace("问题：", "")
    cleaned = question.replace("？", "").replace("?", "")
    faq = FAQS[0]
    for item in FAQS:
        key = item["question"].replace("？", "")
        if key in cleaned or cleaned in key:
            faq = item
            break
    return make_result(
        ctx,
        title="服饰客服咨询自动应答",
        label="可直接发送",
        summary=f"知识库命中 {faq['source']}，话术已按服饰尺码与退换货政策校验。",
        metrics=[metric("识别意图", faq["question"], "置信度 94%"), metric("首次响应", "38 秒", "低于 60 秒目标")],
        sections=[
            {"title": "推荐回复", **text_block([faq["answer"]])},
            {"title": "知识库记录", **code_block("json", f'{{"source":"{faq["source"]}","question":"{faq["question"]}"}}')},
        ],
        actions=[action("P0", "发送话术并标记会话已解决", "客服运营", "即时")],
    )


def order_tracking(ctx: dict) -> dict:
    order = pick_order(extract_order_id(ctx["command"]))
    rows = [
        ["商品", order["name"]], ["状态", order["status"]], ["承运商", order["carrier"]],
        ["运单号", order["tracking"]], ["预计送达", order["eta"]], ["售后事项", order["issue"]],
    ]
    return make_result(
        ctx,
        title=f"订单 {order['id']} 查询结果",
        label=order["status"],
        tone="good" if order["issue"] == "无" else "warn",
        summary="物流正常。" if order["issue"] == "无" else f"存在售后事项：{order['issue']}，需主动跟进。",
        metrics=[metric("承运商", order["carrier"], "官方接口同步"), metric("运单号", order["tracking"], "可复制")],
        sections=[{"title": "订单信息", **table(["字段", "值"], rows)}],
        actions=[action("P0", "发送物流进度" if order["issue"] == "无" else "创建售后工单", "客服运营", "2 小时内")],
    )


def after_sales_ticket(ctx: dict) -> dict:
    order = pick_order(extract_order_id(ctx["command"]))
    reason = "色差 / 尺码不符" if "色差" in ctx["command"] or "尺码" in ctx["command"] else (order["issue"] if order["issue"] != "无" else "换货")
    rows = [
        ["工单类型", reason], ["SLA", "2 小时首响 / 24 小时方案"],
        ["建议补偿", "¥20 券 + 运费险"], ["升级条件", "2 小时未响应转主管"],
    ]
    return make_result(
        ctx,
        title=f"售后工单 {order['id'][-6:]}",
        label="2 小时内联系",
        tone="warn",
        summary="服饰售后优先核实尺码表与实拍差异，避免简单归因于用户。",
        metrics=[metric("工单类型", reason, "P1"), metric("SLA", "2h / 24h", "超时升级")],
        sections=[{"title": "工单参数", **table(["字段", "值"], rows)}],
        warnings=["涉及补偿金额需先核实订单与凭证。"],
        actions=[action("P0", "联系客户确认换货或退款方案", "客服运营", "2 小时内")],
    )


def negative_review(ctx: dict) -> dict:
    rows = [[r["id"], r["sku"], f"{r['rating']} 星", r["tag"], r["risk"], r["text"]] for r in REVIEWS]
    return make_result(
        ctx,
        title="服饰差评风险预警",
        label="需 24h 内处理",
        tone="danger",
        summary="尺码、色差和版型预期是主要风险来源，需同步修正详情页尺码表与实拍图。",
        metrics=[metric("风险评价", "3 条", "2 高风险"), metric("主要标签", "尺码/色差", "占 66%")],
        sections=[{"title": "风险明细", **table(["ID", "SKU", "评分", "标签", "风险", "内容"], rows)}],
        actions=[action("P0", "联系 3 位客户并完成补偿确认", "客服运营", "今日 22:00"), action("P1", "修正尺码表与实拍图", "内容运营", "明日 12:00")],
    )


TASKS = [
    TaskDefinition("faq-reply", "常见问题自动应答", "service", "faq:write", "识别服饰尺码、物流和退换货咨询并生成话术", "问：尺码怎么选？", ("常见", "应答", "话术", "尺码", "退换货"), faq_reply),
    TaskDefinition("order-tracking", "订单与物流查询", "service", "order:read", "按订单号返回服饰订单状态与物流信息", "查订单 O20261210001 的物流", ("物流", "订单", "快递", "运单"), order_tracking),
    TaskDefinition("after-sales-ticket", "售后工单处理", "service", "ticket:write", "处理尺码不符、色差和退换货售后工单", "处理 O20261208042 的色差售后", ("售后", "工单", "退货", "退款", "换货"), after_sales_ticket),
    TaskDefinition("negative-review", "差评预警与跟进", "service", "review:read", "识别尺码与色差类高风险评价", "处理差评预警", ("差评", "评价", "口碑", "跟进"), negative_review),
]
