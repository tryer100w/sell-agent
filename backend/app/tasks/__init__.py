"""任务注册表：汇总所有服饰运营岗位的任务定义。"""

from .content import TASKS as CONTENT_TASKS
from .goods import TASKS as GOODS_TASKS
from .growth import TASKS as GROWTH_TASKS
from .selection import TASKS as SELECTION_TASKS
from .service import TASKS as SERVICE_TASKS

ALL_TASKS = [
    *SELECTION_TASKS,
    *GOODS_TASKS,
    *CONTENT_TASKS,
    *SERVICE_TASKS,
    *GROWTH_TASKS,
]
