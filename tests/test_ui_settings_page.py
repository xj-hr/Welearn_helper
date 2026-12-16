import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from PySide6.QtWidgets import QLabel

    from app.core import path_actions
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
        flush_deferred_deletes()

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

    def test_maintainer_link_and_copy_updated(self):
        labels = self.page.findChildren(QLabel)
        texts = " ".join(label.text() for label in labels)
        self.assertIn("xj-hr/Welearn_helper", texts)
        self.assertNotIn("YZBRH", texts)
        self.assertNotIn("骨架阶段", texts)
        self.assertNotIn("本地适配进程", texts)
        self.assertIn("进程内 core 执行器", texts)

    def test_about_links_wrap_and_show_short_names(self):
        links = [
            label
            for label in self.page.findChildren(QLabel)
            if "github.com" in label.text()
        ]
        self.assertEqual(len(links), 2)
        for label in links:
            self.assertTrue(label.wordWrap())
            self.assertIn("https://github.com/", label.text())
            self.assertIn("https://github.com/", label.toolTip())
        joined = " ".join(label.text() for label in links)
        self.assertIn("Avenshy/WELearnToSleeep", joined)
        self.assertIn("xj-hr/Welearn_helper", joined)

    def test_diagnostic_copy_redacts_home_paths(self):
        page = self.page
        values = {
            "数据目录": r"C:\Users\alice\AppData\Roaming\WelearnHelper",
            "日志目录": str(Path.home() / "logs"),
        }
        with patch.object(page, "_diagnostic_values", return_value=values):
            text = page._diagnostics_text()

        self.assertNotIn("alice", text)
        self.assertIn(r"C:\Users\***\AppData\Roaming\WelearnHelper", text)
        self.assertNotIn(str(Path.home()), text)
        self.assertIn(str(Path.home().parent / "***"), text)

    def test_open_directory_success(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                path_actions.QDesktopServices, "openUrl", return_value=True
            ) as opened, patch.object(path_actions.QMessageBox, "warning") as warning:
                self.assertTrue(path_actions.open_directory(directory))
        opened.assert_called_once()
        warning.assert_not_called()

    def test_open_directory_warns_on_mkdir_failure(self):
        with patch.object(
            path_actions.Path, "mkdir", side_effect=OSError("denied")
        ), patch.object(path_actions.QMessageBox, "warning") as warning:
            self.assertFalse(path_actions.open_directory("X:/bad"))
        warning.assert_called_once()

    def test_open_directory_warns_on_open_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                path_actions.QDesktopServices, "openUrl", return_value=False
            ), patch.object(path_actions.QMessageBox, "warning") as warning:
                self.assertFalse(path_actions.open_directory(directory))
        warning.assert_called_once()

    def test_colophon_notice(self):
        texts = " ".join(label.text() for label in self.page.findChildren(QLabel))
        self.assertIn("仅供学习", texts)
        self.assertIn("请遵守平台使用条款", texts)


if __name__ == "__main__":
    unittest.main()
