import re
import unittest

from tests.qt_support import HAS_QT, ensure_app

if HAS_QT:
    from PySide6.QtGui import QFont

    from app import theme


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class ThemeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()
        cls.qss = theme.build_stylesheet()

    def test_no_unresolved_tokens(self):
        leftovers = re.findall(r"@[a-z_]+@", self.qss)
        self.assertEqual(leftovers, [], "样式表存在未替换的令牌")

    def test_brand_colors_used(self):
        self.assertIn(theme.COLORS["brand_primary"], self.qss)
        self.assertIn(theme.COLORS["bg_surface"], self.qss)

    def test_colors_are_hex(self):
        for name, value in theme.COLORS.items():
            self.assertRegex(value, r"^#[0-9A-Fa-f]{6}$", name)

    def test_font_helpers(self):
        display = theme.display_font(12)
        body = theme.body_font(10)
        mono = theme.mono_font(9)

        self.assertAlmostEqual(display.pointSizeF(), 12.0)
        self.assertEqual(display.weight(), QFont.DemiBold)
        self.assertAlmostEqual(body.pointSizeF(), 10.0)
        self.assertEqual(body.weight(), QFont.Normal)
        self.assertEqual(len(mono.families()), len(theme.MONO_FAMILIES))
        self.assertTrue(mono.family())

    def test_theme_applied(self):
        self.assertTrue(self.app.styleSheet())
        self.assertIn(theme.COLORS["bg_base"], self.app.styleSheet())

    def test_scroll_area_background_survives_dark_palette(self):
        from PySide6.QtGui import QColor, QPalette
        from PySide6.QtWidgets import QScrollArea, QWidget

        scroll = QScrollArea()
        scroll.setWidget(QWidget())
        dark = QPalette(scroll.palette())
        dark.setColor(QPalette.Base, QColor("#000000"))
        dark.setColor(QPalette.Window, QColor("#000000"))
        self.app.setPalette(dark)

        theme.apply_theme(self.app)

        self.assertEqual(
            scroll.viewport().palette().color(QPalette.Base).name(),
            theme.COLORS["bg_surface"].lower(),
        )
        self.assertEqual(
            scroll.viewport().palette().color(QPalette.Window).name(),
            theme.COLORS["bg_surface"].lower(),
        )

    def test_disabled_states_styled(self):
        for token in (
            "QCheckBox:disabled",
            "QRadioButton:disabled",
            "QToolButton:disabled",
            "QListWidget:disabled",
            "QListWidget::indicator:disabled",
            "QCheckBox::indicator:disabled",
            "QRadioButton::indicator:disabled",
        ):
            self.assertIn(token, self.qss)

    def test_focus_states_styled(self):
        for token in (
            "QPushButton:focus",
            "QPushButton#Primary:focus",
            "QComboBox:focus",
            "QCheckBox:focus",
            "QRadioButton:focus",
            "QListWidget:focus",
            "QTableWidget:focus",
        ):
            self.assertIn(token, self.qss)

    def test_font_size_floor_11px(self):
        sizes = [int(value) for value in re.findall(r"font-size:\s*(\d+)px", self.qss)]
        self.assertTrue(sizes)
        self.assertGreaterEqual(min(sizes), 11)

    def test_scroll_area_stylesheet_sets_surface(self):
        self.assertIn(
            "QScrollArea {\n    border: none;\n    background-color: %s;"
            % theme.COLORS["bg_surface"],
            self.qss,
        )


if __name__ == "__main__":
    unittest.main()
