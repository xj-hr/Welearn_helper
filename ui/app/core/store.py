"""任务状态存储：页面之间共享的唯一数据源。"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Optional

from PySide6.QtCore import QObject, Signal

from .contract import ChapterRecord, LogRecord, Summary, TaskConfig, TaskState


class TaskStore(QObject):
    state_changed = Signal(object)
    config_changed = Signal(object)
    log_added = Signal(object)
    log_trimmed = Signal(object)
    logs_cleared = Signal()
    chapters_reset = Signal()
    chapter_updated = Signal(object)
    progress_changed = Signal(int, int)
    summary_ready = Signal(object)
    queue_changed = Signal()

    MAX_LOGS = 5000

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.state: TaskState = TaskState.IDLE
        self.config = TaskConfig()
        self.logs: list[LogRecord] = []
        self.chapters: list[ChapterRecord] = []
        self.queue: list[TaskConfig] = []
        self.started_at: Optional[datetime] = None
        self.done = 0
        self.total = 0

    def set_config(self, config: TaskConfig) -> None:
        self.config = config
        self.config_changed.emit(config)

    def set_state(self, state: TaskState) -> None:
        if self.state is state:
            return
        self.state = state
        if state is TaskState.RUNNING and self.started_at is None:
            self.started_at = datetime.now()
        self.state_changed.emit(state)

    def add_log(self, level: str, source: str, message: str) -> None:
        record = LogRecord(datetime.now(), level, source, message)
        self.logs.append(record)
        if len(self.logs) > self.MAX_LOGS:
            dropped = self.logs.pop(0)
            self.log_trimmed.emit(dropped)
        self.log_added.emit(record)

    def clear_logs(self) -> None:
        self.logs.clear()
        self.logs_cleared.emit()

    def remove_logs(self, records: list) -> None:
        """按对象身份移除日志，保留未命中的其他记录。"""
        keys = {id(record) for record in records}
        if not keys:
            return
        kept = [record for record in self.logs if id(record) not in keys]
        if len(kept) == len(self.logs):
            return
        self.logs = kept
        self.logs_cleared.emit()

    @staticmethod
    def _chapter_key(record: ChapterRecord) -> str:
        return record.chapter_id or record.name

    def upsert_chapter(self, record: ChapterRecord) -> None:
        key = self._chapter_key(record)
        for index, existing in enumerate(self.chapters):
            if self._chapter_key(existing) == key:
                self.chapters[index] = record
                break
        else:
            self.chapters.append(record)
        self.chapter_updated.emit(record)

    def set_progress(self, done: int, total: int) -> None:
        self.done = done
        self.total = total
        self.progress_changed.emit(done, total)

    def set_summary(self, summary: Summary) -> None:
        self.summary_ready.emit(summary)

    # ---- 任务队列 ----

    def enqueue(self, config: TaskConfig) -> None:
        self.queue.append(copy.deepcopy(config))
        self.queue_changed.emit()

    def remove_queue(self, index: int) -> None:
        if 0 <= index < len(self.queue):
            del self.queue[index]
            self.queue_changed.emit()

    def clear_queue(self) -> None:
        if not self.queue:
            return
        self.queue.clear()
        self.queue_changed.emit()

    def pop_queue(self) -> Optional[TaskConfig]:
        if not self.queue:
            return None
        config = self.queue.pop(0)
        self.queue_changed.emit()
        return config

    def reset_run(self) -> None:
        self.logs.clear()
        self.chapters.clear()
        self.started_at = None
        self.done = 0
        self.total = 0
        self.logs_cleared.emit()
        self.chapters_reset.emit()
        self.progress_changed.emit(0, 0)
