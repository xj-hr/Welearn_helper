"""Welearn Helper 桌面界面入口。

自动化任务在进程内由 ``ui/app/core/core_runner.py`` 调度 ``core`` 完成，
不再依赖 sidecar 子进程。
运行：python ui/main.py
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from app.pages.settings_page import APP_VERSION
from app.theme import apply_theme
from core.logging import log_exception, log_line, setup_file_logging_safe
from core.settings import resolve_config_dir


def _asset_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", ROOT.parent))
    return base / "assets" / name


def _module_version(module, fallback: str = "unknown") -> str:
    value = getattr(module, "__version__", fallback)
    if not isinstance(value, str):
        value = getattr(value, "__version__", fallback)
    return str(value)


def _check_runtime_dependencies():
    """检查 tls_client 及其本机 DLL；返回 (是否可用, 描述)。"""
    try:
        import tls_client
    except Exception as exc:
        return False, "无法加载 tls_client：%s" % exc

    module_file = getattr(tls_client, "__file__", "") or ""
    if not module_file:
        return False, "无法定位 tls_client 安装目录"
    deps = Path(module_file).resolve().parent / "dependencies"
    dlls = sorted(deps.glob("tls-client*64*.dll"))
    if not dlls:
        return False, "缺少 tls_client 运行库：%s" % deps
    return True, "tls_client=%s dll=%s" % (
        _module_version(tls_client),
        dlls[0].name,
    )


def _install_excepthook(log_path) -> None:
    def handle(exc_type, exc_value, exc_tb) -> None:
        try:
            log_exception("崩溃", (exc_type, exc_value, exc_tb))
        except Exception:
            pass
        try:
            detail = "".join(
                traceback.format_exception_only(exc_type, exc_value)
            ).strip()
            QMessageBox.critical(
                None,
                "Welearn Helper",
                "程序遇到异常：\n%s\n\n日志：%s"
                % (detail, log_path or "不可用"),
            )
        except Exception:
            pass

    sys.excepthook = handle


def _log_startup(log_path, data_dir: Path, app: QApplication) -> None:
    try:
        import platform as platform_module

        import PySide6
        import tls_client

        log_line(
            "info",
            "启动",
            "version=%s frozen=%s python=%s pyside=%s tls_client=%s os=%s qt=%s"
            % (
                APP_VERSION,
                bool(getattr(sys, "frozen", False)),
                sys.version.split()[0],
                getattr(PySide6, "__version__", "unknown"),
                _module_version(tls_client),
                platform_module.platform(),
                app.platformName(),
            ),
        )
        log_line(
            "info",
            "启动",
            "exe=%s data_dir=%s log=%s"
            % (sys.executable, data_dir, log_path or "unavailable"),
        )
    except Exception:
        pass


def main() -> int:
    log_path = setup_file_logging_safe()
    _install_excepthook(log_path)
    data_dir = resolve_config_dir()

    app = QApplication(sys.argv)
    app.setApplicationName("Welearn Helper")
    app.setOrganizationName("WelearnHelper")
    icon = QIcon(str(_asset_path("app.ico")))
    if not icon.isNull():
        app.setWindowIcon(icon)

    available, detail = _check_runtime_dependencies()
    log_line("info" if available else "error", "启动", detail)
    if not available:
        QMessageBox.critical(
            None,
            "Welearn Helper",
            "缺少运行依赖：\n%s\n\n请重新解压发布包；"
            "若文件被杀毒软件隔离，请将其加入信任后重试。" % detail,
        )
        return 2

    _log_startup(log_path, data_dir, app)

    from app.main_window import MainWindow

    apply_theme(app)
    window = MainWindow(
        log_to_file=False,
        settings_path=str(data_dir / "settings.json"),
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
