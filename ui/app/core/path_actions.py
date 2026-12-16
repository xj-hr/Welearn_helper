"""本地目录打开统一入口：创建目录并处理失败提示。"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget

from ..widgets.dialogs import warning


def open_directory(path, parent: Optional[QWidget] = None) -> bool:
    directory = Path(path)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        warning(
            parent,
            "打开目录失败",
            "无法创建目录：\n%s\n%s" % (directory, exc),
        )
        return False
    try:
        opened = bool(QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))))
        detail = ""
    except Exception as exc:  # 平台插件异常时退化为可读提示
        opened = False
        detail = str(exc)
    if not opened:
        message = "无法打开目录：\n%s" % directory
        if detail:
            message += "\n%s" % detail
        warning(parent, "打开目录失败", message)
    return opened
