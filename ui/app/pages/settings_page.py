"""设置与关于页：存储路径、安全说明、合规声明与版本信息。"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import COLORS
from ..widgets.card import Card

APP_VERSION = "0.4.0"
UPSTREAM_URL = "https://github.com/Avenshy/WELearnToSleeep"
MAINTAINER_URL = "https://github.com/YZBRH/Welearn_helper"


def app_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "WelearnHelper"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "WelearnHelper"


class SettingsPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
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
            index="06",
            aside="Storage",
        )

        data_dir = app_data_dir()
        log_dir = data_dir / "logs"

        card.add_layout(self._path_row("配置目录", data_dir))
        card.add_layout(self._path_row("日志目录", log_dir))

        note = QLabel("当前版本日志仅保存在内存中，尚未写入磁盘。")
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
        button.clicked.connect(lambda: self._open_dir(path))

        row.addWidget(name)
        row.addWidget(value, 1)
        row.addWidget(button)
        return row

    def _build_security_card(self) -> Card:
        card = Card("安全与隐私", index="07", aside="Privacy")
        for text in (
            "· 默认不保存密码，仅在本次运行的内存中持有，任务结束后清除。",
            "· 「记住密码」需要系统凭据库支持，骨架阶段未实现。",
            "· 日志写入前对用户名脱敏，密码永不写入日志。",
            "· 不采集遥测数据，不向第三方发送任何信息。",
        ):
            card.add_widget(self._paragraph(text))
        return card

    def _build_compliance_card(self) -> Card:
        card = Card("合规与免责", index="08", aside="Compliance")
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
        card = Card("关于", index="09", aside="Colophon")
        card.add_widget(self._paragraph(f"Welearn Helper {APP_VERSION}"))

        link_style = 'style="color:%s;text-decoration:none;"' % COLORS["brand_primary"]
        upstream = QLabel(
            f'上游项目：<a {link_style} href="{UPSTREAM_URL}">{UPSTREAM_URL}</a>'
        )
        upstream.setOpenExternalLinks(True)
        upstream.setObjectName("Caption")
        card.add_widget(upstream)

        maintainer = QLabel(
            f'维护仓库：<a {link_style} href="{MAINTAINER_URL}">{MAINTAINER_URL}</a>'
        )
        maintainer.setOpenExternalLinks(True)
        maintainer.setObjectName("Caption")
        card.add_widget(maintainer)

        card.add_widget(self._paragraph("许可：GPLv3（沿用上游声明）"))
        card.add_widget(self._paragraph("界面：PySide6，通过本地适配进程执行自动化任务。"))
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
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
