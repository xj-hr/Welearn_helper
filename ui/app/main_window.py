"""主窗口：侧边导航、全局状态区与页面栈。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .core.contract import EDITABLE_STATES, Summary, TaskMode, TaskState, mask_username
from .core.sidecar_client import SidecarClient
from .core.store import TaskStore
from .pages.config_page import ConfigPage
from .pages.log_page import LogPage
from .pages.monitor_page import MonitorPage
from .pages.settings_page import APP_VERSION, SettingsPage
from .widgets.status_badge import StatusBadge

PAGE_TITLES = ("任务配置", "运行监控", "运行日志", "设置与关于")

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
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Welearn Helper")
        self.resize(1100, 760)
        self.setMinimumSize(960, 620)

        self.store = TaskStore(self)
        self.client = SidecarClient(self)

        self._build()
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
        sidebar.setFixedWidth(208)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(4)

        brand = QLabel("Welearn Helper")
        brand.setObjectName("Brand")
        subtitle = QLabel("学习任务控制台")
        subtitle.setObjectName("Caption")

        layout.addWidget(brand)
        layout.addWidget(subtitle)
        layout.addSpacing(16)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, title in enumerate(PAGE_TITLES):
            button = QPushButton(title)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, i=index: self._switch_page(i))
            self.nav_group.addButton(button, index)
            layout.addWidget(button)
            self.nav_buttons.append(button)

        layout.addStretch()
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("Muted")
        layout.addWidget(version)
        return sidebar

    def _build_main_area(self) -> QWidget:
        area = QWidget()
        outer = QVBoxLayout(area)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QWidget()
        header.setObjectName("Header")
        header.setFixedHeight(56)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 0, 24, 0)
        header_layout.setSpacing(10)

        self.page_title = QLabel(PAGE_TITLES[0])
        self.page_title.setObjectName("PageTitle")
        header_layout.addWidget(self.page_title)
        header_layout.addStretch()

        self.account_chip = QLabel("账号 未配置")
        self.account_chip.setObjectName("AccountChip")
        header_layout.addWidget(self.account_chip)

        self.status_badge = StatusBadge()
        header_layout.addWidget(self.status_badge)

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
            header_layout.addWidget(button)

        outer.addWidget(header)

        self.header_progress = QProgressBar()
        self.header_progress.setObjectName("HeaderProgress")
        self.header_progress.setTextVisible(False)
        self.header_progress.setRange(0, 0)
        self.header_progress.setVisible(False)
        outer.addWidget(self.header_progress)

        self.stack = QStackedWidget()
        self.config_page = ConfigPage(self.store)
        self.monitor_page = MonitorPage(self.store)
        self.log_page = LogPage(self.store)
        self.settings_page = SettingsPage()
        for page in (
            self.config_page,
            self.monitor_page,
            self.log_page,
            self.settings_page,
        ):
            self.stack.addWidget(page)
        outer.addWidget(self.stack, 1)
        return area

    # ---- 信号 ----

    def _connect(self) -> None:
        self.store.state_changed.connect(self._apply_state)
        self.store.config_changed.connect(self._on_config_changed)
        self.store.progress_changed.connect(self._on_progress_changed)

        self.config_page.courses_requested.connect(self.client.prepare)
        self.config_page.units_requested.connect(self.client.request_units)
        self.client.courses_ready.connect(self.config_page.set_courses)
        self.client.units_ready.connect(self.config_page.set_units)
        self.client.prep_failed.connect(self._on_prep_failed)
        self.client.error_raised.connect(
            lambda code, message: self.store.add_log("error", "适配层", f"{code}: {message}")
        )
        self.client.state_changed.connect(self.store.set_state)
        self.client.log_emitted.connect(self.store.add_log)
        self.client.progress_changed.connect(self.store.set_progress)
        self.client.chapter_updated.connect(self.store.upsert_chapter)
        self.client.summary_ready.connect(self._on_summary)
        self.client.finished.connect(self._on_runner_finished)

        self.config_page.start_requested.connect(self._start_task)
        self.monitor_page.pause_requested.connect(self._pause_task)
        self.monitor_page.resume_requested.connect(self._resume_task)
        self.monitor_page.stop_requested.connect(self._stop_task)
        self.monitor_page.goto_config_requested.connect(lambda: self._switch_page(0))

        self.start_button.clicked.connect(self._start_task)
        self.pause_button.clicked.connect(self._pause_task)
        self.resume_button.clicked.connect(self._resume_task)
        self.stop_button.clicked.connect(self._stop_task)

    # ---- 导航与状态 ----

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.page_title.setText(PAGE_TITLES[index])
        self.nav_buttons[index].setChecked(True)

    def _apply_state(self, state: TaskState) -> None:
        self.status_badge.set_state(state)
        self.config_page.set_editable(state in EDITABLE_STATES)

        self.start_button.setVisible(state in STARTABLE_STATES or state is TaskState.STARTING)
        self.start_button.setEnabled(state in STARTABLE_STATES)

        pausable = self.store.config.mode is TaskMode.TIME
        self.pause_button.setVisible(
            pausable and state in (TaskState.RUNNING, TaskState.PAUSING)
        )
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
        self._update_account()

    def _update_account(self) -> None:
        username = self.store.config.username
        if username:
            self.account_chip.setText(f"账号 {mask_username(username)}")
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
        if self.client.isRunning():
            return

        config = self.config_page.build_config(show_errors=True)
        if config is None:
            self._switch_page(0)
            return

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

    def _pause_task(self) -> None:
        if not self.client.isRunning():
            return
        if self.store.state is not TaskState.RUNNING:
            return
        if self.store.config.mode is not TaskMode.TIME:
            self.store.add_log("warning", "任务", "当前任务类型不支持暂停")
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
        self.store.set_state(TaskState.STOPPING)
        self.store.add_log("warning", "任务", "收到停止请求，等待当前请求结束")
        self.client.request_stop()

    def _on_prep_failed(self, code: str, message: str) -> None:
        self.config_page.set_prep_error(message)
        self.store.add_log("error", "课程", f"{code}: {message}")

    def _on_summary(self, summary: Summary) -> None:
        self.store.set_summary(summary)

    def _on_runner_finished(self) -> None:
        if self.store.state in {
            TaskState.STARTING,
            TaskState.RUNNING,
            TaskState.PAUSING,
            TaskState.PAUSED,
        }:
            self.store.add_log("error", "任务", "任务线程意外结束")
            self.store.set_state(TaskState.FAILED)

    # ---- 窗口 ----

    def closeEvent(self, event) -> None:
        self.client.shutdown()
        super().closeEvent(event)
