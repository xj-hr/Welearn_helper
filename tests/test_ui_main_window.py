import unittest

from tests.qt_support import HAS_QT, ensure_app

if HAS_QT:
    from PySide6.QtGui import QCloseEvent

    from app.core.contract import ChapterRecord, Summary, TaskConfig, TaskMode, TaskState
    from app.main_window import MainWindow


def make_config(mode=TaskMode.TIME, username="20230001"):
    return TaskConfig(
        username=username,
        password="secret",
        mode=mode,
        course_id="295",
        course_name="全新版大学英语视听说教程3",
        unit_index=2,
    )


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class MainWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def setUp(self):
        self.window = MainWindow()
        self.window.config_page.blockSignals(True)

    def tearDown(self):
        self.window.config_page.blockSignals(False)
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_page_switch_updates_header(self):
        self.window._switch_page(2)
        self.assertEqual(self.window.stack.currentIndex(), 2)
        self.assertEqual(self.window.kicker.text(), "RUN JOURNAL")
        self.assertIn("日志", self.window.page_title.text())
        self.assertTrue(self.window.nav_buttons[2].isChecked())

    def test_account_chip_masks_username(self):
        self.window.store.set_config(make_config())
        self.assertIn("2***1", self.window.account_chip.text())

    def test_pause_button_depends_on_mode(self):
        self.window.store.set_config(make_config(TaskMode.TIME))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertFalse(self.window.pause_button.isHidden())

        self.window.store.set_state(TaskState.IDLE)
        self.window.store.set_config(make_config(TaskMode.ACCURACY))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertTrue(self.window.pause_button.isHidden())

    def test_unknown_progress_is_indeterminate(self):
        self.window.store.set_config(make_config())
        self.window.store.set_state(TaskState.RUNNING)
        self.window.store.set_progress(5, 0)

        self.assertEqual(self.window.header_progress.minimum(), 0)
        self.assertEqual(self.window.header_progress.maximum(), 0)
        self.assertIn("总数未知", self.window.monitor_page.progress_label.text())

    def test_status_badge_follows_state(self):
        self.window.store.set_state(TaskState.PAUSED)
        self.assertIn("已暂停", self.window.status_badge.text())
        self.assertEqual(self.window.status_badge.property("tone"), "warning")

    def test_chapter_row_rendered(self):
        self.window.store.set_state(TaskState.RUNNING)
        self.window.store.upsert_chapter(
            ChapterRecord(name="Unit 2 › Listening", status="success", duration_ms=16400)
        )
        table = self.window.monitor_page.table
        self.assertEqual(table.rowCount(), 1)
        self.assertEqual(table.item(0, 0).text(), "Unit 2 › Listening")
        self.assertEqual(table.item(0, 1).text(), "成功")
        self.assertEqual(table.item(0, 2).text(), "16.4s")

    def test_summary_shows_way_breakdown(self):
        summary = Summary(
            succeeded=2,
            failed=1,
            way1_succeeded=2,
            way1_failed=1,
            way2_succeeded=2,
            way2_failed=1,
        )
        self.window.store.set_summary(summary)

        self.assertEqual(self.window.monitor_page.info_way1.text(), "2 / 1")
        self.assertEqual(self.window.monitor_page.info_way2.text(), "2 / 1")
        self.assertEqual(self.window.monitor_page.result_stat.value_label.text(), "2 / 1")

    def test_close_waits_until_runner_finishes(self):
        busy = {"value": True}
        self.window.client.is_busy = lambda: busy["value"]
        self.window.client.shutdown = lambda: None

        event = QCloseEvent()
        self.window.closeEvent(event)
        self.assertFalse(event.isAccepted())
        self.assertTrue(self.window._closing)

        busy["value"] = False
        self.window._on_close_ready()
        self.assertFalse(self.window._closing)


if __name__ == "__main__":
    unittest.main()
