"""运行监控页：状态、进度、章节明细与错误摘要。"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.contract import (
    ACTIVE_STATES,
    STATE_TONE,
    ChapterRecord,
    Summary,
    TaskConfig,
    TaskMode,
    TaskState,
)
from ..core.store import TaskStore
from ..theme import COLORS
from ..widgets.card import Card, StatCard

CHAPTER_STATUS = {
    "pending": "待执行",
    "running": "运行中",
    "success": "成功",
    "failed": "失败",
    "cancelled": "已取消",
    "skipped": "已跳过",
}

STATUS_COLOR = {
    "running": COLORS["accent"],
    "success": COLORS["success"],
    "failed": COLORS["danger"],
    "cancelled": COLORS["text_muted"],
    "pending": COLORS["text_muted"],
    "skipped": COLORS["text_muted"],
}


class MonitorPage(QWidget):
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()
    goto_config_requested = Signal()
    goto_log_requested = Signal()

    def __init__(self, store: TaskStore, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self._rows: dict[str, int] = {}
        self._build()
        self._connect()
        self._apply_state(store.state)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---- 构建 ----

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_empty())
        self.stack.addWidget(self._build_scroll_content())

    def _build_scroll_content(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._build_content())
        return scroll

    def _build_empty(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 24, 32, 24)

        layout.addStretch()
        title = QLabel("尚无运行中的任务")
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        desc = QLabel("在任务配置页填写账号与参数后开始任务。")
        desc.setObjectName("Caption")
        desc.setAlignment(Qt.AlignCenter)

        button = QPushButton("前往任务配置")
        button.clicked.connect(self.goto_config_requested.emit)
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(button)
        button_row.addStretch()

        layout.addWidget(title)
        layout.addSpacing(6)
        layout.addWidget(desc)
        layout.addSpacing(16)
        layout.addLayout(button_row)
        layout.addStretch()
        return page

    def _build_content(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 18, 32, 20)
        layout.setSpacing(14)

        stats = QHBoxLayout()
        stats.setSpacing(0)
        self.status_stat = StatCard("STATUS / 状态", "—")
        self.progress_stat = StatCard("PROGRESS / 进度", "0 / 0")
        self.result_stat = StatCard("RESULT / 成功 · 失败", "0 / 0")
        self.elapsed_stat = StatCard("ELAPSED / 已运行", "00:00:00")
        cards = (self.status_stat, self.progress_stat, self.result_stat, self.elapsed_stat)
        for card in cards:
            stats.addWidget(card, 1)
        cards[-1].set_last(True)
        layout.addLayout(stats)

        self.state_banner = QLabel("")
        self.state_banner.setObjectName("StateBanner")
        self.state_banner.setWordWrap(True)
        self.state_banner.setAccessibleName("状态提示")
        layout.addWidget(self.state_banner)

        layout.addWidget(self._build_info_card())
        layout.addWidget(self._build_chapters_card(), 1)
        layout.addWidget(self._build_error_card())
        layout.addLayout(self._build_footer())
        return page

    def _build_info_card(self) -> Card:
        card = Card("当前任务", index="06", aside="Summary")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(4)

        self.info_type = self._value_label()
        self.info_course = self._value_label()
        self.info_unit = self._value_label()
        self.info_param = self._value_label()
        self.info_start = self._value_label()
        self.info_way1 = self._value_label()
        self.info_way2 = self._value_label()
        self.way1_key = self._key_label("方式1")
        self.way2_key = self._key_label("方式2")

        grid.addWidget(self._key_label("类型"), 0, 0)
        grid.addWidget(self.info_type, 0, 1)
        grid.addWidget(self._key_label("课程"), 0, 2)
        grid.addWidget(self.info_course, 0, 3)
        grid.addWidget(self._key_label("单元"), 1, 0)
        grid.addWidget(self.info_unit, 1, 1)
        grid.addWidget(self._key_label("参数"), 1, 2)
        grid.addWidget(self.info_param, 1, 3)
        grid.addWidget(self._key_label("开始"), 2, 0)
        grid.addWidget(self.info_start, 2, 1, 1, 3)
        grid.addWidget(self.way1_key, 3, 0)
        grid.addWidget(self.info_way1, 3, 1)
        grid.addWidget(self.way2_key, 3, 2)
        grid.addWidget(self.info_way2, 3, 3)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        card.add_layout(grid)
        return card

    def _build_chapters_card(self) -> Card:
        card = Card("章节明细", index="07", aside="Chapter Ledger")

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("ChapterProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setAccessibleName("章节进度")
        self.progress_label = QLabel("0 / 0 章节")
        self.progress_label.setObjectName("Caption")
        self.failed_only = QCheckBox("仅看失败")
        self.failed_only.toggled.connect(self._apply_failed_filter_all)

        toolbar.addWidget(self.progress_bar, 1)
        toolbar.addWidget(self.progress_label)
        toolbar.addWidget(self.failed_only)
        card.add_layout(toolbar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["章节", "状态", "耗时", "说明"])
        self.table.setAccessibleName("章节明细表")
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setColumnWidth(3, 240)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setMinimumHeight(180)

        card.add_widget(self.table)
        return card

    def _build_error_card(self) -> Card:
        card = Card("错误摘要", index="08", aside="Errors")
        self.error_empty = QLabel("暂无错误")
        self.error_empty.setObjectName("Muted")
        self.error_list = QListWidget()
        self.error_list.setAccessibleName("错误摘要列表")
        self.error_list.setMaximumHeight(110)
        self.error_list.setVisible(False)
        card.add_widget(self.error_empty)
        card.add_widget(self.error_list)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch()
        self.error_retry_button = QPushButton("返回配置重试")
        self.error_retry_button.setAccessibleName("返回任务配置重试")
        self.error_retry_button.clicked.connect(
            lambda _checked=False: self.goto_config_requested.emit()
        )
        self.error_log_button = QPushButton("查看运行日志")
        self.error_log_button.setAccessibleName("查看运行日志")
        self.error_log_button.clicked.connect(
            lambda _checked=False: self.goto_log_requested.emit()
        )
        actions.addWidget(self.error_retry_button)
        actions.addWidget(self.error_log_button)
        card.add_layout(actions)
        self.error_retry_button.setVisible(False)
        self.error_log_button.setVisible(False)
        return card

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch()

        self.pause_button = QPushButton("暂停")
        self.resume_button = QPushButton("继续")
        self.stop_button = QPushButton("停止")
        self.stop_button.setObjectName("DangerText")

        self.pause_button.clicked.connect(self.pause_requested.emit)
        self.resume_button.clicked.connect(self.resume_requested.emit)
        self.stop_button.clicked.connect(self.stop_requested.emit)

        footer.addWidget(self.pause_button)
        footer.addWidget(self.resume_button)
        footer.addWidget(self.stop_button)
        return footer

    def _key_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Muted")
        return label

    def _value_label(self) -> QLabel:
        label = QLabel("—")
        label.setWordWrap(True)
        return label

    # ---- 数据绑定 ----

    def _connect(self) -> None:
        self.store.state_changed.connect(self._apply_state)
        self.store.config_changed.connect(self._apply_config)
        self.store.chapter_updated.connect(self._on_chapter)
        self.store.chapters_reset.connect(self._reset_chapters)
        self.store.progress_changed.connect(self._on_progress)
        self.store.summary_ready.connect(self._on_summary)

    def _apply_config(self, config: TaskConfig) -> None:
        self.info_type.setText(config.mode.label)
        self.info_course.setText(config.course_name or "—")
        self.info_unit.setText(config.unit_label)
        self.info_param.setText(config.current_param().describe())
        self.info_start.setText("—")
        self.info_way1.setText("0 / 0")
        self.info_way2.setText("0 / 0")
        show_way = config.mode is TaskMode.ACCURACY
        for widget in (
            self.way1_key,
            self.info_way1,
            self.way2_key,
            self.info_way2,
        ):
            widget.setVisible(show_way)

    def _apply_state(self, state: TaskState) -> None:
        self.status_stat.set_value(state.label, STATE_TONE[state])
        self.stack.setCurrentIndex(0 if state in (TaskState.IDLE, TaskState.READY) else 1)
        self._apply_buttons(state)
        self._update_state_banner(state)
        if state is TaskState.RUNNING and self.store.started_at:
            self.info_start.setText(self.store.started_at.strftime("%Y-%m-%d %H:%M:%S"))
        if state in (TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED):
            self._tick(force=True)

    def _counts_text(self) -> str:
        chapters = self.store.chapters
        succeeded = sum(1 for chapter in chapters if chapter.status == "success")
        failed = sum(1 for chapter in chapters if chapter.status == "failed")
        skipped = sum(1 for chapter in chapters if chapter.status == "skipped")
        return "成功 %d · 失败 %d · 跳过 %d" % (succeeded, failed, skipped)

    def _update_state_banner(self, state: TaskState) -> None:
        if state is TaskState.STARTING:
            text = "正在启动任务：正在登录并加载课程信息，请稍候；如长时间无响应可点击“停止”。"
        elif state is TaskState.RUNNING:
            text = "任务运行中：暂停会在当前章节或下一次请求边界生效；停止后已提交章节不会回滚。"
        elif state is TaskState.PAUSING:
            text = "暂停中：正在等待当前章节结束，尚未完全暂停。"
        elif state is TaskState.PAUSED:
            text = "已暂停：点击“继续”恢复任务，或点击“停止”结束任务。"
        elif state is TaskState.STOPPING:
            text = "停止中：正在等待当前请求结束；不会提交新的章节。"
        elif state is TaskState.COMPLETED:
            text = "任务完成：%s。可返回任务配置继续，或到运行日志查看记录。" % self._counts_text()
        elif state is TaskState.FAILED:
            text = "任务失败：%s。请查看错误摘要与运行日志后重试。" % self._counts_text()
        elif state is TaskState.CANCELLED:
            text = "任务已停止：%s。可返回任务配置重新开始。" % self._counts_text()
        else:
            text = ""
        self.state_banner.setText(text)
        self.state_banner.setVisible(bool(text))

    def _apply_buttons(self, state: TaskState) -> None:
        show_pause = state in (TaskState.RUNNING, TaskState.PAUSING)
        self.pause_button.setVisible(show_pause)
        self.pause_button.setEnabled(state is TaskState.RUNNING)

        self.resume_button.setVisible(state is TaskState.PAUSED)
        self.resume_button.setEnabled(state is TaskState.PAUSED)

        show_stop = state in (
            TaskState.STARTING,
            TaskState.RUNNING,
            TaskState.PAUSING,
            TaskState.PAUSED,
            TaskState.STOPPING,
        )
        self.stop_button.setVisible(show_stop)
        self.stop_button.setEnabled(show_stop and state is not TaskState.STOPPING)

    def _on_chapter(self, record: ChapterRecord) -> None:
        key = record.chapter_id or record.name
        row = self._rows.get(key)
        if row is None:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column in range(4):
                self.table.setItem(row, column, QTableWidgetItem(""))
            self._rows[key] = row
            name_item = self.table.item(row, 0)
            name_item.setText(record.name)
            name_item.setToolTip(record.name)

        status_item = self.table.item(row, 1)
        status_item.setText(CHAPTER_STATUS.get(record.status, record.status))
        status_item.setForeground(
            QColor(STATUS_COLOR.get(record.status, COLORS["text_primary"]))
        )

        duration = f"{record.duration_ms / 1000:.1f}s" if record.duration_ms else "—"
        self.table.item(row, 2).setText(duration)
        detail_item = self.table.item(row, 3)
        detail_item.setText(record.detail)
        detail_item.setToolTip(record.detail)
        self._apply_failed_filter(row)
        self._update_result_stat()
        self._update_state_banner(self.store.state)

    def _update_result_stat(self) -> None:
        succeeded = sum(1 for chapter in self.store.chapters if chapter.status == "success")
        failed = sum(1 for chapter in self.store.chapters if chapter.status == "failed")
        tone = "danger" if failed else ""
        self.result_stat.set_value(f"{succeeded} / {failed}", tone)

    def _reset_chapters(self) -> None:
        self.table.setRowCount(0)
        self._rows.clear()
        self.error_list.clear()
        self.error_list.setVisible(False)
        self.error_empty.setVisible(True)
        self.error_retry_button.setVisible(False)
        self.error_log_button.setVisible(False)
        self.result_stat.set_value("0 / 0", "")
        self.info_way1.setText("0 / 0")
        self.info_way2.setText("0 / 0")

    def _on_progress(self, done: int, total: int) -> None:
        if total <= 0:
            # 章节总数在正确率模式下不可预知，展示不确定进度
            self.progress_bar.setRange(0, 0)
            self.progress_label.setText(f"已完成 {done} 章节（总数未知）")
            self.progress_stat.set_value(f"已完成 {done}")
            return
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(done)
        self.progress_label.setText(f"{done} / {total} 章节")
        self.progress_stat.set_value(f"{done} / {total}")

    def _on_summary(self, summary: Summary) -> None:
        tone = "danger" if summary.failed else "success"
        self.result_stat.set_value(f"{summary.succeeded} / {summary.failed}", tone)
        self.info_way1.setText(f"{summary.way1_succeeded} / {summary.way1_failed}")
        self.info_way2.setText(f"{summary.way2_succeeded} / {summary.way2_failed}")
        self.error_list.clear()
        for name in summary.errors:
            self.error_list.addItem(name)
        self.error_list.setVisible(bool(summary.errors))
        self.error_empty.setVisible(not summary.errors)
        self.error_retry_button.setVisible(bool(summary.errors))
        self.error_log_button.setVisible(bool(summary.errors))
        self._update_state_banner(self.store.state)

    def _apply_failed_filter(self, row: int) -> None:
        if not self.failed_only.isChecked():
            self.table.setRowHidden(row, False)
            return
        status_item = self.table.item(row, 1)
        failed = status_item is not None and status_item.text() == CHAPTER_STATUS["failed"]
        self.table.setRowHidden(row, not failed)

    def _apply_failed_filter_all(self, *_) -> None:
        for row in range(self.table.rowCount()):
            self._apply_failed_filter(row)

    def _tick(self, force: bool = False) -> None:
        if not force and self.store.state not in ACTIVE_STATES:
            return
        if not self.store.started_at:
            return
        elapsed = int((datetime.now() - self.store.started_at).total_seconds())
        hours, remainder = divmod(elapsed, 3600)
        minutes, seconds = divmod(remainder, 60)
        self.elapsed_stat.set_value(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
