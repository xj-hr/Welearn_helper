"""Qt 测试支持：offscreen 应用与跳过条件。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI_ROOT = ROOT / "ui"
if str(UI_ROOT) not in sys.path:
    sys.path.insert(0, str(UI_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    HAS_QT = True
except ImportError:  # 未安装 PySide6 时，UI 测试整体跳过
    QApplication = None
    HAS_QT = False


def flush_deferred_deletes() -> None:
    """刷新延迟删除事件，避免 offscreen Qt 测试累积未释放控件导致退出崩溃。"""
    if not HAS_QT:
        return
    from PySide6.QtCore import QCoreApplication, QEvent

    app = QApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def ensure_app():
    if not HAS_QT:
        raise RuntimeError("PySide6 未安装")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    from app.theme import apply_theme

    apply_theme(app)
    return app
