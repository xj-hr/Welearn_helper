"""设置与关于页：存储路径、安全说明、合规声明与版本信息。"""

from __future__ import annotations

import os
import platform as platform_module
import re
import struct
import sys
from datetime import datetime
from pathlib import Path

import PySide6
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.path_actions import open_directory
from ..theme import COLORS
from ..widgets.card import Card
from core.logging import get_log_path
from core.version import APP_VERSION

UPSTREAM_URL = "https://github.com/Avenshy/WELearnToSleeep"
MAINTAINER_URL = "https://github.com/xj-hr/Welearn_helper"
UPSTREAM_NAME = "Avenshy/WELearnToSleeep"
MAINTAINER_NAME = "xj-hr/Welearn_helper"


def app_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "WelearnHelper"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "WelearnHelper"


def _has_authenticode(path: Path) -> bool:
    """检查 PE 文件是否包含 Authenticode 签名；不校验证书链。"""
    try:
        with path.open("rb") as handle:
            header = handle.read(4096)
        if len(header) < 0x40:
            return False
        pe_offset = struct.unpack_from("<I", header, 0x3C)[0]
        if pe_offset + 24 > len(header) or header[pe_offset:pe_offset + 4] != b"PE\0\0":
            return False
        optional = pe_offset + 24
        if optional + 2 > len(header):
            return False
        magic = struct.unpack_from("<H", header, optional)[0]
        if magic == 0x10B:
            data_dir = optional + 96
        elif magic == 0x20B:
            data_dir = optional + 112
        else:
            return False
        entry = data_dir + 4 * 8
        if entry + 8 > len(header):
            return False
        size = struct.unpack_from("<I", header, entry + 4)[0]
        return size > 0
    except (OSError, struct.error):
        return False


class SettingsPage(QWidget):
    def __init__(self, parent=None, data_dir=None) -> None:
        super().__init__(parent)
        self._data_dir = Path(data_dir) if data_dir else app_data_dir()
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root.addWidget(scroll)

        container = QWidget()
        content = QHBoxLayout(container)
        content.setContentsMargins(32, 18, 28, 24)
        content.setSpacing(34)
        scroll.setWidget(container)

        left = QVBoxLayout()
        left.setSpacing(14)
        left.addWidget(self._build_storage_card())
        left.addWidget(self._build_security_card())
        left.addWidget(self._build_compliance_card())
        left.addWidget(self._build_diagnostics_card())
        left.addStretch()
        content.addLayout(left, 1)

        right_wrap = QWidget()
        right_wrap.setFixedWidth(320)
        right = QVBoxLayout(right_wrap)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(14)
        right.addWidget(self._build_about_card())
        right.addWidget(self._build_colophon())
        right.addStretch()
        content.addWidget(right_wrap)

    def _build_storage_card(self) -> Card:
        card = Card(
            "存储",
            "配置文件与日志均保存在本机，不上传。",
            index="09",
            aside="Storage",
        )

        data_dir = self._data_dir
        active_log = get_log_path()
        log_dir = active_log.parent if active_log else data_dir / "logs"

        card.add_layout(self._path_row("配置目录", data_dir))
        card.add_layout(self._path_row("日志目录", log_dir))

        note = QLabel("日志按日期写入上述目录，用户名脱敏，密码不落盘。")
        note.setObjectName("Muted")
        card.add_widget(note)
        return card

    def _path_row(self, title: str, path: Path) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)

        name = QLabel(title)
        name.setObjectName("Caption")
        name.setFixedWidth(64)

        value = QLabel(str(path))
        value.setObjectName("Muted")
        value.setTextInteractionFlags(Qt.TextSelectableByMouse)

        button = QPushButton("打开")
        button.setFixedWidth(64)
        button.setAccessibleName("打开%s目录" % title)
        button.clicked.connect(lambda: self._open_dir(path))

        row.addWidget(name)
        row.addWidget(value, 1)
        row.addWidget(button)
        return row

    def _build_diagnostics_card(self) -> Card:
        card = Card(
            "诊断",
            "反馈问题时请附上以下信息，密码不会出现在其中。",
            index="12",
            aside="Diagnostics",
        )
        for title, value in self._diagnostic_values().items():
            card.add_layout(self._info_row(title, value))

        copy_button = QPushButton("复制诊断信息")
        copy_button.clicked.connect(self._copy_diagnostics)
        card.add_widget(copy_button)
        return card

    def _diagnostic_values(self) -> dict:
        data_dir = str(self._data_dir)
        active_log = get_log_path()
        log_dir = str(active_log.parent) if active_log else str(self._data_dir / "logs")

        tls_version = "不可用"
        try:
            import tls_client

            value = getattr(tls_client, "__version__", "unknown")
            if not isinstance(value, str):
                value = getattr(value, "__version__", "unknown")
            tls_version = str(value)
        except Exception:
            pass

        return {
            "版本": APP_VERSION,
            "运行方式": "打包" if getattr(sys, "frozen", False) else "源码",
            "程序路径": sys.executable,
            "数据目录": data_dir,
            "日志目录": log_dir,
            "Python": platform_module.python_version(),
            "PySide6": getattr(PySide6, "__version__", "unknown"),
            "tls_client": tls_version,
            "系统时间": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
            "签名": self._signature_text(),
        }

    def _signature_text(self) -> str:
        if not getattr(sys, "frozen", False):
            return "源码运行"
        return "已签名（未校验）" if _has_authenticode(Path(sys.executable)) else "未签名"

    @staticmethod
    def _redact_paths(text: str) -> str:
        value = re.sub(r"(?i)([a-z]:\\Users\\)[^\\]+", r"\1***", str(text))
        home = str(Path.home())
        if home:
            value = value.replace(home, str(Path(home).parent / "***"))
        return value

    def _diagnostics_text(self) -> str:
        return "\n".join(
            "%s: %s" % (title, self._redact_paths(str(value)))
            for title, value in self._diagnostic_values().items()
        )

    def _copy_diagnostics(self) -> None:
        QApplication.clipboard().setText(self._diagnostics_text())

    def _info_row(self, title: str, value) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        name = QLabel(title)
        name.setObjectName("Caption")
        name.setFixedWidth(64)
        text = QLabel(str(value))
        text.setObjectName("Muted")
        text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text.setWordWrap(True)
        row.addWidget(name)
        row.addWidget(text, 1)
        return row

    def _build_security_card(self) -> Card:
        card = Card("安全与隐私", index="10", aside="Privacy")
        for text in (
            "· 默认不保存密码，密码不写入配置文件、日志或命令行；关闭程序后从内存释放。",
            "· 「记住密码」需要系统凭据库支持，当前未提供。",
            "· 日志写入前对用户名脱敏，密码永不写入日志。",
            "· 不采集遥测数据，不向第三方发送任何信息。",
        ):
            card.add_widget(self._paragraph(text))
        return card

    def _build_compliance_card(self) -> Card:
        card = Card("合规与免责", index="11", aside="Compliance")
        for text in (
            "· 本工具通过自动化请求模拟学习行为，可能违反平台用户协议。",
            "· 可能导致账号受限、学习记录无效等后果，由使用者自行承担。",
            "· 请勿用于替代实际学习，请遵守所在机构的规定。",
            "· 本项目沿用上游 GPLv3 声明，分发时需保留版权与许可信息。",
        ):
            label = self._paragraph(text)
            card.add_widget(label)
        return card

    def _build_about_card(self) -> Card:
        card = Card("关于", index="13", aside="Colophon")
        card.add_widget(self._paragraph(f"Welearn Helper {APP_VERSION}"))

        link_style = 'style="color:%s;text-decoration:none;"' % COLORS["brand_primary"]
        upstream = QLabel(
            f'上游项目：<a {link_style} href="{UPSTREAM_URL}">{UPSTREAM_NAME}</a>'
        )
        upstream.setToolTip(UPSTREAM_URL)
        upstream.setOpenExternalLinks(True)
        upstream.setWordWrap(True)
        upstream.setObjectName("Caption")
        card.add_widget(upstream)

        maintainer = QLabel(
            f'维护仓库：<a {link_style} href="{MAINTAINER_URL}">{MAINTAINER_NAME}</a>'
        )
        maintainer.setToolTip(MAINTAINER_URL)
        maintainer.setOpenExternalLinks(True)
        maintainer.setWordWrap(True)
        maintainer.setObjectName("Caption")
        card.add_widget(maintainer)

        card.add_widget(self._paragraph("许可：GPLv3（沿用上游声明）"))
        card.add_widget(self._paragraph("界面：PySide6，任务由进程内 core 执行器调度。"))
        return card

    def _build_colophon(self) -> QWidget:
        card = Card()
        seal = QLabel("仅供学习\n请遵守平台使用条款")
        seal.setAlignment(Qt.AlignCenter)
        seal.setObjectName("Muted")
        card.add_widget(seal)
        return card

    def _paragraph(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Caption")
        label.setWordWrap(True)
        return label

    def _open_dir(self, path: Path) -> None:
        open_directory(path, self)
