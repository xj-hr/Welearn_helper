"""状态徽章。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QLabel, QWidget

from ..core.contract import STATE_TONE, TaskState


class StatusBadge(QLabel):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusBadge")
        self.set_state(TaskState.IDLE)

    def set_state(self, state: TaskState) -> None:
        self.setText(f"● {state.label}")
        self.setProperty("tone", STATE_TONE[state])
        self.style().unpolish(self)
        self.style().polish(self)
