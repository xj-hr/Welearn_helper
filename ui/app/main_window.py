"""主窗口：书脊式导航、刊头状态区与页面栈。"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .core.contract import EDITABLE_STATES, Summary, TaskState, mask_username
from .core.core_runner import CoreRunner
from .core.store import TaskStore

from core.logging import setup_file_logging_safe  # noqa: E402
from core.settings import default_config_dir  # noqa: E402
from .pages.config_page import ConfigPage
from .pages.log_page import LogPage
from .pages.monitor_page import MonitorPage
from .pages.settings_page import APP_VERSION, SettingsPage
from .theme import COLORS, set_letter_spacing
from .widgets.status_badge import StatusBadge

PAGE_TITLES = ("任务配置", "运行监控", "运行日志", "设置与关于")
PAGE_TITLE_HTML = (
    '任务<font color="%s">配置</font>' % COLORS["brand_primary"],
    '运行<font color="%s">监控</font>' % COLORS["brand_primary"],
    '运行<font color="%s">日志</font>' % COLORS["brand_primary"],
    '设置<font color="%s">与关于</font>' % COLORS["brand_primary"],
)
PAGE_KICKERS = (
    "TASK CONFIGURATION",
    "LIVE MONITOR",
    "RUN JOURNAL",
    "SETTINGS & COLOPHON",
)
WEEKDAYS = "一二三四五六日"
CLOSE_WAIT_MS = 10000

STARTABLE_STATES = {
    TaskState.IDLE,
    TaskState.READY,
    TaskState.COMPLETED,
    TaskState.FAILED,
    TaskState.CANCELLED,
}

ACTIVE_RUN_STATES = {
    TaskState.STARTING,
    TaskState.RUNNING,
    TaskState.PAUSING,
    TaskState.PAUSED,
    TaskState.STOPPING,
}

STOPPABLE_STATES = {
    TaskState.STARTING,
    TaskState.RUNNING,
    TaskState.PAUSING,
    TaskState.PAUSED,
}


class MainWindow(QMainWindow):
    def __init__(self, log_to_file: bool = False, settings_path=None) -> None:
        super().__init__()
        if log_to_file:
            setup_file_logging_safe()
        self._settings_path = settings_path
        self._data_dir = (
            Path(settings_path).parent if settings_path else default_config_dir()
        )
        self.setWindowTitle("Welearn Helper")
        self.resize(1180, 780)
        self.setMinimumSize(1040, 660)

        self.store = TaskStore(self)
        history_path = (
            Path(settings_path).with_name("history.json") if settings_path else None
        )
        self.client = CoreRunner(self, history_path=history_path)
        self._closing = False
        self._close_timer = None
        self._queue_running = False
        self._queue_position = 0
        self._queue_total = 0
        self._current_page = 0

        self._build()
        self._install_shortcuts()
        self._connect()
        self._switch_page(0)
        self._apply_state(TaskState.IDLE)
        self._update_account()

    # ---- 构建 ----

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_main_area(), 1)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(20, 24, 20, 18)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(3)
        brand = QLabel("学务手账")
        brand.setObjectName("Brand")
        subtitle = QLabel("WELEARN HELPER")
        subtitle.setObjectName("BrandSub")
        set_letter_spacing(subtitle, 1.8)
        brand_text.addWidget(brand)
        brand_text.addWidget(subtitle)
        brand_row.addLayout(brand_text, 1)

        seal = QLabel("自习")
        seal.setObjectName("Seal")
        seal.setFixedSize(42, 42)
        seal.setAlignment(Qt.AlignCenter)
        brand_row.addWidget(seal, 0, Qt.AlignTop)
        layout.addLayout(brand_row)
        layout.addSpacing(20)

        nav_label = QLabel("INDEX / 目录")
        nav_label.setObjectName("Kicker")
        set_letter_spacing(nav_label, 1.6)
        layout.addWidget(nav_label)
        layout.addSpacing(6)

        self.nav_buttons: list[QPushButton] = []
        for index, title in enumerate(PAGE_TITLES):
            button = QPushButton("%02d    %s" % (index + 1, title))
            button.setObjectName("NavButton")
            button.setProperty("active", False)
            button.setAccessibleDescription("切换页面")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, i=index: self._switch_page(i))
            layout.addWidget(button)
            self.nav_buttons.append(button)

        layout.addStretch()

        note = QLabel("用户名与执行记录保存在本地配置目录；密码不写入磁盘与日志，仅在程序运行期间保留在内存中。")
        note.setObjectName("SpineNote")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addSpacing(8)

        version = QLabel("V %s · STUDY LEDGER" % APP_VERSION)
        version.setObjectName("FootlineLabel")
        set_letter_spacing(version, 1.0)
        layout.addWidget(version)
        return sidebar

    def _build_main_area(self) -> QWidget:
        area = QWidget()
        outer = QVBoxLayout(area)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QWidget()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(32, 18, 32, 14)
        header_layout.setSpacing(24)

        title_block = QVBoxLayout()
        title_block.setSpacing(3)

        self.kicker = QLabel(PAGE_KICKERS[0])
        self.kicker.setObjectName("Kicker")
        set_letter_spacing(self.kicker, 2.4)
        title_block.addWidget(self.kicker)

        self.page_title = QLabel(PAGE_TITLE_HTML[0])
        self.page_title.setObjectName("PageTitle")
        self.page_title.setTextFormat(Qt.RichText)
        title_block.addWidget(self.page_title)

        today = datetime.now()
        dateline = QLabel(
            "%d 年 %d 月 %d 日 · 周%s"
            % (today.year, today.month, today.day, WEEKDAYS[today.weekday()])
        )
        dateline.setObjectName("Dateline")
        set_letter_spacing(dateline, 0.8)
        title_block.addWidget(dateline)
        header_layout.addLayout(title_block, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.setAlignment(Qt.AlignBottom)

        self.account_chip = QLabel("账号 未配置")
        self.account_chip.setObjectName("AccountChip")
        actions.addWidget(self.account_chip)

        self.status_badge = StatusBadge()
        actions.addWidget(self.status_badge)

        self.back_to_config_button = QPushButton("返回配置")
        self.back_to_config_button.setAccessibleName("返回任务配置")
        self.back_to_config_button.setVisible(False)
        actions.addWidget(self.back_to_config_button)

        self.start_button = QPushButton("开始任务")
        self.start_button.setObjectName("Primary")
        self.pause_button = QPushButton("暂停")
        self.resume_button = QPushButton("继续")
        self.stop_button = QPushButton("停止")
        self.stop_button.setObjectName("DangerText")
        for button in (
            self.start_button,
            self.pause_button,
            self.resume_button,
            self.stop_button,
        ):
            actions.addWidget(button)
        header_layout.addLayout(actions)
        outer.addWidget(header)

        self.header_progress = QProgressBar()
        self.header_progress.setObjectName("HeaderProgress")
        self.header_progress.setTextVisible(False)
        self.header_progress.setRange(0, 0)
        self.header_progress.setVisible(False)
        outer.addWidget(self.header_progress)

        self.stack = QStackedWidget()
        self.config_page = ConfigPage(self.store, settings_path=self._settings_path)
        self.monitor_page = MonitorPage(self.store)
        self.log_page = LogPage(self.store)
        self.settings_page = SettingsPage(data_dir=self._data_dir)
        for page in (
            self.config_page,
            self.monitor_page,
            self.log_page,
            self.settings_page,
        ):
            self.stack.addWidget(page)
        outer.addWidget(self.stack, 1)
        outer.addWidget(self._build_footline())
        return area

    def _build_footline(self) -> QWidget:
        footline = QWidget()
        footline.setObjectName("Footline")
        footline.setFixedHeight(32)
        layout = QHBoxLayout(footline)
        layout.setContentsMargins(32, 0, 32, 0)

        edition = QLabel("WELEARN HELPER · STUDY LEDGER EDITION")
        edition.setObjectName("FootlineLabel")
        set_letter_spacing(edition, 1.2)
        layout.addWidget(edition)
        layout.addStretch()

        note = QLabel("仅供学习 · 请遵守平台使用条款")
        note.setObjectName("FootlineLabel")
        set_letter_spacing(note, 0.8)
        layout.addWidget(note)
        return footline

    # ---- 信号 ----

    def _connect(self) -> None:
        self.store.state_changed.connect(self._apply_state)
        self.store.config_changed.connect(self._on_config_changed)
        self.store.progress_changed.connect(self._on_progress_changed)

        self.config_page.courses_requested_tagged.connect(self.client.prepare)
        self.config_page.units_requested_tagged.connect(self.client.request_units)
        self.config_page.chapters_requested.connect(self.client.request_chapters)
        self.client.courses_ready_tagged.connect(self._on_courses_ready_tagged)
        self.client.units_ready_tagged.connect(self._on_units_ready_tagged)
        self.client.chapters_ready.connect(self.config_page.set_chapters)
        self.client.prep_stage.connect(self.config_page.set_prep_stage)
        self.client.prep_failed_tagged.connect(self._on_prep_failed_tagged)
        self.client.units_failed_tagged.connect(self._on_units_failed_tagged)
        self.client.chapters_failed.connect(self._on_chapters_failed)
        self.client.error_raised.connect(
            lambda code, message: self.store.add_log("error", "适配层", f"{code}: {message}")
        )
        self.client.state_changed.connect(self.store.set_state)
        self.client.log_emitted.connect(self.store.add_log)
        self.client.progress_changed.connect(self.store.set_progress)
        self.client.chapter_updated.connect(self.store.upsert_chapter)
        self.client.summary_ready.connect(self._on_summary)
        self.client.finished.connect(self._on_runner_finished)
        self.client.finished.connect(self._on_close_ready)

        self.config_page.start_requested.connect(self._start_task)
        self.config_page.queue_start_requested.connect(self._start_queue)
        self.config_page.account_changed.connect(self._update_account)
        self.config_page.log_requested.connect(lambda: self._switch_page(2))
        self.monitor_page.pause_requested.connect(self._pause_task)
        self.monitor_page.resume_requested.connect(self._resume_task)
        self.monitor_page.stop_requested.connect(self._stop_task)
        self.monitor_page.goto_config_requested.connect(lambda: self._switch_page(0))
        self.monitor_page.goto_log_requested.connect(lambda: self._switch_page(2))

        self.back_to_config_button.clicked.connect(lambda: self._switch_page(0))
        self.start_button.clicked.connect(self._start_task)
        self.pause_button.clicked.connect(self._pause_task)
        self.resume_button.clicked.connect(self._resume_task)
        self.stop_button.clicked.connect(self._stop_task)

        self._update_account(self.config_page.username_edit.text())

    # ---- 导航与状态 ----

    def _install_shortcuts(self) -> None:
        self._page_shortcuts = []
        for index in range(4):
            shortcut = QShortcut(QKeySequence("Ctrl+%d" % (index + 1)), self)
            shortcut.activated.connect(
                lambda page=index: self._switch_page(page)
            )
            self._page_shortcuts.append(shortcut)
        self._start_shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self._start_shortcut.activated.connect(self._start_task)

    def _switch_page(self, index: int) -> None:
        self._current_page = index
        self.stack.setCurrentIndex(index)
        self.page_title.setText(PAGE_TITLE_HTML[index])
        self.kicker.setText(PAGE_KICKERS[index])
        for button_index, button in enumerate(self.nav_buttons):
            active = button_index == index
            button.setProperty("active", active)
            button.setAccessibleDescription("当前页面" if active else "切换页面")
            button.style().unpolish(button)
            button.style().polish(button)
        self._apply_state(self.store.state)

    def _apply_state(self, state: TaskState) -> None:
        self.status_badge.set_state(state)
        self.config_page.set_editable(state in EDITABLE_STATES)

        on_task_page = self._current_page in (0, 1)
        self.start_button.setVisible(
            (state in STARTABLE_STATES or state is TaskState.STARTING)
            and on_task_page
        )
        self.start_button.setEnabled(state in STARTABLE_STATES and on_task_page)
        self.back_to_config_button.setVisible(
            not on_task_page and state in STARTABLE_STATES
        )

        self.pause_button.setVisible(state in (TaskState.RUNNING, TaskState.PAUSING))
        self.pause_button.setEnabled(state is TaskState.RUNNING)
        self.resume_button.setVisible(state is TaskState.PAUSED)
        self.stop_button.setVisible(state in ACTIVE_RUN_STATES)
        self.stop_button.setEnabled(state in STOPPABLE_STATES)

        self.header_progress.setVisible(state in ACTIVE_RUN_STATES)
        if state in (TaskState.STARTING, TaskState.STOPPING):
            self.header_progress.setRange(0, 0)
        elif state in (TaskState.RUNNING, TaskState.PAUSING, TaskState.PAUSED):
            self.header_progress.setRange(0, max(self.store.total, 1))
            self.header_progress.setValue(self.store.done)

        if state in (TaskState.COMPLETED, TaskState.FAILED):
            if self.config_page.notify_on_finish:
                QApplication.beep()

    def _on_config_changed(self, *_) -> None:
        self._update_account(self.store.config.username)

    def _update_account(self, username: str = "") -> None:
        name = (username or "").strip()
        if name:
            self.account_chip.setText(f"账号 {mask_username(name)}")
        else:
            self.account_chip.setText("账号 未配置")

    def _on_progress_changed(self, done: int, total: int) -> None:
        if self.store.state in (TaskState.RUNNING, TaskState.PAUSING, TaskState.PAUSED):
            if total <= 0:
                # 正确率模式无法预先知道章节总数，改为不确定进度
                self.header_progress.setRange(0, 0)
                return
            self.header_progress.setRange(0, max(total, 1))
            self.header_progress.setValue(done)

    # ---- 任务控制 ----

    def _start_task(self) -> None:
        if self._queue_running:
            return
        if self.client.isRunning():
            return
        if self.client.is_busy():
            self.store.add_log("warning", "任务", "正在加载课程信息，请稍候")
            return

        config = self.config_page.build_config(show_errors=True)
        if config is None:
            self._switch_page(0)
            return

        self._launch_task(config)

    def _launch_task(self, config) -> None:
        self.config_page.remember_config(config)
        self.store.set_config(config)
        self.store.reset_run()
        self.store.add_log(
            "info",
            "任务",
            f"准备启动：{config.mode.label} · {config.course_name} · {config.unit_label}",
        )

        self.store.set_state(TaskState.STARTING)
        self._switch_page(1)
        self.client.start_task(config)

    def _start_queue(self) -> None:
        if self._queue_running or self.client.isRunning() or self.client.is_busy():
            return
        if not self.store.queue:
            return
        self._queue_running = True
        self._queue_total = len(self.store.queue)
        self._queue_position = 0
        self.store.add_log("info", "队列", "开始执行 %d 个任务" % self._queue_total)
        self._start_next_queue_item()

    def _start_next_queue_item(self) -> None:
        if not self._queue_running:
            return
        config = self.store.pop_queue()
        if config is None:
            self._queue_running = False
            self.store.add_log("info", "队列", "队列任务全部结束")
            return
        self._queue_position += 1
        self.store.add_log(
            "info",
            "队列",
            "执行第 %d/%d 个任务" % (self._queue_position, self._queue_total),
        )
        self._launch_task(config)

    def _pause_task(self) -> None:
        if not self.client.isRunning():
            return
        if self.store.state is not TaskState.RUNNING:
            return
        self.store.set_state(TaskState.PAUSING)
        self.store.add_log("info", "任务", "已请求暂停，将在章节边界生效")
        self.client.request_pause()

    def _resume_task(self) -> None:
        if not self.client.isRunning() or self.store.state is not TaskState.PAUSED:
            return
        self.client.request_resume()

    def _stop_task(self) -> None:
        if not self.client.isRunning():
            return
        if self.store.state is TaskState.STOPPING:
            return
        message = "将停止当前任务；已提交的章节不会回滚，未开始的章节不会提交。确定停止？"
        if self._queue_running:
            message += "\n队列中尚未执行的任务将被清空。"
        answer = QMessageBox.question(
            self,
            "停止任务",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        if self._queue_running:
            self._queue_running = False
            self.store.clear_queue()
            self.store.add_log("warning", "队列", "已停止队列，后续任务已清空")
        self.store.set_state(TaskState.STOPPING)
        self.store.add_log("warning", "任务", "收到停止请求，等待当前请求结束")
        self.client.request_stop()

    def _on_courses_owned(self, username: str, items: list) -> None:
        self.config_page.set_courses(items, owner=username)

    def _on_courses_ready_tagged(
        self, request_id: int, username: str, items: list
    ) -> None:
        self.config_page.set_courses(
            items, owner=username, request_id=request_id
        )

    def _on_prep_failed(
        self, code: str, message: str, request_id=None
    ) -> None:
        self.config_page.set_prep_error(code, message, request_id=request_id)
        self.store.add_log("error", "课程", f"{code}: {message}")

    def _on_prep_failed_owned(self, username: str, code: str, message: str) -> None:
        if username != self.config_page.username_edit.text().strip():
            return
        self._on_prep_failed(code, message)

    def _on_prep_failed_tagged(
        self, request_id: int, code: str, message: str
    ) -> None:
        self._on_prep_failed(code, message, request_id=request_id)

    def _on_units_ready_tagged(
        self, request_id: int, course_id: str, items: list
    ) -> None:
        self.config_page.set_units(
            items, course_id=course_id, request_id=request_id
        )

    def _on_units_failed(self, code: str, message: str) -> None:
        self.config_page.set_units_error(code, message)
        self.store.add_log("error", "单元", f"{code}: {message}")

    def _on_units_failed_tagged(
        self, request_id: int, course_id: str, code: str, message: str
    ) -> None:
        self.config_page.set_units_error(
            code, message, course_id=course_id, request_id=request_id
        )
        self.store.add_log("error", "单元", f"{code}: {message}")

    def _on_chapters_failed(self, code: str, message: str) -> None:
        self.config_page.set_chapters_error(code, message)
        self.store.add_log("error", "章节", f"{code}: {message}")

    def _on_summary(self, summary: Summary) -> None:
        self.store.set_summary(summary)

    def _on_runner_finished(self) -> None:
        if self._closing:
            return
        if self.store.state in {
            TaskState.STARTING,
            TaskState.RUNNING,
            TaskState.PAUSING,
            TaskState.PAUSED,
        }:
            self.store.add_log("error", "任务", "任务线程意外结束")
            self.store.set_state(TaskState.FAILED)

        if self.store.state in {
            TaskState.COMPLETED,
            TaskState.FAILED,
            TaskState.CANCELLED,
        }:
            self.config_page.reload_history()

        if not self._queue_running:
            return
        if self.store.state is TaskState.CANCELLED:
            self._queue_running = False
            self.store.clear_queue()
            self.store.add_log("warning", "队列", "队列已停止")
            return
        QTimer.singleShot(0, self._start_next_queue_item)

    # ---- 窗口 ----

    def closeEvent(self, event) -> None:
        self._queue_running = False
        self.store.clear_queue()
        if self.client.is_busy():
            if not self._closing:
                self._closing = True
                self.store.add_log(
                    "warning",
                    "任务",
                    "正在停止任务，最多等待 %d 秒" % (CLOSE_WAIT_MS // 1000),
                )
                if self._close_timer is None:
                    self._close_timer = QTimer(self)
                    self._close_timer.setSingleShot(True)
                    self._close_timer.timeout.connect(self._on_close_timeout)
                self._close_timer.start(CLOSE_WAIT_MS)
            self.client.shutdown()
            event.ignore()
            return
        self.client.shutdown()
        super().closeEvent(event)

    def _on_close_ready(self, _code: int = 0) -> None:
        if self._close_timer is not None:
            self._close_timer.stop()
        if not self._closing:
            return
        self._closing = False
        self.close()

    def _on_close_timeout(self) -> None:
        if not self._closing or not self.client.is_busy():
            return
        self.store.add_log("warning", "任务", "任务线程未能在限定时间内结束")
        answer = QMessageBox.question(
            self,
            "强制退出",
            "任务线程仍未结束。强制退出可能丢失当前章节状态，是否立即退出？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.store.add_log("warning", "任务", "用户选择强制退出")
            QApplication.processEvents()
            os._exit(1)
        self._closing = False
        self.store.add_log("info", "任务", "继续等待任务线程结束")
