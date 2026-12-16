"""GUI 进程内执行器：直接调度 core，不依赖 sidecar 子进程。

对主窗口暴露与 ``SidecarClient`` 相同的信号与方法，便于替换。
"""

from __future__ import annotations

import asyncio
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QThread, Signal

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.auth import WelearnSession  # noqa: E402
from core.cancel import CancelToken, PauseGate  # noqa: E402
from core.config import TaskConfig  # noqa: E402
from core.course import (  # noqa: E402
    list_chapters,
    list_courses,
    list_units,
    load_meta,
)
from core.history import HistoryStore  # noqa: E402
from core.errors import (  # noqa: E402
    AuthError,
    CancelledError,
    ConfigError,
    PlatformChangedError,
    WelearnError,
)
from core.events import (  # noqa: E402
    CHAPTER_FAILED,
    CHAPTER_SUCCESS,
    LIFECYCLE_CANCELLED,
    LIFECYCLE_COMPLETED,
    LIFECYCLE_FAILED,
    LIFECYCLE_PAUSED,
    LIFECYCLE_PAUSING,
    LIFECYCLE_RUNNING,
    LIFECYCLE_STARTED,
    LOG_WARNING,
    ChapterEvent,
    LifecycleEvent,
    LogEvent,
    ProgressEvent,
    SummaryEvent,
)
from core.http import (  # noqa: E402
    BUSINESS_TIMEOUT_SECONDS,
    LOGIN_TIMEOUT_SECONDS,
    HttpClient,
    create_session,
)
from core.logging import log_line  # noqa: E402
from core.tasks.accuracy import (  # noqa: E402
    ACCURACY_CHAPTER_INTERVAL,
    run_accuracy,
)
from core.tasks.duration import run_duration  # noqa: E402

from .contract import ChapterRecord, Summary, TaskConfig as UiTaskConfig, TaskState

_STATE_MAP = {
    LIFECYCLE_STARTED: TaskState.STARTING,
    LIFECYCLE_RUNNING: TaskState.RUNNING,
    LIFECYCLE_PAUSING: TaskState.PAUSING,
    LIFECYCLE_PAUSED: TaskState.PAUSED,
    LIFECYCLE_CANCELLED: TaskState.CANCELLED,
    LIFECYCLE_COMPLETED: TaskState.COMPLETED,
    LIFECYCLE_FAILED: TaskState.FAILED,
}

TERMINAL_STATES = frozenset(
    {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}
)


class _RunnerWorker(QThread):
    done = Signal(int)

    def __init__(self, runner: "CoreRunner", mode: str, config=None, request_id=None) -> None:
        super().__init__(runner)
        self.runner = runner
        self.mode = mode
        self.config: Optional[UiTaskConfig] = config
        self.request_id = request_id
        self.code = 0
        self.request_username = (
            config.username if config is not None else runner._username
        )

    # ---- 事件转译 ----

    def _event_sink(self, event) -> None:
        runner = self.runner
        if isinstance(event, LogEvent):
            log_line(event.level, event.source, event.message, runner._username)
            runner.log_emitted.emit(event.level, event.source, event.message)
        elif isinstance(event, LifecycleEvent):
            log_line("info", "任务", "state=%s" % event.kind, runner._username)
            state = _STATE_MAP.get(event.kind)
            if state is not None:
                if state in TERMINAL_STATES:
                    runner._terminal_seen.set()
                runner.state_changed.emit(state)
        elif isinstance(event, ProgressEvent):
            runner.progress_changed.emit(event.done, event.total)
        elif isinstance(event, ChapterEvent):
            chapter_id = getattr(event, "chapter_id", "")
            executed = bool(getattr(event, "executed", True))
            if chapter_id and executed:
                if event.status == CHAPTER_SUCCESS:
                    if chapter_id not in runner._executed_ids:
                        runner._executed_ids.append(chapter_id)
                    runner._executed_succeeded += 1
                elif event.status == CHAPTER_FAILED:
                    runner._executed_failed += 1
            log_line(
                "info",
                "章节",
                "%s %s %s" % (event.status, event.name, event.detail),
                runner._username,
            )
            display_status = event.status
            display_detail = event.detail
            if event.status == CHAPTER_SUCCESS and not executed:
                display_status = "skipped"
                display_detail = event.detail or "已完成"
            runner.chapter_updated.emit(
                ChapterRecord(
                    name=event.name,
                    status=display_status,
                    duration_ms=event.duration_ms,
                    detail=display_detail,
                    chapter_id=chapter_id,
                )
            )
        elif isinstance(event, SummaryEvent):
            log_line(
                "info",
                "任务",
                "summary succeeded=%d failed=%d errors=%s"
                % (event.succeeded, event.failed, list(event.errors)),
                runner._username,
            )
            runner.summary_ready.emit(
                Summary(
                    succeeded=event.succeeded,
                    failed=event.failed,
                    errors=list(event.errors),
                    way1_succeeded=event.way1_succeeded,
                    way1_failed=event.way1_failed,
                    way2_succeeded=event.way2_succeeded,
                    way2_failed=event.way2_failed,
                )
            )

    # ---- 登录 ----

    def _make_http(self, session=None) -> HttpClient:
        runner = self.runner
        return HttpClient(
            session if session is not None else runner._ensure_session(),
            timeout=BUSINESS_TIMEOUT_SECONDS,
            retry_attempts=2,
            reauth=self._reauth,
        )

    def _ensure_login(self, http: HttpClient) -> HttpClient:
        runner = self.runner
        if runner._session is not None and runner._login_user == runner._username:
            return http
        if runner._session is not None and runner._login_user and runner._login_user != runner._username:
            runner._session = runner._session_factory()
            http = self._make_http()
        return self._login(http)

    def _login(self, http: HttpClient) -> HttpClient:
        runner = self.runner
        session = WelearnSession(
            HttpClient(http.raw, timeout=LOGIN_TIMEOUT_SECONDS), self._event_sink
        )
        session.login(runner._username, runner._password)
        runner._session = session.raw
        runner._login_user = runner._username
        return http

    def _reauth(self):
        """续登：重建会话并返回，由 HttpClient 替换后重试原请求。"""
        runner = self.runner
        self._event_sink(
            LogEvent(
                level=LOG_WARNING,
                source="登录",
                message="登录状态已失效，正在重新登录",
            )
        )
        runner._session = runner._session_factory()
        session = WelearnSession(
            HttpClient(runner._session, timeout=LOGIN_TIMEOUT_SECONDS),
            self._event_sink,
        )
        session.login(runner._username, runner._password)
        runner._login_user = runner._username
        return runner._session

    def _relogin(self) -> HttpClient:
        runner = self.runner
        runner._session = runner._session_factory()
        return self._login(self._make_http())

    def _with_relogin(self, http: HttpClient, action):
        """首个业务请求遇到会话失效时强制重登并重试一次。"""
        try:
            return http, action(http)
        except PlatformChangedError:
            self._event_sink(
                LogEvent(
                    level=LOG_WARNING,
                    source="登录",
                    message="登录状态已失效，正在重新登录",
                )
            )
            http = self._relogin()
            return http, action(http)

    def _load_chapters(self, http: HttpClient, meta, unit_index: int) -> dict:
        """查询单元章节清单，供配置页预览与勾选。"""
        units = list_units(http, meta)
        if unit_index == 0:
            selected = list(range(len(units)))
        else:
            if unit_index > len(units):
                raise ConfigError("单元序号超出课程范围")
            selected = [unit_index - 1]

        items = []
        for index in selected:
            try:
                chapters = list_chapters(http, meta, index)
            except PlatformChangedError as exc:
                if "单元章节获取失败" in exc.message:
                    self._event_sink(
                        LogEvent(
                            level=LOG_WARNING,
                            source="章节",
                            message="单元章节获取失败，跳过该单元",
                        )
                    )
                    continue
                raise
            unit = units[index]
            for chapter in chapters:
                items.append(
                    {
                        "id": chapter.id,
                        "name": chapter.location or chapter.id,
                        "unit_index": index + 1,
                        "unit_name": unit.unitname,
                        "learntime": chapter.learntime,
                        "visible": chapter.isvisible,
                        "completed": chapter.is_completed,
                    }
                )
        return {
            "course_id": meta.cid,
            "unit_index": unit_index,
            "items": items,
        }

    # ---- 线程主体 ----

    def run(self) -> None:
        try:
            self.runner.prep_stage.emit("正在登录…")
            http = self._make_http()
            http = self._ensure_login(http)

            if self.mode == "courses":
                self.runner.prep_stage.emit("正在获取课程…")
                http, courses = self._with_relogin(http, list_courses)
                self.runner.prep_stage.emit("正在解析课程…")
                payload = [
                    {"id": course.id, "name": course.name, "percent": course.percent}
                    for course in courses
                ]
                self.runner.courses_ready.emit(payload)
                self.runner.courses_ready_owned.emit(self.request_username, payload)
                self.runner.courses_ready_tagged.emit(
                    self._request_token(), self.request_username, payload
                )
            elif self.mode == "units":
                self.runner.prep_stage.emit("正在获取课程信息…")
                http, meta = self._with_relogin(
                    http, lambda candidate: load_meta(candidate, self.config.course_id)
                )
                self.runner.prep_stage.emit("正在获取单元…")
                units = list_units(http, meta)
                payload = [
                    {
                        "index": unit.index,
                        "unitname": unit.unitname,
                        "name": unit.name,
                        "visible": unit.visible,
                    }
                    for unit in units
                ]
                self.runner.units_ready.emit(payload)
                self.runner.units_ready_tagged.emit(
                    self._request_token(), str(self.config.course_id), payload
                )
            elif self.mode == "chapters":
                self.runner.prep_stage.emit("正在获取课程信息…")
                core_config = self._core_config()
                http, meta = self._with_relogin(
                    http, lambda candidate: load_meta(candidate, core_config.course_id)
                )
                self.runner.prep_stage.emit("正在获取章节…")
                self.runner.chapters_ready.emit(
                    self._load_chapters(http, meta, core_config.unit_index)
                )
            elif self.mode == "time":
                core_config = self._core_config()
                http, meta = self._with_relogin(
                    http, lambda candidate: load_meta(candidate, core_config.course_id)
                )
                asyncio.run(
                    run_duration(
                        http,
                        meta,
                        core_config,
                        self._event_sink,
                        self.runner._cancel,
                        self.runner._pause,
                        concurrency=1,
                        sleep=self.runner._sleep,
                    )
                )
            elif self.mode == "accuracy":
                core_config = self._core_config()
                http, _ = self._with_relogin(http, list_courses)
                run_accuracy(
                    http,
                    core_config,
                    self._event_sink,
                    self.runner._cancel,
                    pause=self.runner._pause,
                    interval=ACCURACY_CHAPTER_INTERVAL,
                    sleep=time.sleep,
                )
        except CancelledError:
            self.code = 5
        except AuthError as exc:
            self._fail(exc.code, exc.message, terminal=self.mode in ("time", "accuracy"))
            self.code = 3
        except WelearnError as exc:
            self._fail(exc.code, exc.message, terminal=self.mode in ("time", "accuracy"))
            self.code = 4
        except Exception as exc:
            self._fail("UNEXPECTED", str(exc), terminal=self.mode in ("time", "accuracy"))
            self.code = 1
        finally:
            self.done.emit(self.code)

    def _core_config(self) -> TaskConfig:
        config = self.config
        return TaskConfig(
            username=config.username,
            password=config.password,
            mode=config.mode.value,
            course_id=config.course_id,
            course_name=config.course_name,
            unit_index=config.unit_index,
            chapter_ids=list(config.chapter_ids),
            skip_completed=bool(config.skip_completed),
            accuracy=_core_range(config.accuracy),
            duration=_core_range(config.duration),
        )

    def _request_token(self) -> int:
        return self.request_id if self.request_id is not None else -1

    def _fail(self, code: str, message: str, terminal: bool) -> None:
        log_line("error", "任务", "%s: %s" % (code, message), self.runner._username)
        if self.mode in ("courses", "units", "chapters"):
            if self.mode == "courses":
                self.runner.prep_failed.emit(code, message)
                self.runner.prep_failed_owned.emit(
                    self.request_username, code, message
                )
                self.runner.prep_failed_tagged.emit(
                    self._request_token(), code, message
                )
            elif self.mode == "units":
                self.runner.units_failed.emit(code, message)
                self.runner.units_failed_tagged.emit(
                    self._request_token(),
                    str(self.config.course_id if self.config else ""),
                    code,
                    message,
                )
            else:
                self.runner.chapters_failed.emit(code, message)
            return
        self.runner.error_raised.emit(code, message)
        if terminal and not self.runner._terminal_seen.is_set():
            self.runner._terminal_seen.set()
            self.runner.state_changed.emit(TaskState.FAILED)


def _core_range(param):
    from core.config import RangeParam

    return RangeParam(
        mode=param.mode,
        fixed=param.fixed,
        minimum=param.minimum,
        maximum=param.maximum,
    )


class CoreRunner(QObject):
    courses_ready = Signal(list)
    courses_ready_owned = Signal(str, list)
    courses_ready_tagged = Signal(int, str, list)
    units_ready = Signal(list)
    units_ready_tagged = Signal(int, str, list)
    chapters_ready = Signal(object)
    prep_stage = Signal(str)
    prep_failed = Signal(str, str)
    prep_failed_owned = Signal(str, str, str)
    prep_failed_tagged = Signal(int, str, str)
    units_failed = Signal(str, str)
    units_failed_tagged = Signal(int, str, str, str)
    chapters_failed = Signal(str, str)
    error_raised = Signal(str, str)

    state_changed = Signal(object)
    log_emitted = Signal(str, str, str)
    progress_changed = Signal(int, int)
    chapter_updated = Signal(object)
    summary_ready = Signal(object)
    finished = Signal(int)

    def __init__(self, parent=None, session_factory=None, sleep=None, history_path=None) -> None:
        super().__init__(parent)
        self._session = None
        self._login_user = ""
        self._username = ""
        self._password = ""
        self._session_factory = session_factory or create_session
        self._sleep = sleep or asyncio.sleep
        self._history = HistoryStore(history_path)
        self._executed_ids = []
        self._executed_succeeded = 0
        self._executed_failed = 0
        self._worker: Optional[_RunnerWorker] = None
        self._pending_query = None
        self._cancel = CancelToken()
        self._pause = PauseGate()
        self._terminal_seen = threading.Event()
        self._shutting_down = False

    # ---- 会话 ----

    def _ensure_session(self):
        if self._session is None:
            self._session = self._session_factory()
        return self._session

    # ---- 查询 ----

    def prepare(self, username: str, password: str, request_id=None) -> None:
        self._username = username
        self._password = password
        self._start_or_queue("courses", None, request_id)

    def request_units(self, course_id: str, request_id=None) -> None:
        if not self._username:
            self.prep_failed.emit("CONFIG_INVALID", "请先填写账号并刷新课程")
            self.prep_failed_owned.emit(
                self._username, "CONFIG_INVALID", "请先填写账号并刷新课程"
            )
            return
        config = UiTaskConfig(
            username=self._username,
            password=self._password,
            course_id=str(course_id),
        )
        self._start_or_queue("units", config, request_id)

    def request_chapters(self, course_id: str, unit_index: int, request_id=None) -> None:
        if not self._username:
            self.prep_failed.emit("CONFIG_INVALID", "请先填写账号并刷新课程")
            self.prep_failed_owned.emit(
                self._username, "CONFIG_INVALID", "请先填写账号并刷新课程"
            )
            return
        config = UiTaskConfig(
            username=self._username,
            password=self._password,
            course_id=str(course_id),
            unit_index=int(unit_index),
        )
        self._start_or_queue("chapters", config, request_id)

    # ---- 执行器接口 ----

    def isRunning(self) -> bool:
        return self._busy() and self._worker.mode in ("time", "accuracy")

    def start_task(self, config: UiTaskConfig) -> None:
        if self._busy():
            return
        self._username = config.username
        self._password = config.password
        self._cancel = CancelToken()
        self._pause = PauseGate()
        self._terminal_seen.clear()
        self._start_worker(config.mode.value, config)

    def request_pause(self) -> None:
        self._pause.request_pause()

    def request_resume(self) -> None:
        self._pause.request_resume()

    def request_stop(self) -> None:
        self._cancel.cancel()
        self._pause.request_resume()

    def is_busy(self) -> bool:
        """是否有 worker 尚未收尾（含完成信号待处理阶段）。"""
        return self._worker is not None

    def shutdown(self) -> None:
        self.request_stop()
        self._shutting_down = True
        self._pending_query = None
        if self._worker is not None:
            # 线程仍在收尾：由 _on_done 关闭会话，避免关闭正在使用的会话
            return
        self._close_session()

    def _close_session(self) -> None:
        session = self._session
        self._session = None
        if session is not None and hasattr(session, "close"):
            try:
                session.close()
            except Exception:
                pass

    # ---- 内部 ----

    def _busy(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _start_or_queue(self, mode: str, config, request_id=None) -> None:
        """空闲时立即执行；忙碌时只保留最后一次查询，避免请求被静默丢弃。"""
        if self._busy():
            self._pending_query = (mode, config, request_id)
            return
        if request_id is None:
            self._start_worker(mode, config)
        else:
            self._start_worker(mode, config, request_id)

    def _start_worker(self, mode: str, config=None, request_id=None) -> None:
        self._shutting_down = False
        if mode in ("time", "accuracy"):
            self._executed_ids = []
            self._executed_succeeded = 0
            self._executed_failed = 0
        worker = _RunnerWorker(self, mode, config, request_id)
        worker.done.connect(lambda code, w=worker: self._on_done(w, code))
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_done(self, worker: _RunnerWorker, code: int) -> None:
        is_current = self._worker is worker
        if is_current:
            self._worker = None
        if self._shutting_down:
            self._close_session()
        if is_current:
            mode = getattr(worker, "mode", "")
            config = getattr(worker, "config", None)
            if mode in ("time", "accuracy") and config is not None:
                try:
                    self._history.remember_result(
                        config.username,
                        config.course_id,
                        config.unit_index,
                        mode,
                        list(self._executed_ids),
                        self._executed_succeeded,
                        self._executed_failed,
                    )
                except Exception as exc:
                    log_line(
                        "warning",
                        "任务",
                        "保存执行记录失败：%s" % exc,
                        self._username,
                    )
        self.finished.emit(code)
        if is_current and not self._shutting_down and self._pending_query is not None:
            pending = self._pending_query
            self._pending_query = None
            mode = pending[0]
            config = pending[1]
            request_id = pending[2] if len(pending) > 2 else None
            if request_id is None:
                self._start_worker(mode, config)
            else:
                self._start_worker(mode, config, request_id)
