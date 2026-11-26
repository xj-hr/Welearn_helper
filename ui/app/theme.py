"""设计令牌与全局样式表。

令牌数值与 docs/ui-architecture.md 第 6 节保持一致。
"""

from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

COLORS = {
    "bg_base": "#F6F7F9",
    "bg_surface": "#FFFFFF",
    "bg_subtle": "#EEF1F5",
    "border_default": "#E3E6EB",
    "border_strong": "#CBD2DC",
    "text_primary": "#1B1F24",
    "text_secondary": "#5B6472",
    "text_muted": "#8A94A6",
    "brand_primary": "#2563EB",
    "brand_hover": "#1D4ED8",
    "brand_soft": "#E8EFFD",
    "success": "#16A34A",
    "warning": "#D97706",
    "danger": "#DC2626",
    "info": "#0891B2",
}

FONT_CANDIDATES = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "PingFang SC",
)

QSS = """
QWidget {
    color: #1B1F24;
    font-size: 13px;
}

QMainWindow, QWidget#Root {
    background-color: #F6F7F9;
}

QWidget#Sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E3E6EB;
}

QWidget#Header {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E3E6EB;
}

QLabel#Brand {
    font-size: 15px;
    font-weight: 600;
}

QLabel#PageTitle {
    font-size: 18px;
    font-weight: 600;
}

QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 600;
}

QLabel#Caption {
    color: #5B6472;
    font-size: 12px;
}

QLabel#Muted {
    color: #8A94A6;
    font-size: 12px;
}

QLabel#FieldError {
    color: #DC2626;
    font-size: 12px;
}

QLabel#StatValue {
    font-size: 20px;
    font-weight: 600;
}

QLabel#StatValue[tone="success"] {
    color: #16A34A;
}

QLabel#StatValue[tone="danger"] {
    color: #DC2626;
}

QLabel#StatValue[tone="warning"] {
    color: #B45309;
}

QLabel#StatValue[tone="running"] {
    color: #2563EB;
}

QLabel#EmptyTitle {
    font-size: 16px;
    font-weight: 600;
}

QLabel#AccountChip {
    background-color: #EEF1F5;
    border-radius: 11px;
    padding: 3px 10px;
    color: #5B6472;
    font-size: 12px;
}

QLabel#StatusBadge {
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel#StatusBadge[tone="idle"] {
    background-color: #EEF1F5;
    color: #5B6472;
}

QLabel#StatusBadge[tone="ready"] {
    background-color: #E8EFFD;
    color: #2563EB;
}

QLabel#StatusBadge[tone="info"] {
    background-color: #E0F5FA;
    color: #0891B2;
}

QLabel#StatusBadge[tone="running"] {
    background-color: #E3F6EC;
    color: #15803D;
}

QLabel#StatusBadge[tone="warning"] {
    background-color: #FDF1E0;
    color: #B45309;
}

QLabel#StatusBadge[tone="success"] {
    background-color: #E3F6EC;
    color: #15803D;
}

QLabel#StatusBadge[tone="danger"] {
    background-color: #FDECEC;
    color: #DC2626;
}

QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 8px;
    padding: 0 14px;
    min-height: 32px;
}

QPushButton:hover {
    background-color: #FAFBFC;
    border-color: #CBD2DC;
}

QPushButton:pressed {
    background-color: #EEF1F5;
}

QPushButton:disabled {
    color: #8A94A6;
    background-color: #F4F6F9;
    border-color: #E9EDF2;
}

QPushButton#Primary {
    background-color: #2563EB;
    border: 1px solid #2563EB;
    color: #FFFFFF;
    font-weight: 600;
    min-height: 36px;
    padding: 0 20px;
}

QPushButton#Primary:hover {
    background-color: #1D4ED8;
    border-color: #1D4ED8;
}

QPushButton#Primary:disabled {
    background-color: #B9C9F2;
    border-color: #B9C9F2;
    color: #FFFFFF;
}

QPushButton#NavButton {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    color: #5B6472;
    padding: 0 12px;
    min-height: 36px;
    text-align: left;
}

QPushButton#NavButton:hover {
    background-color: #EEF1F5;
}

QPushButton#NavButton:checked {
    background-color: #E8EFFD;
    color: #2563EB;
    font-weight: 600;
}

QPushButton#DangerText {
    background-color: transparent;
    border: none;
    color: #DC2626;
    padding: 0 10px;
}

QPushButton#DangerText:hover {
    background-color: #FDECEC;
}

QPushButton#DangerText:disabled {
    color: #B9C0CC;
    background-color: transparent;
}

QPushButton#Ghost {
    background-color: transparent;
    border: none;
    color: #2563EB;
    padding: 0 6px;
}

QPushButton#Ghost:hover {
    background-color: #E8EFFD;
}

QToolButton {
    border: none;
    border-radius: 4px;
    padding: 2px 6px;
    color: #5B6472;
}

QToolButton:hover {
    background-color: #EEF1F5;
}

QFrame#Card, QFrame#StatCard {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 8px;
}

QFrame#ModeCard {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 8px;
}

QFrame#ModeCard:hover {
    border-color: #CBD2DC;
}

QFrame#ModeCard[selected="true"] {
    background-color: #F7FAFF;
    border: 1px solid #2563EB;
}

QLineEdit, QSpinBox, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 4px;
    padding: 0 8px;
    min-height: 32px;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #2563EB;
}

QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background-color: #F4F6F9;
    color: #8A94A6;
}

QLineEdit[error="true"] {
    border: 1px solid #DC2626;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    outline: none;
    selection-background-color: #E8EFFD;
    selection-color: #1B1F24;
}

QCheckBox, QRadioButton {
    spacing: 6px;
}

QProgressBar {
    background-color: #EEF1F5;
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 3px;
}

QProgressBar#HeaderProgress {
    min-height: 2px;
    max-height: 2px;
    border-radius: 0;
}

QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 8px;
    gridline-color: #EEF1F5;
}

QHeaderView::section {
    background-color: #FAFBFC;
    color: #5B6472;
    border: none;
    border-bottom: 1px solid #E3E6EB;
    padding: 6px 8px;
    font-weight: 600;
}

QTableWidget::item {
    padding: 4px 8px;
    border-bottom: 1px solid #F2F4F7;
}

QTableWidget::item:selected {
    background-color: #E8EFFD;
    color: #1B1F24;
}

QListWidget {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EB;
    border-radius: 8px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #CBD2DC;
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #AEB8C6;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}

QScrollBar:horizontal {
    background: transparent;
    height: 10px;
}

QScrollBar::handle:horizontal {
    background: #CBD2DC;
    border-radius: 5px;
    min-width: 24px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QMessageBox {
    background-color: #FFFFFF;
}
"""


def _pick_font_family() -> str:
    available = set(QFontDatabase.families())
    for name in FONT_CANDIDATES:
        if name in available:
            return name
    return QApplication.font().family()


def apply_theme(app: QApplication) -> None:
    """应用 Fusion 风格、字体与全局样式表。"""
    app.setStyle("Fusion")
    font = QFont(_pick_font_family())
    font.setPointSizeF(10.0)
    app.setFont(font)
    app.setStyleSheet(QSS)
