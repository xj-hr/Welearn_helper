"""sidecar 子进程客户端。

负责进程生命周期、JSON Lines 编解码与事件分发；对外暴露与
``SimulatedRunner`` 相同的一组信号，便于主窗口直接替换执行器。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QProcess, Signal

from .contract import ChapterRecord, Summary, TaskConfig, TaskState

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SIDECAR = PROJECT_ROOT / "ui_sidecar.py"

TERMINAL_STATES = frozenset(
    {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}
)

EXIT_STATES = {
    0: TaskState.COMPLETED,
    2: TaskState.FAILED,
    3: TaskState.FAILED,
    4: TaskState.FAILED,
    5: TaskState.CANCELLED,
}


class SidecarClient(QObject):
    """既做课程/单元查询，也做任务执行器。"""

    courses_ready = Signal(list)
    units_ready = Signal(list)
    prep_failed = Signal(str, str)
    error_raised = Signal(str, str)

    state_changed = Signal(object)
    log_emitted = Signal(str, str, str)
    progress_changed = Signal(int, int)
    chapter_updated = Signal(object)
    summary_ready = Signal(object)
    finished = Signal(int)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._process: Optional[QProcess] = None
        self._buffer = b""
        self._stderr_tail: list[str] = []
        self._task_active = False
        self._terminal_seen = False
        self._closing = False
        self._summary = Summary()

    # ---- 进程生命周期 ----

    def _ensure_process(self) -> QProcess:
        if self._process is not None and self._process.state() != QProcess.NotRunning:
            return self._process

        process = QProcess(self)
        process.setProgram(sys.executable)
        process.setArguments(["-u", str(SIDECAR)])
        process.setWorkingDirectory(str(PROJECT_ROOT))
        process.setProcessChannelMode(QProcess.SeparateChannels)
        process.readyReadStandardOutput.connect(self._read_stdout)
        process.readyReadStandardError.connect(self._read_stderr)
        process.finished.connect(self._on_finished)
        process.errorOccurred.connect(self._on_process_error)
        process.start()
        process.waitForStarted(5000)

        self._buffer = b""
        self._stderr_tail = []
        self._process = process
        return process

    def _send(self, payload: dict) -> None:
        process = self._ensure_process()
        if process.state() == QProcess.NotRunning:
            return
        data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        process.write(data)
        process.waitForBytesWritten(1000)

    def shutdown(self) -> None:
        process = self._process
        self._process = None
        self._task_active = False
        self._closing = True
        if process is None or process.state() == QProcess.NotRunning:
            return
        process.write(b'{"v":1,"cmd":"stop"}\n')
        if not process.waitForFinished(1500):
            process.kill()
            process.waitForFinished(500)

    # ---- 课程查询 ----

    def prepare(self, username: str, password: str) -> None:
        self._send(
            {"v": 1, "cmd": "prepare", "username": username, "password": password}
        )

    def request_units(self, course_id: str) -> None:
        self._send({"v": 1, "cmd": "units", "course_id": course_id})

    # ---- 执行器接口 ----

    def isRunning(self) -> bool:
        return self._task_active

    def start_task(self, config: TaskConfig) -> None:
        self._terminal_seen = False
        self._summary = Summary()
        self._task_active = True
        self._send({"v": 1, "cmd": "start", "config": self._encode(config)})

    def request_pause(self) -> None:
        self._send({"v": 1, "cmd": "pause"})

    def request_resume(self) -> None:
        self._send({"v": 1, "cmd": "resume"})

    def request_stop(self) -> None:
        self._send({"v": 1, "cmd": "stop"})

    @staticmethod
    def _encode(config: TaskConfig) -> dict:
        def encode_range(param) -> dict:
            return {
                "mode": param.mode,
                "fixed": param.fixed,
                "min": param.minimum,
                "max": param.maximum,
            }

        return {
            "username": config.username,
            "password": config.password,
            "mode": config.mode.value,
            "course_id": config.course_id,
            "course_name": config.course_name,
            "unit_index": config.unit_index,
            "accuracy": encode_range(config.accuracy),
            "duration": encode_range(config.duration),
        }

    # ---- 输出读取 ----

    def _read_stdout(self) -> None:
        if self._process is None:
            return
        self._buffer += bytes(self._process.readAllStandardOutput())
        while b"\n" in self._buffer:
            raw, self._buffer = self._buffer.split(b"\n", 1)
            line = raw.decode("utf-8", "replace").strip()
            if line:
                self._dispatch(line)

    def _read_stderr(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardError()).decode("utf-8", "replace")
        for line in data.splitlines():
            if line.strip():
                self._stderr_tail.append(line.rstrip())
        del self._stderr_tail[:-20]

    def _dispatch(self, line: str) -> None:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self.log_emitted.emit("debug", "适配层", line)
            return
        if not isinstance(event, dict):
            return

        kind = event.get("type")
        if kind == "log":
            self.log_emitted.emit(
                str(event.get("level", "info")),
                str(event.get("source", "脚本")),
                str(event.get("message", "")),
            )
        elif kind == "state":
            state = self._to_state(event.get("state"))
            if state is not None:
                if state in TERMINAL_STATES:
                    self._terminal_seen = True
                self.state_changed.emit(state)
        elif kind == "courses":
            self.courses_ready.emit(list(event.get("items") or []))
        elif kind == "units":
            self.units_ready.emit(list(event.get("items") or []))
        elif kind == "chapter":
            self.chapter_updated.emit(
                ChapterRecord(
                    name=str(event.get("name", "")),
                    status=str(event.get("status", "pending")),
                    duration_ms=event.get("duration_ms"),
                    detail=str(event.get("detail", "")),
                )
            )
        elif kind == "progress":
            self.progress_changed.emit(int(event.get("done", 0)), int(event.get("total", 0)))
        elif kind == "summary":
            self._summary = Summary(
                succeeded=int(event.get("succeeded", 0)),
                failed=int(event.get("failed", 0)),
                errors=[str(name) for name in event.get("errors") or []],
                way1_succeeded=int(event.get("way1_succeeded", 0)),
                way1_failed=int(event.get("way1_failed", 0)),
                way2_succeeded=int(event.get("way2_succeeded", 0)),
                way2_failed=int(event.get("way2_failed", 0)),
            )
            self.summary_ready.emit(self._summary)
        elif kind == "error":
            code = str(event.get("code", "UNKNOWN"))
            message = str(event.get("message", ""))
            if self._task_active:
                self.error_raised.emit(code, message)
            else:
                self.prep_failed.emit(code, message)

    @staticmethod
    def _to_state(value) -> Optional[TaskState]:
        try:
            return TaskState(str(value))
        except ValueError:
            return None

    # ---- 进程事件 ----

    def _on_process_error(self, error) -> None:
        if error == QProcess.FailedToStart:
            self.log_emitted.emit("error", "适配层", "无法启动 sidecar 进程")
            self._task_active = False
            self.finished.emit(-1)

    def _on_finished(self, exit_code: int, exit_status) -> None:
        process = self._process
        self._read_stdout()
        was_active = self._task_active
        self._task_active = False

        if exit_status == QProcess.Crashed:
            self.log_emitted.emit("error", "适配层", f"sidecar 异常退出（码 {exit_code}）")
            if self._stderr_tail:
                self.log_emitted.emit("debug", "适配层", self._stderr_tail[-1])

        if was_active and not self._terminal_seen:
            state = EXIT_STATES.get(exit_code, TaskState.FAILED)
            if state is TaskState.FAILED and self._stderr_tail:
                self.log_emitted.emit("error", "适配层", self._stderr_tail[-1])
            self.state_changed.emit(state)
        elif not was_active and not self._closing and exit_code not in (0, -1, 2, 3, 4, 5):
            self.prep_failed.emit("PROCESS_CRASH", f"适配层进程退出（码 {exit_code}）")

        if process is not None:
            process.deleteLater()
            if self._process is process:
                self._process = None

        self.finished.emit(exit_code)
