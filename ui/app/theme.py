"""设计令牌与全局样式表：编辑部纸感 / Study Ledger。

令牌数值与 docs/ui-architecture.md 第 6 节同步；新增颜色必须在此登记。
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QWidget

COLORS = {
    "bg_base": "#EFE7D6",
    "bg_surface": "#F8F3E7",
    "bg_raised": "#FBF8EF",
    "bg_subtle": "#F0E9DA",
    "border_default": "#D9CDB6",
    "border_strong": "#B7A88B",
    "text_primary": "#1C1914",
    "text_secondary": "#494236",
    "text_muted": "#857A67",
    "brand_primary": "#A83226",
    "brand_hover": "#7F241B",
    "brand_soft": "#F3E4DF",
    "success": "#3C6549",
    "warning": "#9A6C22",
    "danger": "#A83226",
    "info": "#4A5D73",
    "paper": "#F8F3E7",
    "ink": "#1C1914",
    "ink_soft": "#494236",
    "ink_muted": "#857A67",
    "accent": "#A83226",
    "accent_deep": "#7F241B",
    "green": "#3C6549",
    "amber": "#9A6C22",
}

DISPLAY_FAMILIES = ("Fraunces", "SimSun", "Songti SC", "Source Han Serif SC", "DejaVu Serif")
BODY_FAMILIES = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Noto Sans CJK SC",
    "PingFang SC",
    "DejaVu Sans",
)
MONO_FAMILIES = ("IBM Plex Mono", "Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New")

_QSS_TEMPLATE = """
QWidget {
    color: @ink@;
    font-family: "@body@";
    font-size: 13px;
}

QMainWindow, QWidget#Root {
    background-color: @base@;
}

QWidget#Sheet {
    background-color: @surface@;
}

QStackedWidget {
    background-color: @surface@;
}

QWidget#Sidebar, QWidget#Spine {
    background-color: @raised@;
    border-right: 1px solid @border@;
}

QWidget#Header {
    background-color: @surface@;
    border-bottom: 1px solid @border@;
}

QWidget#Footline {
    background-color: @surface@;
    border-top: 1px solid @border@;
}

QLabel#Brand {
    font-family: "@display@";
    font-size: 22px;
    font-weight: 600;
    color: @ink@;
}

QLabel#BrandSub {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#Seal {
    font-family: "@display@";
    font-size: 12px;
    color: @accent@;
    border: 1px solid @accent@;
    padding: 4px 2px;
}

QLabel#Kicker {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#PageTitle {
    font-family: "@display@";
    font-size: 27px;
    font-weight: 600;
    color: @ink@;
}

QLabel#Dateline {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#FootlineLabel {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#SectionTitle {
    font-family: "@display@";
    font-size: 13px;
    font-weight: 600;
    color: @ink@;
}

QLabel#SectionIndex {
    font-family: "@mono@";
    font-size: 11px;
    color: @accent@;
}

QLabel#SectionAside {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#Caption {
    color: @secondary@;
    font-size: 12px;
}

QLabel#Muted {
    color: @muted@;
    font-size: 12px;
}

QLabel#SpineNote {
    color: @muted@;
    font-size: 11px;
    border-top: 1px solid @border@;
    padding-top: 10px;
}

QLabel#NextStep {
    color: @accent@;
    background-color: @bg_subtle@;
    border-left: 3px solid @accent@;
    padding: 6px 8px;
    font-size: 12px;
}

QLabel#StateBanner {
    color: @ink@;
    background-color: @bg_subtle@;
    border-left: 3px solid @accent@;
    padding: 6px 10px;
    font-size: 12px;
}

QLabel#FieldError {
    color: @accent@;
    font-size: 11px;
}

QLabel#StatValue {
    font-family: "@mono@";
    font-size: 22px;
    font-weight: 500;
    color: @ink@;
}

QLabel#StatValue[tone="success"] {
    color: @green@;
}

QLabel#StatValue[tone="danger"] {
    color: @accent@;
}

QLabel#StatValue[tone="warning"] {
    color: @amber@;
}

QLabel#StatValue[tone="running"] {
    color: @accent@;
}

QLabel#StatKey {
    font-family: "@mono@";
    font-size: 11px;
    color: @muted@;
}

QLabel#EmptyTitle {
    font-family: "@display@";
    font-size: 20px;
    font-weight: 600;
    color: @ink@;
}

QLabel#AccountChip {
    background-color: @raised@;
    border: 1px solid @border_strong@;
    padding: 5px 10px;
    color: @secondary@;
    font-family: "@mono@";
    font-size: 11px;
}

QLabel#StatusBadge {
    border: 1px solid @border_strong@;
    padding: 5px 10px;
    font-family: "@mono@";
    font-size: 11px;
}

QLabel#StatusBadge[tone="idle"] {
    color: @muted@;
    border-color: @border_strong@;
}

QLabel#StatusBadge[tone="ready"] {
    color: @accent@;
    border-color: @accent@;
}

QLabel#StatusBadge[tone="info"] {
    color: @info@;
    border-color: @info@;
}

QLabel#StatusBadge[tone="running"] {
    color: @green@;
    border-color: @green@;
}

QLabel#StatusBadge[tone="warning"] {
    color: @amber@;
    border-color: @amber@;
}

QLabel#StatusBadge[tone="success"] {
    color: @green@;
    border-color: @green@;
}

QLabel#StatusBadge[tone="danger"] {
    color: @accent@;
    border-color: @accent@;
}

QPushButton {
    background-color: transparent;
    border: 1px solid @ink@;
    border-radius: 0;
    padding: 0 16px;
    min-height: 30px;
    color: @ink@;
    font-family: "@body@";
    font-size: 12px;
}

QPushButton:hover {
    background-color: @ink@;
    color: @surface@;
}

QPushButton:pressed {
    background-color: @accent_deep@;
    border-color: @accent_deep@;
    color: @surface@;
}

QPushButton:disabled {
    color: @muted@;
    border-color: @border@;
    background-color: transparent;
}

QPushButton:focus {
    border: 1px solid @accent@;
}

QPushButton#Primary:focus {
    border: 2px solid @accent_deep@;
}

QPushButton#NavButton:focus {
    border-left: 3px solid @accent@;
}

QPushButton#Primary {
    background-color: @ink@;
    border: 1px solid @ink@;
    color: @surface@;
    min-height: 34px;
    padding: 0 20px;
}

QPushButton#Primary:hover {
    background-color: @accent_deep@;
    border-color: @accent_deep@;
}

QPushButton#Primary:disabled {
    background-color: @border_strong@;
    border-color: @border_strong@;
    color: @surface@;
}

QPushButton#NavButton {
    background-color: transparent;
    border: none;
    border-left: 3px solid transparent;
    color: @secondary@;
    padding: 0 10px;
    min-height: 34px;
    text-align: left;
    font-family: "@body@";
    font-size: 13px;
}

QPushButton#NavButton:hover {
    color: @ink@;
    background-color: transparent;
}

QPushButton#NavButton[active="true"] {
    background-color: transparent;
    border-left: 3px solid @accent@;
    color: @ink@;
    font-weight: 600;
}

QPushButton#DangerText {
    background-color: transparent;
    border: 1px solid @accent@;
    color: @accent@;
}

QPushButton#DangerText:hover {
    background-color: @accent@;
    color: @surface@;
}

QPushButton#DangerText:disabled {
    color: @muted@;
    border-color: @border@;
    background-color: transparent;
}

QPushButton#Ghost {
    background-color: transparent;
    border: none;
    color: @accent@;
    padding: 0 6px;
}

QPushButton#Ghost:hover {
    background-color: @brand_soft@;
}

QToolButton {
    border: none;
    padding: 2px 6px;
    color: @secondary@;
    background: transparent;
}

QToolButton:hover {
    color: @accent@;
}

QToolButton:disabled {
    color: @muted@;
}

QFrame#Card {
    background-color: transparent;
    border: none;
    border-top: 2px solid @ink@;
}

QFrame#LedgerCard {
    background-color: @raised@;
    border: 1px solid @border_strong@;
    border-top: 3px solid @accent@;
}

QFrame#SummaryRow {
    border: none;
    border-bottom: 1px solid @border@;
}

QFrame#StatCard {
    background-color: transparent;
    border: none;
    border-right: 1px solid @border@;
}

QFrame#StatCard[last="true"] {
    border-right: none;
}

QFrame#ModeCard {
    background-color: transparent;
    border: 1px solid @border_strong@;
    border-left: 3px solid transparent;
}

QFrame#ModeCard:hover {
    border-color: @ink_soft@;
}

QFrame#ModeCard[selected="true"] {
    background-color: @raised@;
    border: 1px solid @ink@;
    border-left: 3px solid @accent@;
}

QLineEdit, QSpinBox, QComboBox {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid @border_strong@;
    border-radius: 0;
    padding: 2px 2px;
    min-height: 28px;
    color: @ink@;
    selection-background-color: @accent@;
    selection-color: @surface@;
}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-bottom: 1px solid @accent@;
}

QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    color: @muted@;
    border-bottom: 1px solid @border@;
}

QLineEdit[error="true"] {
    border-bottom: 1px solid @accent@;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: @raised@;
    border: 1px solid @border_strong@;
    outline: none;
    selection-background-color: @ink@;
    selection-color: @surface@;
}

QSpinBox::up-button, QSpinBox::down-button {
    width: 14px;
    background: transparent;
    border: none;
}

QCheckBox, QRadioButton {
    spacing: 6px;
    color: @secondary@;
}

QCheckBox::indicator {
    width: 12px;
    height: 12px;
    border: 1px solid @border_strong@;
    background: transparent;
}

QCheckBox::indicator:checked {
    background-color: @accent@;
    border-color: @accent@;
}

QCheckBox:disabled, QRadioButton:disabled {
    color: @muted@;
}

QCheckBox:focus, QRadioButton:focus {
    color: @accent@;
}

QCheckBox::indicator:disabled {
    border-color: @border@;
    background-color: @bg_subtle@;
}

QCheckBox::indicator:checked:disabled {
    background-color: @border_strong@;
    border-color: @border_strong@;
}

QRadioButton::indicator {
    width: 11px;
    height: 11px;
    border: 1px solid @border_strong@;
    border-radius: 6px;
    background: transparent;
}

QRadioButton::indicator:checked {
    border: 3px solid @accent@;
    background-color: @surface@;
}

QRadioButton::indicator:disabled {
    border-color: @border@;
    background-color: @bg_subtle@;
}

QRadioButton::indicator:checked:disabled {
    border: 3px solid @border_strong@;
    background-color: @surface@;
}

QProgressBar {
    background-color: @surface@;
    border: 1px solid @border_strong@;
    border-radius: 0;
    min-height: 8px;
    max-height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: @accent@;
    border-radius: 0;
}

QProgressBar#HeaderProgress {
    min-height: 3px;
    max-height: 3px;
    border: none;
    background-color: @border@;
}

QTableWidget {
    background-color: transparent;
    border: none;
    gridline-color: transparent;
    alternate-background-color: transparent;
}

QHeaderView::section {
    background-color: transparent;
    color: @muted@;
    border: none;
    border-bottom: 1px solid @ink@;
    padding: 6px 8px;
    font-family: "@mono@";
    font-size: 11px;
    font-weight: 500;
}

QTableWidget::item {
    padding: 6px 8px;
    border-bottom: 1px solid @border@;
    color: @secondary@;
}

QTableWidget::item:selected {
    background-color: @brand_soft@;
    color: @ink@;
}

QListWidget {
    background-color: transparent;
    border: 1px solid @border@;
}

QListWidget:disabled {
    color: @muted@;
    border-color: @border@;
}

QListWidget:focus, QTableWidget:focus {
    border: 1px solid @accent@;
}

QListWidget::item:disabled {
    color: @muted@;
}

QListWidget::indicator {
    width: 12px;
    height: 12px;
    border: 1px solid @border_strong@;
    background: transparent;
}

QListWidget::indicator:checked {
    background-color: @accent@;
    border-color: @accent@;
}

QListWidget::indicator:disabled {
    border-color: @border@;
    background-color: @bg_subtle@;
}

QListWidget::indicator:checked:disabled {
    background-color: @border_strong@;
    border-color: @border_strong@;
}

QScrollArea {
    border: none;
    background-color: @surface@;
}

QScrollArea > QWidget > QWidget {
    background-color: @surface@;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: @border_strong@;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: @ink_muted@;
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
    background: @border_strong@;
    min-width: 24px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QMessageBox {
    background-color: @surface@;
}
"""


def _first_available(families) -> str:
    available = set(QFontDatabase.families())
    for name in families:
        if name in available:
            return name
    return QApplication.font().family()


def build_stylesheet() -> str:
    values = {
        "@base@": COLORS["bg_base"],
        "@surface@": COLORS["bg_surface"],
        "@raised@": COLORS["bg_raised"],
        "@bg_subtle@": COLORS["bg_subtle"],
        "@border@": COLORS["border_default"],
        "@border_strong@": COLORS["border_strong"],
        "@ink@": COLORS["text_primary"],
        "@ink_soft@": COLORS["text_secondary"],
        "@ink_muted@": COLORS["text_muted"],
        "@muted@": COLORS["text_muted"],
        "@secondary@": COLORS["text_secondary"],
        "@accent@": COLORS["brand_primary"],
        "@accent_deep@": COLORS["brand_hover"],
        "@brand_soft@": COLORS["brand_soft"],
        "@green@": COLORS["success"],
        "@amber@": COLORS["warning"],
        "@info@": COLORS["info"],
        "@display@": _first_available(DISPLAY_FAMILIES),
        "@body@": _first_available(BODY_FAMILIES),
        "@mono@": _first_available(MONO_FAMILIES),
    }
    qss = _QSS_TEMPLATE
    for token, value in values.items():
        qss = qss.replace(token, value)
    return qss


def display_font(size: float, weight: QFont.Weight = QFont.DemiBold) -> QFont:
    font = QFont()
    font.setFamilies(list(DISPLAY_FAMILIES))
    font.setPointSizeF(size)
    font.setWeight(weight)
    return font


def body_font(size: float, weight: QFont.Weight = QFont.Normal) -> QFont:
    font = QFont()
    font.setFamilies(list(BODY_FAMILIES))
    font.setPointSizeF(size)
    font.setWeight(weight)
    return font


def mono_font(size: float, weight: QFont.Weight = QFont.Normal) -> QFont:
    font = QFont()
    font.setFamilies(list(MONO_FAMILIES))
    font.setPointSizeF(size)
    font.setWeight(weight)
    return font


def set_letter_spacing(widget: QWidget, pixels: float) -> None:
    font = widget.font()
    font.setLetterSpacing(QFont.AbsoluteSpacing, pixels)
    widget.setFont(font)


def _apply_palette(app: QApplication) -> None:
    """固定浅色调色板，避免系统深色模式把视口画成黑色。"""
    palette = app.palette()
    palette.setColor(QPalette.Window, QColor(COLORS["bg_surface"]))
    palette.setColor(QPalette.Base, QColor(COLORS["bg_surface"]))
    palette.setColor(QPalette.AlternateBase, QColor(COLORS["bg_subtle"]))
    palette.setColor(QPalette.Button, QColor(COLORS["bg_surface"]))
    palette.setColor(QPalette.WindowText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Text, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.ButtonText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Highlight, QColor(COLORS["brand_primary"]))
    palette.setColor(QPalette.HighlightedText, QColor(COLORS["bg_surface"]))
    palette.setColor(QPalette.ToolTipBase, QColor(COLORS["bg_raised"]))
    palette.setColor(QPalette.ToolTipText, QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.PlaceholderText, QColor(COLORS["text_muted"]))
    app.setPalette(palette)


def apply_theme(app: QApplication) -> None:
    """应用 Fusion 风格、浅色调色板、字体与全局样式表。"""
    app.setStyle("Fusion")
    _apply_palette(app)
    font = body_font(10.0)
    app.setFont(font)
    app.setStyleSheet(build_stylesheet())
