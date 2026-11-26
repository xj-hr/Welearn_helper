"""任务配置：与 UI 契约字段对齐，不依赖 Qt。"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import List


class TaskMode(str, Enum):
    ACCURACY = "accuracy"
    TIME = "time"


@dataclass(frozen=True)
class RangeParam:
    """固定值或随机区间的参数。对应脚本中的 “30” 与 “10,30” 两种输入。"""

    mode: str = "fixed"
    fixed: int = 100
    minimum: int = 70
    maximum: int = 100

    def sample(self, rng: random.Random) -> int:
        if self.mode == "random":
            return rng.randint(self.minimum, self.maximum)
        return self.fixed


@dataclass
class TaskConfig:
    username: str
    password: str
    mode: TaskMode
    course_id: str
    course_name: str = ""
    unit_index: int = 0
    chapter_ids: List[str] = field(default_factory=list)
    skip_completed: bool = False
    accuracy: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=100, minimum=70, maximum=100)
    )
    duration: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=30, minimum=10, maximum=30)
    )

    def validate(self) -> List[str]:
        """返回错误文案列表；空列表表示通过。规则与配置页保持一致。"""
        errors: List[str] = []

        username = (self.username or "").strip()
        if not username:
            errors.append("请输入用户名")
        elif len(username) > 64:
            errors.append("用户名不超过 64 个字符")

        password = self.password or ""
        if not password:
            errors.append("请输入密码")
        elif len(password) > 128:
            errors.append("密码不超过 128 个字符")

        if not str(self.course_id or "").strip():
            errors.append("未选择课程")

        if self.unit_index < 0:
            errors.append("单元序号非法")

        errors.extend(_validate_range(self.accuracy, "正确率", 0, 100))
        errors.extend(_validate_range(self.duration, "时长", 1, 86400))
        return errors


def _validate_range(param: RangeParam, label: str, low: int, high: int) -> List[str]:
    if param.mode not in ("fixed", "random"):
        return ["%s模式非法" % label]
    if param.mode == "fixed":
        if not low <= param.fixed <= high:
            return ["%s取值范围 %d–%d" % (label, low, high)]
        return []
    if not low <= param.minimum <= high or not low <= param.maximum <= high:
        return ["%s取值范围 %d–%d" % (label, low, high)]
    if param.minimum > param.maximum:
        return ["%s下限不能大于上限" % label]
    return []
