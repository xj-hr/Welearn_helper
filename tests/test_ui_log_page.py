import unittest
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from PySide6.QtWidgets import QMessageBox

    from app.core.store import TaskStore
    from app.pages.log_page import LogPage
    from app.theme import COLORS


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class LogPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def setUp(self):
        self.store = TaskStore()
        self.page = LogPage(self.store)

    def tearDown(self):
        self.page.deleteLater()
        self.store.deleteLater()
        self.app.processEvents()
        flush_deferred_deletes()

    def test_empty_state(self):
        self.assertEqual(self.page.stack.currentIndex(), 0)
        self.assertIn("共 0 条", self.page.count_label.text())

    def test_rows_and_level_filter(self):
        self.store.add_log("info", "登录", "开始登录")
        self.store.add_log("success", "登录", "登录成功")
        self.store.add_log("warning", "任务", "请求暂停")
        self.store.add_log("error", "章节", "学习数据不正确")

        self.assertEqual(self.page.table.rowCount(), 4)
        self.assertIn("共 4 条", self.page.count_label.text())

        self.page.level_combo.setCurrentIndex(
            self.page.level_combo.findData("error")
        )
        self.assertEqual(self.page.table.rowCount(), 1)
        self.assertEqual(self.page.table.item(0, 3).text(), "学习数据不正确")

    def test_level_color_tokens(self):
        self.store.add_log("success", "任务", "完成")
        self.page.level_combo.setCurrentIndex(
            self.page.level_combo.findData("success")
        )
        color = self.page.table.item(0, 1).foreground().color().name().upper()
        self.assertEqual(color, COLORS["success"].upper())

    def test_search_filter(self):
        self.store.add_log("info", "课程", "已加载 3 门课程")
        self.store.add_log("info", "任务", "准备启动")
        self.page.search_edit.setText("课程")
        self.assertEqual(self.page.table.rowCount(), 1)

    def test_clear_filtered_logs_preserves_hidden(self):
        self.store.add_log("info", "任务", "保留消息")
        self.store.add_log("error", "任务", "错误一")
        self.store.add_log("error", "任务", "错误二")
        self.page.level_combo.setCurrentIndex(
            self.page.level_combo.findData("error")
        )
        self.assertEqual(self.page.table.rowCount(), 2)
        with patch("app.pages.log_page.confirm", return_value=True) as confirm:
            self.page._clear_logs()

        self.assertEqual(confirm.call_args.kwargs.get("accept_text"), "清空日志")
        message = confirm.call_args[0][2]
        self.assertIn("2", message)
        self.assertIn("1", message)
        self.assertEqual(len(self.store.logs), 1)
        self.assertEqual(self.store.logs[0].level, "info")
        self.assertEqual(self.page.table.rowCount(), 0)

    def test_log_limit_keeps_table_in_sync(self):
        with patch.object(TaskStore, "MAX_LOGS", 5):
            for index in range(8):
                self.store.add_log("info", "任务", "m%d" % index)

        self.assertEqual(len(self.store.logs), 5)
        self.assertEqual(self.page.table.rowCount(), 5)
        self.assertEqual(self.page.table.item(0, 3).text(), "m3")
        self.assertEqual(self.page.table.item(4, 3).text(), "m7")
        self.assertIn("共 5 条 · 显示 5 条", self.page.count_label.text())


if __name__ == "__main__":
    unittest.main()
