"""Welearn Helper 桌面界面入口。

自动化任务在进程内由 ``ui/app/core/core_runner.py`` 调度 ``core`` 完成，
不再依赖 sidecar 子进程。
运行：python ui/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.theme import apply_theme


def _asset_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", ROOT.parent))
    return base / "assets" / name


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Welearn Helper")
    app.setOrganizationName("WelearnHelper")
    icon = QIcon(str(_asset_path("app.ico")))
    if not icon.isNull():
        app.setWindowIcon(icon)
    apply_theme(app)

    window = MainWindow(log_to_file=True)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
