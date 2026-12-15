import unittest

from tests.qt_support import HAS_QT, ensure_app

if HAS_QT:
    from PySide6.QtWidgets import QLabel

    from app.pages.settings_page import APP_VERSION, SettingsPage


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class SettingsPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def setUp(self):
        self.page = SettingsPage()

    def tearDown(self):
        self.page.deleteLater()
        self.app.processEvents()

    def test_sections_present(self):
        texts = [label.text() for label in self.page.findChildren(QLabel)]
        for title in ("存储", "安全与隐私", "合规与免责", "关于"):
            self.assertIn(title, texts)

    def test_diagnostics_card_present(self):
        texts = " ".join(label.text() for label in self.page.findChildren(QLabel))
        self.assertIn("诊断", texts)
        self.assertIn("tls_client", texts)

    def test_version_shown(self):
        texts = " ".join(label.text() for label in self.page.findChildren(QLabel))
        self.assertIn(APP_VERSION, texts)

    def test_links_use_brand_color(self):
        links = [
            label.text()
            for label in self.page.findChildren(QLabel)
            if "github.com" in label.text()
        ]
        self.assertEqual(len(links), 2)
        for text in links:
            self.assertIn("color:", text)

    def test_colophon_notice(self):
        texts = " ".join(label.text() for label in self.page.findChildren(QLabel))
        self.assertIn("仅供学习", texts)
        self.assertIn("请遵守平台使用条款", texts)


if __name__ == "__main__":
    unittest.main()
