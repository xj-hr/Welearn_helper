"""模拟任务执行器。

模拟执行器不发起任何网络请求，只按状态机产生事件流，
用于验证 UI 的状态联动、进度与日志渲染。
"""

from __future__ import annotations

import random

from PySide6.QtCore import QThread, Signal

from .contract import ChapterRecord, Summary, TaskConfig, TaskMode, TaskState, mask_username


class SimulatedRunner(QThread):
    state_changed = Signal(object)
    log_emitted = Signal(str, str, str)
    progress_changed = Signal(int, int)
    chapter_updated = Signal(object)
    summary_ready = Signal(object)

    def __init__(self, config: TaskConfig, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self._pause_requested = False
        self._stop_requested = False

    def request_pause(self) -> None:
        self._pause_requested = True

    def request_resume(self) -> None:
        self._pause_requested = False

    def request_stop(self) -> None:
        self._stop_requested = True

    # ---- 线程主体 ----

    def run(self) -> None:
        try:
            self._execute()
        except Exception as exc:  # 模拟层兜底，避免线程静默死亡
            self.log_emitted.emit("error", "任务", f"模拟任务异常：{exc}")
            self.state_changed.emit(TaskState.FAILED)
        finally:
            self._pause_requested = False

    def _execute(self) -> None:
        config = self._config
        self.state_changed.emit(TaskState.STARTING)
        self.log_emitted.emit("info", "登录", f"正在登录账号 {mask_username(config.username)}")

        if not self._sleep(700):
            self._finish_cancelled()
            return
        self.log_emitted.emit("success", "登录", "登录成功")

        if not self._sleep(400):
            self._finish_cancelled()
            return
        self.log_emitted.emit("info", "课程", f"已获取课程：{config.course_name}（骨架示例数据）")

        chapters = self._build_chapters()
        total = len(chapters)
        self.progress_changed.emit(0, total)

        if not self._checkpoint():
            self._finish_cancelled()
            return
        self.state_changed.emit(TaskState.RUNNING)
        self.log_emitted.emit(
            "info",
            "任务",
            f"开始执行：{config.mode.label} · {config.unit_label} · "
            f"{'正确率' if config.mode is TaskMode.ACCURACY else '时长'} "
            f"{config.current_param().describe()}",
        )

        succeeded = 0
        failed = 0
        errors: list[str] = []

        for index, name in enumerate(chapters, start=1):
            if not self._checkpoint():
                self._finish_cancelled()
                return

            self.chapter_updated.emit(ChapterRecord(name=name, status="running"))
            self.log_emitted.emit("info", "章节", f"开始：{name}")

            duration_ms = random.randint(500, 1100)
            if not self._sleep(duration_ms):
                self.chapter_updated.emit(
                    ChapterRecord(name=name, status="cancelled", duration_ms=duration_ms, detail="已停止")
                )
                self._finish_cancelled()
                return

            if random.random() < 0.12:
                detail = "学习数据不正确"
                self.chapter_updated.emit(
                    ChapterRecord(name=name, status="failed", duration_ms=duration_ms, detail=detail)
                )
                self.log_emitted.emit("error", "章节", f"失败：{name} · {detail}")
                failed += 1
                errors.append(name)
            else:
                self.chapter_updated.emit(
                    ChapterRecord(name=name, status="success", duration_ms=duration_ms)
                )
                self.log_emitted.emit("success", "章节", f"成功：{name}")
                succeeded += 1

            self.progress_changed.emit(index, total)

        summary = Summary(succeeded=succeeded, failed=failed, errors=errors)
        self.summary_ready.emit(summary)
        level = "success" if failed == 0 else "warning"
        self.log_emitted.emit("info", "任务", f"运行摘要：成功 {succeeded}，失败 {failed}")
        self.log_emitted.emit(level, "任务", "任务结束")
        self.state_changed.emit(TaskState.COMPLETED)

    # ---- 内部辅助 ----

    def _build_chapters(self) -> list[str]:
        sections = ["Listening", "Reading", "Vocabulary", "Writing", "Quiz"]
        if self._config.unit_index == 0:
            units = range(1, 4)
        else:
            units = [self._config.unit_index]
        return [f"Unit {unit} {section}" for unit in units for section in sections]

    def _sleep(self, ms: int) -> bool:
        """分片睡眠，期间响应停止请求。返回 False 表示被停止。"""
        remaining = ms
        while remaining > 0:
            if self._stop_requested:
                return False
            chunk = min(50, remaining)
            self.msleep(chunk)
            remaining -= chunk
        return not self._stop_requested

    def _checkpoint(self) -> bool:
        """章节边界检查：处理停止与协作式暂停。"""
        if self._stop_requested:
            return False
        if not self._pause_requested:
            return True

        self.state_changed.emit(TaskState.PAUSED)
        self.log_emitted.emit("warning", "任务", "已在章节边界暂停")
        while self._pause_requested and not self._stop_requested:
            self.msleep(100)
        if self._stop_requested:
            return False

        self.log_emitted.emit("info", "任务", "已恢复运行")
        self.state_changed.emit(TaskState.RUNNING)
        return True

    def _finish_cancelled(self) -> None:
        self.log_emitted.emit("warning", "任务", "任务已被用户停止")
        self.state_changed.emit(TaskState.CANCELLED)
