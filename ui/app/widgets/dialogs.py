"""统一确认/提示对话框：中文动作按钮文案，避免 Qt 标准 Yes/No 英文回退。"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox


def confirm(
    parent,
    title: str,
    text: str,
    accept_text: str,
    reject_text: str = "取消",
    default_reject: bool = True,
) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setText(text)
    accept_button = box.addButton(accept_text, QMessageBox.AcceptRole)
    reject_button = box.addButton(reject_text, QMessageBox.RejectRole)
    box.setDefaultButton(reject_button if default_reject else accept_button)
    box.setEscapeButton(reject_button)
    box.exec()
    return box.clickedButton() is accept_button


def _notify(parent, title: str, text: str, icon, button_text: str) -> None:
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    button = box.addButton(button_text, QMessageBox.AcceptRole)
    box.setDefaultButton(button)
    box.setEscapeButton(button)
    box.exec()


def warning(parent, title: str, text: str, button_text: str = "确定") -> None:
    _notify(parent, title, text, QMessageBox.Warning, button_text)


def info(parent, title: str, text: str, button_text: str = "确定") -> None:
    _notify(parent, title, text, QMessageBox.Information, button_text)
