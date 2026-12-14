"""Step 1：服饰岗位任务引擎单元测试。"""

import pytest

from backend.app.task_engine import (
    execute_task,
    get_task,
    infer_task,
    role_permission_summary,
    tasks_for_role,
)
from backend.app.tasks import ALL_TASKS
from backend.app.utils import (
    extract_budget,
    extract_discount,
    extract_order_id,
    extract_sku,
)

EXPECTED_ROLE_COUNTS = {
    "selection": 4,
    "goods": 5,
    "content": 5,
    "service": 4,
    "growth": 6,
}

REQUIRED_RESULT_FIELDS = {
    "title", "subtitle", "verdict", "metrics", "sections",
    "warnings", "actions", "trace", "confidence",
}


def test_task_registry_size_and_unique_ids():
    assert len(ALL_TASKS) == 24
    assert len({task.id for task in ALL_TASKS}) == 24


@pytest.mark.parametrize("role_id,expected_count", EXPECTED_ROLE_COUNTS.items())
def test_each_role_has_expected_task_count(role_id, expected_count):
    assert len(tasks_for_role(role_id)) == expected_count
    assert len(role_permission_summary(role_id)["tasks"]) == expected_count


def test_all_example_commands_execute_successfully():
    for task in ALL_TASKS:
        payload = execute_task(role_id=task.role, command=task.example, task_id=task.id)
        assert payload["ok"] is True, f"{task.name}: {payload.get('error')}"
        assert REQUIRED_RESULT_FIELDS.issubset(payload["result"].keys())
        assert payload["result"]["task_id"] == task.id


@pytest.mark.parametrize(
    "role_id,command,expected_task_id",
    [
        ("selection", "把京东商品同步一下", "market-sync"),
        ("goods", "把 F1006 上架", "goods-status"),
        ("goods", "配置 7折促销", "promotion-config"),
        ("content", "生成小红书笔记并发布", "xhs-publish"),
        ("service", "查订单 O20261208042", "order-tracking"),
        ("growth", "生成本周经营报告", "weekly-report"),
        ("growth", "创建 2万预算广告计划", "campaign-create"),
    ],
)
def test_natural_language_variants_are_recognized(role_id, command, expected_task_id):
    inferred = infer_task(command)
    assert inferred.id == expected_task_id
    payload = execute_task(role_id=role_id, command=command)
    assert payload["ok"] is True
    assert payload["result"]["task_id"] == expected_task_id


def test_parameter_extraction():
    assert extract_sku("为 F1001 生成标题") == "F1001"
    assert extract_order_id("查 O20261210001 物流") == "O20261210001"
    assert extract_budget("创建 2000 元预算计划") == 2000
    assert extract_budget("创建 2 万预算计划") == 20000
    assert extract_discount("配置 8.5 折活动") == 8.5


def test_cross_role_task_is_denied():
    payload = execute_task(role_id="content", command="生成周报")
    assert payload["ok"] is False
    assert payload["denied"] is True
    assert payload["error_code"] == "TASK_FORBIDDEN"
    assert "数据投放运营" in payload["error"]


def test_explicit_task_id_also_enforces_permission():
    payload = execute_task(role_id="selection", command="做一次分析", task_id="weekly-report")
    assert payload["ok"] is False
    assert payload["denied"] is True
    assert payload["error_code"] == "TASK_FORBIDDEN"


def test_empty_command_and_invalid_role():
    empty = execute_task(role_id="goods", command="")
    invalid = execute_task(role_id="unknown", command="监控库存")
    assert empty["error_code"] == "EMPTY_COMMAND"
    assert invalid["error_code"] == "INVALID_ROLE"


def test_unrecognized_command():
    payload = execute_task(role_id="goods", command="今天天气怎么样")
    assert payload["ok"] is False
    assert payload["error_code"] == "TASK_UNRECOGNIZED"


def test_get_task_returns_registered_task():
    task = get_task("inventory-alert")
    assert task is not None
    assert task.role == "goods"
