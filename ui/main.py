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

from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Welearn Helper")
    app.setOrganizationName("WelearnHelper")
    apply_theme(app)

    window = MainWindow(log_to_file=True)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
