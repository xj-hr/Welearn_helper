"""通用容器组件：编辑部纸感的分节卡片与统计单元。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ..theme import display_font, mono_font


class Card(QFrame):
    """带编号与英文旁注的分节容器。"""

    def __init__(
        self,
        title: str = "",
        description: str = "",
        index: str = "",
        aside: str = "",
        parent: Optional[QFrame] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 12, 0, 10)
        self._layout.setSpacing(8)

        if title:
            header = QHBoxLayout()
            header.setSpacing(10)
            if index:
                index_label = QLabel(index)
                index_label.setObjectName("SectionIndex")
                index_label.setFont(mono_font(9))
                header.addWidget(index_label)
            title_label = QLabel(title)
            title_label.setObjectName("SectionTitle")
            title_label.setFont(display_font(11.5))
            header.addWidget(title_label)
            header.addStretch()
            if aside:
                aside_label = QLabel(aside)
                aside_label.setObjectName("SectionAside")
                aside_label.setFont(mono_font(8))
                header.addWidget(aside_label)
            self._layout.addLayout(header)

        if description:
            desc_label = QLabel(description)
            desc_label.setObjectName("Caption")
            desc_label.setWordWrap(True)
            self._layout.addWidget(desc_label)

    def body(self) -> QVBoxLayout:
        return self._layout

    def add_widget(self, widget) -> None:
        self._layout.addWidget(widget)

    def add_layout(self, layout) -> None:
        self._layout.addLayout(layout)


class StatCard(QFrame):
    """监控页统计单元：英文键在上，数值在下。"""

    def __init__(self, title: str, value: str = "—", parent: Optional[QFrame] = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.setProperty("last", False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(5)

        title_label = QLabel(title)
        title_label.setObjectName("StatKey")
        layout.addWidget(title_label)

        self.value_label = QLabel(value)
        self.value_label.setObjectName("StatValue")
        self.value_label.setFont(mono_font(18, weight=QFont.Weight.Medium))
        layout.addWidget(self.value_label)

    def set_value(self, text: str, tone: str = "") -> None:
        self.value_label.setText(text)
        self.value_label.setProperty("tone", tone)
        self.value_label.style().unpolish(self.value_label)
        self.value_label.style().polish(self.value_label)

    def set_last(self, last: bool) -> None:
        self.setProperty("last", last)
        self.style().unpolish(self)
        self.style().polish(self)
