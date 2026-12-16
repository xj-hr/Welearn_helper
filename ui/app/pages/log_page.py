"""运行日志页：分级展示、过滤、清空与导出。"""

from __future__ import annotations

import csv
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.contract import LogRecord
from ..core.store import TaskStore
from ..theme import COLORS, mono_font

LEVEL_OPTIONS = (
    ("全部级别", ""),
    ("信息", "info"),
    ("成功", "success"),
    ("警告", "warning"),
    ("错误", "error"),
)

LEVEL_LABELS = {
    "info": "信息",
    "success": "成功",
    "warning": "警告",
    "error": "错误",
}

LEVEL_COLORS = {
    "info": COLORS["text_muted"],
    "success": COLORS["success"],
    "warning": COLORS["warning"],
    "error": COLORS["danger"],
}


class LogPage(QWidget):
    def __init__(self, store: TaskStore, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self._row_records: list[LogRecord] = []
        self._build()
        self._connect()
        self._rebuild()

    # ---- 构建 ----

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 18, 32, 20)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        level_label = QLabel("级别")
        level_label.setObjectName("Caption")
        self.level_combo = QComboBox()
        self.level_combo.setAccessibleName("日志级别")
        for label, value in LEVEL_OPTIONS:
            self.level_combo.addItem(label, value)
        self.level_combo.setFixedWidth(112)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索关键字")
        self.search_edit.setAccessibleName("搜索日志关键字")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(240)

        self.auto_scroll = QCheckBox("自动滚动")
        self.auto_scroll.setChecked(True)

        self.clear_button = QPushButton("清空")
        self.export_button = QPushButton("导出")

        toolbar.addWidget(level_label)
        toolbar.addWidget(self.level_combo)
        toolbar.addWidget(self.search_edit)
        toolbar.addStretch()
        toolbar.addWidget(self.auto_scroll)
        toolbar.addWidget(self.clear_button)
        toolbar.addWidget(self.export_button)
        root.addLayout(toolbar)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_empty())
        self.stack.addWidget(self._build_table())

        self.count_label = QLabel("共 0 条 · 错误 0 · 警告 0")
        self.count_label.setObjectName("Muted")
        root.addWidget(self.count_label)

    def _build_empty(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        hint = QLabel("暂无日志，启动任务后此处显示运行记录。")
        hint.setObjectName("Caption")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)
        layout.addStretch()
        return page

    def _build_table(self) -> QTableWidget:
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["时间", "级别", "来源", "消息"])
        self.table.setAccessibleName("运行日志表")
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(False)

        header = self.table.horizontalHeader()
        header.resizeSection(0, 84)
        header.resizeSection(1, 56)
        header.resizeSection(2, 76)
        header.setStretchLastSection(True)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setDefaultSectionSize(38)
        return self.table

    def _connect(self) -> None:
        self.store.log_added.connect(self._on_log_added)
        self.store.log_trimmed.connect(self._on_log_trimmed)
        self.store.logs_cleared.connect(self._rebuild)
        self.level_combo.currentIndexChanged.connect(self._rebuild)
        self.search_edit.textChanged.connect(self._rebuild)
        self.clear_button.clicked.connect(self._clear_logs)
        self.export_button.clicked.connect(self._export_logs)

    # ---- 过滤与渲染 ----

    def _matches(self, record: LogRecord) -> bool:
        level = self.level_combo.currentData()
        if level and record.level != level:
            return False
        keyword = self.search_edit.text().strip()
        if keyword and keyword not in record.message and keyword not in record.source:
            return False
        return True

    def _on_log_added(self, record: LogRecord) -> None:
        if self._matches(record):
            at_bottom = self._at_bottom()
            self._append_row(record)
            if self.auto_scroll.isChecked() and at_bottom:
                self.table.scrollToBottom()
        self._update_view()

    def _on_log_trimmed(self, record: LogRecord) -> None:
        for index, existing in enumerate(self._row_records):
            if existing is record:
                self.table.removeRow(index)
                del self._row_records[index]
                return

    def _append_row(self, record: LogRecord) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self._row_records.append(record)

        time_item = QTableWidgetItem(record.ts.strftime("%H:%M:%S"))
        time_item.setForeground(QColor(COLORS["text_muted"]))
        time_item.setFont(mono_font(9))
        level_item = QTableWidgetItem(LEVEL_LABELS.get(record.level, record.level))
        level_item.setForeground(QColor(LEVEL_COLORS.get(record.level, COLORS["text_primary"])))
        level_item.setFont(mono_font(9))
        source_item = QTableWidgetItem(record.source)
        source_item.setForeground(QColor(COLORS["text_muted"]))
        source_item.setFont(mono_font(9))
        message_item = QTableWidgetItem(record.message)

        self.table.setItem(row, 0, time_item)
        self.table.setItem(row, 1, level_item)
        self.table.setItem(row, 2, source_item)
        self.table.setItem(row, 3, message_item)

    def _at_bottom(self) -> bool:
        bar = self.table.verticalScrollBar()
        return bar.value() >= bar.maximum() - 4

    def _rebuild(self, *_) -> None:
        self.table.setRowCount(0)
        self._row_records = []
        for record in self.store.logs:
            if self._matches(record):
                self._append_row(record)
        if self.auto_scroll.isChecked():
            self.table.scrollToBottom()
        self._update_view()

    def _update_view(self) -> None:
        has_rows = self.table.rowCount() > 0
        self.stack.setCurrentIndex(1 if has_rows else 0)

        errors = sum(1 for record in self.store.logs if record.level == "error")
        warnings = sum(1 for record in self.store.logs if record.level == "warning")
        self.count_label.setText(
            f"共 {len(self.store.logs)} 条 · 显示 {self.table.rowCount()} 条 · "
            f"错误 {errors} · 警告 {warnings}"
        )

    # ---- 操作 ----

    def _clear_logs(self) -> None:
        visible = [record for record in self.store.logs if self._matches(record)]
        if not visible:
            QMessageBox.information(self, "清空日志", "当前视图没有可清空的日志。")
            return
        hidden = len(self.store.logs) - len(visible)
        if hidden:
            message = (
                "将清空当前视图中的 %d 条日志，另有 %d 条未显示日志保留；此操作不可撤销。"
                % (len(visible), hidden)
            )
        else:
            message = "将清空全部 %d 条日志记录，此操作不可撤销。" % len(visible)
        answer = QMessageBox.question(
            self,
            "清空日志",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.store.remove_logs(visible)

    def _export_logs(self) -> None:
        records = [record for record in self.store.logs if self._matches(record)]
        if not records:
            QMessageBox.information(self, "导出日志", "当前没有可导出的日志。")
            return

        default_name = f"welearn-log-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
        path, selected = QFileDialog.getSaveFileName(
            self,
            "导出日志",
            default_name,
            "日志文件 (*.log);;CSV 文件 (*.csv)",
        )
        if not path:
            return

        try:
            if path.lower().endswith(".csv"):
                self._write_csv(path, records)
            else:
                self._write_text(path, records)
        except OSError as exc:
            QMessageBox.warning(self, "导出失败", f"无法写入文件：{exc}")

    def _write_text(self, path: str, records: list[LogRecord]) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            for record in records:
                level = LEVEL_LABELS.get(record.level, record.level)
                handle.write(
                    f"{record.ts.strftime('%Y-%m-%d %H:%M:%S')} {level} "
                    f"{record.source} {record.message}\n"
                )

    def _write_csv(self, path: str, records: list[LogRecord]) -> None:
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["时间", "级别", "来源", "消息"])
            for record in records:
                writer.writerow(
                    [
                        record.ts.strftime("%Y-%m-%d %H:%M:%S"),
                        LEVEL_LABELS.get(record.level, record.level),
                        record.source,
                        record.message,
                    ]
                )
