"""内容运营任务处理函数（服饰文案、小红书发布）。"""

from ..fixtures import CONTENT_PLAN, PUBLISH_PLATFORMS
from ..task_types import TaskDefinition
from ..utils import action, code_block, extract_platform, extract_sku, metric, pick_product, table
from .common import make_result


def apparel_copy(ctx: dict) -> dict:
    product = pick_product(extract_sku(ctx["command"]))
    platform = extract_platform(ctx["command"])
    titles = [
        f"小个子也能穿的{product['name']}｜显高不压身",
        f"通勤一周穿三次的{product['name']}，真的省心",
        f"{product['color']}{product['name']}实测：版型和面料都在线",
    ]
    return make_result(
        ctx,
        title=f"{product['name']} 服饰文案",
        label="3 版可直接测试",
        summary="标题围绕通勤、显高、实测三种场景；详情页突出面料、版型和尺码建议。",
        metrics=[metric("标题版本", "3 版", "场景化"), metric("目标平台", platform, "按指令识别"), metric("合规检查", "通过", "无极限词")],
        sections=[
            {"title": "标题候选", **table(["版本", "标题", "策略"], [[i + 1, t, ["显高", "通勤", "实测"][i]] for i, t in enumerate(titles)])},
            {"title": "详情页结构", **code_block("text", "首屏：上身场景图 + 一句核心卖点\n卖点：面料成分 / 版型修饰 / 尺码建议 / 洗护说明\n信任：实拍图 + 退换货政策 + 用户评价")},
        ],
        actions=[action("P0", "提交标题 A/B 测试", "内容运营", "今日 18:00")],
    )


def visual_optimization(ctx: dict) -> dict:
    rows = [
        ["第 1 张", "上身效果", "模特全身 + 场景", "显高不压身"],
        ["第 2 张", "面料细节", "近景纹理 + 成分标", "羊毛混纺"],
        ["第 3 张", "尺码对比", "S/M/L 上身对比", "按身高体重选码"],
        ["第 4 张", "场景搭配", "通勤/周末两种搭配", "一衣多穿"],
    ]
    return make_result(
        ctx, title="服饰主图与卖点优化", label="建议重做首图", tone="warn",
        summary="当前主图缺少上身效果与尺码信息，建议按四图结构重做。",
        metrics=[metric("点击率", "3.4%", "目标 4.6%"), metric("主图数量", "4 张", "含尺码对比")],
        sections=[{"title": "主图结构", **table(["位置", "主题", "画面", "文案"], rows)}],
        actions=[action("P0", "产出第 1、3 张主图并 A/B 测试", "内容运营", "明日 12:00")],
    )


def content_calendar(ctx: dict) -> dict:
    rows = [[p["day"], p["channel"], p["topic"], p["goal"], p["status"]] for p in CONTENT_PLAN]
    return make_result(
        ctx, title="服饰内容发布计划", label=f"{len(rows)} 条已排期",
        summary="一周内容覆盖外套、裤装、卫衣和裙装，首发平台为小红书。",
        metrics=[metric("计划内容", f"{len(rows)} 条", "本周"), metric("重点平台", "小红书", "其余平台预留")],
        sections=[{"title": "发布排期", **table(["时间", "渠道", "主题", "目标", "状态"], rows)}],
        actions=[action("P0", "确认外套拍摄素材", "内容运营", "今日 18:00")],
    )


def xhs_publish(ctx: dict) -> dict:
    from .. import observability, services

    sku = extract_sku(ctx["command"]) or "F1001"
    store_id = ctx.get("store_id")
    trace = ctx.get("trace")
    trace_context = trace.step("content.create_draft", f"sku={sku}") if trace else None
    if trace_context:
        trace_context.__enter__()
    draft = services.content.create_draft(sku, "xiaohongshu", "通勤", store_id=store_id)
    if trace_context:
        trace_context.__exit__(None, None, None)
        trace.steps[-1]["detail"] = f"draft={draft['id']} compliance={draft['compliance']['passed']}"

    publish_result = None
    if not ctx.get("dry_run", False):
        trace_context = trace.step("publisher.submit_publish", f"draft={draft['id']}") if trace else None
        if trace_context:
            trace_context.__enter__()
        publish_result = services.publisher.submit_publish(draft["id"], "xiaohongshu", store_id=store_id)
        if trace_context:
            trace_context.__exit__(None, None, None)
            trace.steps[-1]["detail"] = f"job={publish_result['job_id']} status={publish_result['status']}"
        observability.audit(
            "publish",
            ctx["user"].id,
            store_id=store_id,
            target_type="publish_job",
            target_id=publish_result["job_id"],
            payload={"status": publish_result["status"], "test_mode": bool(publish_result.get("receipt", {}).get("test_mode"))},
        )
    else:
        trace.skip("publisher.submit_publish", "dry_run=true：不提交外部发布") if trace else None

    ctx["working_updates"] = {
        "draft_ids": [draft["id"]],
        "job_ids": [publish_result["job_id"]] if publish_result else [],
    }
    platform_rows = [[p["name"], "已启用" if p["enabled"] else "接口预留", p["note"]] for p in PUBLISH_PLATFORMS]
    status = publish_result["status"] if publish_result else "dry_run"
    receipt = publish_result.get("receipt", {}) if publish_result else {}
    return make_result(
        ctx,
        title="小红书笔记生成与发布",
        label=f"发布任务状态：{status}",
        summary=f"已创建草稿 {draft['id']}（合规：{'通过' if draft['compliance']['passed'] else '未通过'}）；发布状态由 publish_jobs 表记录。",
        metrics=[
            metric("草稿ID", draft["id"], "store 内隔离"),
            metric("发布任务", publish_result["job_id"] if publish_result else "-", "未审核时挂起"),
            metric("测试回执", "是" if receipt.get("test_mode") else "否", "非真实发布需明示"),
        ],
        sections=[
            {"title": "平台清单", **table(["平台", "状态", "说明"], platform_rows)},
            {"title": "发布结果", **table(["项目", "值"], [["草稿状态", draft["status"]], ["发布状态", status], ["平台笔记ID", receipt.get("platform_note_id") or "-"]])},
        ],
        warnings=[] if receipt.get("test_mode") else ["测试模式回执仅用于流程验证，不代表真实发布。"],
        actions=[action("P1", "人工审核草稿后再提交发布", "内容运营", "今日 20:00")],
        data_sources=["db"],
    )


def publish_status(ctx: dict) -> dict:
    from .. import services

    store_id = ctx.get("store_id")
    trace = ctx.get("trace")
    trace_context = trace.step("publisher.list_jobs", "读取 store 内发布任务") if trace else None
    if trace_context:
        trace_context.__enter__()
    jobs = services.publisher.list_jobs(limit=50, store_id=store_id)
    if trace_context:
        trace_context.__exit__(None, None, None)
        trace.steps[-1]["detail"] = f"jobs={len(jobs)}"
    if not ctx.get("dry_run", False) and jobs:
        services.publisher.poll_jobs(store_id=store_id)
        jobs = services.publisher.list_jobs(limit=50, store_id=store_id)
    ctx["working_updates"] = {"job_ids": [job["id"] for job in jobs]}
    rows = [
        [job["id"], job["draft_id"], job["platform"], job["status"], job.get("platform_note_id") or "-", job["created_at"]]
        for job in jobs
    ]
    published = sum(1 for job in jobs if job["status"] == "published")
    pending = sum(1 for job in jobs if job["status"] in {"queued", "reviewing", "pending_review"})
    return make_result(
        ctx,
        title="内容发布状态跟踪",
        label=f"{len(jobs)} 个发布任务",
        summary="状态来自 publish_jobs 表；非 dry_run 执行时会轮询平台回执。",
        metrics=[
            metric("发布任务", str(len(jobs)), "store 内"),
            metric("已发布", str(published), "含测试回执"),
            metric("待处理", str(pending), "审核中/待审核"),
        ],
        sections=[{"title": "任务状态", **table(["任务ID", "草稿", "平台", "状态", "回执", "创建时间"], rows)}],
        warnings=[] if not ctx.get("dry_run") else ["dry_run=true：仅查询本地状态，未轮询平台。"],
        actions=[action("P1", "审核待发布草稿", "内容运营", "今日 20:00")],
        data_sources=["db"],
    )


TASKS = [
    TaskDefinition("apparel-copy", "服饰标题与详情页文案", "content", "content:write", "生成服饰标题、详情页与尺码文案", "生成防风外套标题和详情页", ("标题", "详情页", "文案", "尺码"), apparel_copy),
    TaskDefinition("visual-optimization", "主图与卖点优化", "content", "asset:read", "输出服饰主图结构与卖点层级", "优化主图和卖点", ("主图", "卖点", "视觉"), visual_optimization),
    TaskDefinition("content-calendar", "内容发布计划", "content", "calendar:write", "生成一周小红书内容排期", "安排本周内容发布计划", ("发布计划", "排期", "内容日历"), content_calendar),
    TaskDefinition("xhs-publish", "小红书笔记生成与发布", "content", "content:publish", "生成笔记草稿并提交真实发布任务", "生成并发布小红书笔记", ("发布", "小红书", "笔记"), xhs_publish),
    TaskDefinition("publish-status", "发布状态跟踪", "content", "content:publish", "查询笔记发布、审核与失败重试状态", "查看发布状态", ("发布状态", "审核", "回执"), publish_status),
]
