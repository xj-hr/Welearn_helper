"""事件契约：core 通过回调向上层报告进度与结果。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional

EventSink = Callable[[object], None]


LIFECYCLE_STARTED = "started"
LIFECYCLE_RUNNING = "running"
LIFECYCLE_PAUSING = "pausing"
LIFECYCLE_PAUSED = "paused"
LIFECYCLE_CANCELLING = "cancelling"
LIFECYCLE_CANCELLED = "cancelled"
LIFECYCLE_COMPLETED = "completed"
LIFECYCLE_FAILED = "failed"

CHAPTER_RUNNING = "running"
CHAPTER_SUCCESS = "success"
CHAPTER_FAILED = "failed"
CHAPTER_CANCELLED = "cancelled"
CHAPTER_SKIPPED = "skipped"

LOG_INFO = "info"
LOG_SUCCESS = "success"
LOG_WARNING = "warning"
LOG_ERROR = "error"
LOG_DEBUG = "debug"


@dataclass(frozen=True)
class LogEvent:
    level: str
    source: str
    message: str


@dataclass(frozen=True)
class LifecycleEvent:
    kind: str


@dataclass(frozen=True)
class ProgressEvent:
    done: int
    total: int


@dataclass(frozen=True)
class ChapterEvent:
    name: str
    status: str
    duration_ms: Optional[int] = None
    detail: str = ""
    chapter_id: str = ""
    executed: bool = True


@dataclass(frozen=True)
class SummaryEvent:
    succeeded: int = 0
    failed: int = 0
    errors: List[str] = field(default_factory=list)
    way1_succeeded: int = 0
    way1_failed: int = 0
    way2_succeeded: int = 0
    way2_failed: int = 0


def noop_sink(event: object) -> None:
    """默认事件接收器：丢弃全部事件。"""


def log_event(level: str, source: str, message: str) -> LogEvent:
    return LogEvent(level=level, source=source, message=message)
