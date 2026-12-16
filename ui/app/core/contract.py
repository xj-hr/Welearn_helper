"""UI 与业务层共用的数据契约。

字段定义对齐 docs/ui-architecture.md 第 7 节的 sidecar 协议。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class TaskMode(str, Enum):
    ACCURACY = "accuracy"
    TIME = "time"

    @property
    def label(self) -> str:
        return "完成度与正确率" if self is TaskMode.ACCURACY else "学习时长"


class TaskState(str, Enum):
    IDLE = "idle"
    READY = "ready"
    STARTING = "starting"
    RUNNING = "running"
    PAUSING = "pausing"
    PAUSED = "paused"
    STOPPING = "stopping"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return _STATE_LABELS[self]


_STATE_LABELS = {
    TaskState.IDLE: "空闲",
    TaskState.READY: "就绪",
    TaskState.STARTING: "启动中",
    TaskState.RUNNING: "运行中",
    TaskState.PAUSING: "暂停请求中",
    TaskState.PAUSED: "已暂停",
    TaskState.STOPPING: "停止中",
    TaskState.COMPLETED: "已完成",
    TaskState.FAILED: "异常",
    TaskState.CANCELLED: "已停止",
}

STATE_TONE = {
    TaskState.IDLE: "idle",
    TaskState.READY: "ready",
    TaskState.STARTING: "info",
    TaskState.RUNNING: "running",
    TaskState.PAUSING: "warning",
    TaskState.PAUSED: "warning",
    TaskState.STOPPING: "warning",
    TaskState.COMPLETED: "success",
    TaskState.FAILED: "danger",
    TaskState.CANCELLED: "idle",
}

ACTIVE_STATES = frozenset(
    {
        TaskState.STARTING,
        TaskState.RUNNING,
        TaskState.PAUSING,
        TaskState.PAUSED,
        TaskState.STOPPING,
    }
)

EDITABLE_STATES = frozenset(
    {
        TaskState.IDLE,
        TaskState.READY,
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    }
)


@dataclass
class RangeParam:
    """固定值或随机区间的参数。对应脚本中的“30”与“10,30”两种输入。"""

    mode: str = "fixed"
    fixed: int = 100
    minimum: int = 70
    maximum: int = 100

    def describe(self) -> str:
        if self.mode == "random":
            return f"{self.minimum}–{self.maximum}（随机）"
        return f"{self.fixed}（固定）"


@dataclass
class TaskConfig:
    username: str = ""
    password: str = ""
    mode: TaskMode = TaskMode.ACCURACY
    course_id: str = ""
    course_name: str = ""
    unit_index: int = 0
    chapter_ids: list[str] = field(default_factory=list)
    skip_completed: bool = False
    accuracy: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=100, minimum=70, maximum=100)
    )
    duration: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=30, minimum=10, maximum=30)
    )

    @property
    def unit_label(self) -> str:
        return "全部单元" if self.unit_index == 0 else f"Unit {self.unit_index}"

    def current_param(self) -> RangeParam:
        return self.accuracy if self.mode is TaskMode.ACCURACY else self.duration


@dataclass
class LogRecord:
    ts: datetime
    level: str
    source: str
    message: str


@dataclass
class ChapterRecord:
    name: str
    status: str = "pending"
    duration_ms: Optional[int] = None
    detail: str = ""
    chapter_id: str = ""


@dataclass
class Summary:
    succeeded: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)
    way1_succeeded: int = 0
    way1_failed: int = 0
    way2_succeeded: int = 0
    way2_failed: int = 0


def mask_username(username: str) -> str:
    """用户名脱敏：保留首尾字符，长度不足 3 时整体替换。"""
    name = username.strip()
    if not name:
        return "未配置"
    if len(name) <= 3:
        return "***"
    return f"{name[0]}***{name[-1]}"
