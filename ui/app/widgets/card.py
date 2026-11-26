"""通用容器组件。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class Card(QFrame):
    """带标题与说明的内容卡片。"""

    def __init__(
        self,
        title: str = "",
        description: str = "",
        parent: Optional[QFrame] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 16, 16, 16)
        self._layout.setSpacing(12)

        if title:
            title_label = QLabel(title)
            title_label.setObjectName("SectionTitle")
            self._layout.addWidget(title_label)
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
    """监控页统计卡：标题在上，数值在下。"""

    def __init__(self, title: str, value: str = "—", parent: Optional[QFrame] = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("Caption")
        layout.addWidget(title_label)

        self.value_label = QLabel(value)
        self.value_label.setObjectName("StatValue")
        layout.addWidget(self.value_label)

    def set_value(self, text: str, tone: str = "") -> None:
        self.value_label.setText(text)
        self.value_label.setProperty("tone", tone)
        self.value_label.style().unpolish(self.value_label)
        self.value_label.style().polish(self.value_label)
