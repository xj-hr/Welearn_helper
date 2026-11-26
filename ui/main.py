"""Welearn Helper 桌面界面入口。

界面不直接发起网络请求，所有自动化动作由同目录外的 ui_sidecar.py 子进程完成。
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

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
