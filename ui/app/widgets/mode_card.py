"""任务类型选择卡片。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QRadioButton, QVBoxLayout, QWidget

from ..core.contract import TaskMode
from ..theme import display_font


class ModeCard(QFrame):
    clicked = Signal(object)

    def __init__(
        self,
        mode: TaskMode,
        title: str,
        description: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self.setObjectName("ModeCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("selected", False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        self.radio = QRadioButton(title)
        self.radio.setFont(display_font(12))
        layout.addWidget(self.radio)

        desc = QLabel(description)
        desc.setObjectName("Caption")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        self.radio.toggled.connect(self._sync_selected)

    def mousePressEvent(self, event) -> None:
        if self.isEnabled():
            self.radio.setChecked(True)
            self.clicked.emit(self.mode)
        super().mousePressEvent(event)

    def _sync_selected(self, checked: bool) -> None:
        self.setProperty("selected", checked)
        self.style().unpolish(self)
        self.style().polish(self)
        if checked:
            self.clicked.emit(self.mode)
