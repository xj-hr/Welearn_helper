import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

from app.core.contract import ChapterRecord, Summary, TaskConfig, TaskMode, TaskState

if HAS_QT:
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QLabel, QMessageBox, QScrollArea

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
        self.tmp = tempfile.TemporaryDirectory()
        settings_path = Path(self.tmp.name) / "settings.json"
        self.window = MainWindow(settings_path=settings_path)
        self.window.config_page.blockSignals(True)

    def tearDown(self):
        self.window.config_page.blockSignals(False)
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        flush_deferred_deletes()
        self.tmp.cleanup()

    def test_page_switch_updates_header(self):
        self.window._switch_page(2)
        self.assertEqual(self.window.stack.currentIndex(), 2)
        self.assertEqual(self.window.kicker.text(), "RUN JOURNAL")
        self.assertIn("日志", self.window.page_title.text())
        self.assertTrue(self.window.nav_buttons[2].property("active"))
        self.assertFalse(self.window.nav_buttons[2].isChecked())

    def test_nav_buttons_are_not_checkable(self):
        for index, button in enumerate(self.window.nav_buttons):
            self.assertFalse(button.isCheckable())
            self.assertEqual(button.accessibleDescription(), "当前页面" if index == 0 else "切换页面")
        self.window.nav_buttons[2].click()
        self.assertEqual(self.window._current_page, 2)
        self.assertTrue(self.window.nav_buttons[2].property("active"))
        self.assertFalse(self.window.nav_buttons[0].property("active"))
        self.assertEqual(self.window.nav_buttons[2].accessibleDescription(), "当前页面")
        self.assertEqual(self.window.nav_buttons[0].accessibleDescription(), "切换页面")

    def test_account_chip_masks_username(self):
        self.window.store.set_config(make_config())
        self.assertIn("2***1", self.window.account_chip.text())

    def test_account_chip_follows_username_input(self):
        self.window.config_page.blockSignals(False)
        self.window.config_page.username_edit.setText("20230002")
        self.assertIn("2***2", self.window.account_chip.text())

        self.window.config_page.username_edit.clear()
        self.assertEqual(self.window.account_chip.text(), "账号 未配置")

    def test_pause_button_visible_for_both_modes(self):
        self.window.store.set_config(make_config(TaskMode.TIME))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertFalse(self.window.pause_button.isHidden())

        self.window.store.set_state(TaskState.IDLE)
        self.window.store.set_config(make_config(TaskMode.ACCURACY))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertFalse(self.window.pause_button.isHidden())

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

    def test_monitor_table_usable_at_min_window(self):
        self.window.resize(1040, 660)
        self.window.show()
        self.window.store.set_config(make_config(TaskMode.TIME))
        self.window.store.set_state(TaskState.RUNNING)
        self.window.store.set_progress(1, 5)
        for index in range(5):
            self.window.store.upsert_chapter(
                ChapterRecord(
                    name="Ch%d" % index,
                    status="success",
                    duration_ms=1000,
                    detail="正确率:100% 方式1:成功 方式2:成功",
                )
            )
        self.window._switch_page(1)
        self.app.processEvents()
        self.app.processEvents()

        table = self.window.monitor_page.table
        self.assertGreaterEqual(table.minimumHeight(), 180)
        self.assertGreaterEqual(table.viewport().height(), 120)
        self.assertEqual(table.rowCount(), 5)

    def test_config_page_no_horizontal_scroll_at_min_window(self):
        self.window.resize(1040, 660)
        self.window.show()
        self.app.processEvents()
        self.app.processEvents()

        scroll = self.window.config_page.findChild(QScrollArea)
        self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
        button = self.window.config_page.log_button
        pos = button.mapTo(scroll.viewport(), button.rect().topLeft())
        self.assertLessEqual(pos.x() + button.width(), scroll.viewport().width())

    def test_same_name_chapters_with_different_ids_stay_separate(self):
        self.window.store.set_state(TaskState.RUNNING)
        self.window.store.upsert_chapter(
            ChapterRecord(name="Listening", status="running", chapter_id="1")
        )
        self.window.store.upsert_chapter(
            ChapterRecord(
                name="Listening",
                status="success",
                duration_ms=1000,
                chapter_id="2",
            )
        )

        self.assertEqual(len(self.window.store.chapters), 2)
        table = self.window.monitor_page.table
        self.assertEqual(table.rowCount(), 2)
        self.assertEqual(table.item(0, 1).text(), "运行中")
        self.assertEqual(table.item(1, 1).text(), "成功")

    def test_header_actions_follow_page_context(self):
        self.window._switch_page(0)
        self.assertFalse(self.window.start_button.isHidden())
        self.assertTrue(self.window.back_to_config_button.isHidden())

        self.window._switch_page(2)
        self.assertTrue(self.window.start_button.isHidden())
        self.assertFalse(self.window.back_to_config_button.isHidden())

        self.window.store.set_state(TaskState.RUNNING)
        self.app.processEvents()
        self.assertTrue(self.window.start_button.isHidden())
        self.assertFalse(self.window.pause_button.isHidden())
        self.assertFalse(self.window.stop_button.isHidden())
        self.assertTrue(self.window.back_to_config_button.isHidden())

        self.window._switch_page(1)
        self.assertFalse(self.window.pause_button.isHidden())
        self.assertTrue(self.window.back_to_config_button.isHidden())

    def test_page_shortcuts(self):
        self.assertEqual(
            [shortcut.key().toString() for shortcut in self.window._page_shortcuts],
            ["Ctrl+1", "Ctrl+2", "Ctrl+3", "Ctrl+4"],
        )
        self.assertEqual(
            self.window._start_shortcut.key().toString(), "Ctrl+Return"
        )
        self.window._page_shortcuts[2].activated.emit()
        self.assertEqual(self.window._current_page, 2)

    def test_monitor_state_banner_and_error_actions(self):
        store = self.window.store
        monitor = self.window.monitor_page
        expected = (
            (TaskState.STARTING, "正在启动任务"),
            (TaskState.RUNNING, "暂停会在当前章节"),
            (TaskState.PAUSING, "尚未完全暂停"),
            (TaskState.PAUSED, "点击“继续”"),
            (TaskState.STOPPING, "不会提交新的章节"),
        )
        for state, text in expected:
            with self.subTest(state=state.value):
                store.set_state(state)
                self.assertIn(text, monitor.state_banner.text())
                self.assertFalse(monitor.state_banner.isHidden())

        store.upsert_chapter(
            ChapterRecord(name="A", status="success", chapter_id="1")
        )
        store.upsert_chapter(
            ChapterRecord(name="B", status="failed", chapter_id="2")
        )
        store.upsert_chapter(
            ChapterRecord(name="C", status="skipped", chapter_id="3")
        )
        store.set_state(TaskState.COMPLETED)
        self.assertIn("成功 1 · 失败 1 · 跳过 1", monitor.state_banner.text())
        self.assertIn("可返回任务配置", monitor.state_banner.text())
        store.set_state(TaskState.FAILED)
        self.assertIn("请查看错误摘要与运行日志后重试", monitor.state_banner.text())
        store.set_state(TaskState.CANCELLED)
        self.assertIn("任务已停止", monitor.state_banner.text())

        self.window._switch_page(1)
        store.set_state(TaskState.RUNNING)
        store.set_summary(Summary(succeeded=0, failed=1, errors=["请求失败"]))
        self.app.processEvents()
        self.assertFalse(monitor.error_log_button.isHidden())
        self.assertFalse(monitor.error_retry_button.isHidden())
        monitor.error_log_button.click()
        self.assertEqual(self.window._current_page, 2)
        self.window._switch_page(1)
        monitor.error_retry_button.click()
        self.assertEqual(self.window._current_page, 0)

    def test_time_mode_hides_way_fields(self):
        self.window.store.set_config(make_config(TaskMode.TIME))
        self.app.processEvents()
        monitor = self.window.monitor_page
        for widget in (
            monitor.way1_key,
            monitor.info_way1,
            monitor.way2_key,
            monitor.info_way2,
        ):
            self.assertTrue(widget.isHidden())

        self.window.store.set_config(make_config(TaskMode.ACCURACY))
        self.app.processEvents()
        for widget in (
            monitor.way1_key,
            monitor.info_way1,
            monitor.way2_key,
            monitor.info_way2,
        ):
            self.assertFalse(widget.isHidden())

    def test_detail_column_interactive_with_tooltip(self):
        from PySide6.QtWidgets import QHeaderView

        self.window.store.set_state(TaskState.RUNNING)
        self.window.store.upsert_chapter(
            ChapterRecord(
                name="Unit 1 › A",
                status="success",
                duration_ms=1000,
                detail="很长的章节说明文本",
                chapter_id="9001",
            )
        )
        self.app.processEvents()
        table = self.window.monitor_page.table
        self.assertEqual(
            table.horizontalHeader().sectionResizeMode(3), QHeaderView.Interactive
        )
        self.assertEqual(table.item(0, 3).toolTip(), "很长的章节说明文本")

    def test_section_indices_are_unique_and_ordered(self):
        labels = []
        for page in (
            self.window.config_page,
            self.window.monitor_page,
            self.window.settings_page,
        ):
            labels.extend(
                label.text()
                for label in page.findChildren(QLabel)
                if label.objectName() == "SectionIndex"
            )
        self.assertEqual(labels, ["%02d" % index for index in range(1, 14)])

    def test_credential_copy_does_not_overpromise(self):
        labels = " ".join(label.text() for label in self.window.findChildren(QLabel))
        self.assertNotIn("任务结束后清除", labels)
        self.assertNotIn("凭据仅保存在本次运行的内存中", labels)
        self.assertIn("密码不写入磁盘与日志", labels)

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

    def test_queue_runs_tasks_sequentially(self):
        launches = []
        self.window.client.start_task = lambda config: launches.append(config)
        self.window.client.isRunning = lambda: False
        self.window.client.is_busy = lambda: False
        self.window.store.enqueue(make_config(TaskMode.TIME, "20230001"))
        self.window.store.enqueue(make_config(TaskMode.ACCURACY, "20230002"))

        self.window._start_queue()
        self.assertEqual(len(launches), 1)
        self.assertEqual(launches[0].username, "20230001")
        self.assertEqual(len(self.window.store.queue), 1)

        self.window.store.set_state(TaskState.COMPLETED)
        self.window._on_runner_finished()
        self.app.processEvents()
        self.assertEqual(len(launches), 2)
        self.assertEqual(launches[1].username, "20230002")
        self.assertEqual(self.window.store.queue, [])

        self.window.store.set_state(TaskState.COMPLETED)
        self.window._on_runner_finished()
        self.app.processEvents()
        self.assertFalse(self.window._queue_running)

    def test_close_timeout_can_force_exit(self):
        self.window.client.is_busy = lambda: True
        self.window._closing = True
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.Yes
        ) as question, patch("app.main_window.os._exit") as force_exit:
            self.window._on_close_timeout()

        question.assert_called_once()
        force_exit.assert_called_once_with(1)

    def test_close_timeout_keeps_waiting_when_declined(self):
        self.window.client.is_busy = lambda: True
        self.window._closing = True
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.No
        ), patch("app.main_window.os._exit") as force_exit:
            self.window._on_close_timeout()

        force_exit.assert_not_called()

    def test_prep_failed_shows_friendly_message(self):
        self.window._on_prep_failed("NETWORK_ERROR", "GET https://example 失败")
        self.assertIn(
            "网络连接失败", self.window.config_page.course_error.text()
        )
        self.assertTrue(self.window.config_page.refresh_button.isEnabled())

    def test_monitor_pause_visible_for_both_modes(self):
        self.window.store.set_config(make_config(TaskMode.ACCURACY))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertFalse(self.window.monitor_page.pause_button.isHidden())

        self.window.store.set_state(TaskState.IDLE)
        self.window.store.set_config(make_config(TaskMode.TIME))
        self.window.store.set_state(TaskState.RUNNING)
        self.assertFalse(self.window.monitor_page.pause_button.isHidden())

    def test_close_retry_after_declined_timeout(self):
        self.window.client.is_busy = lambda: True
        self.window.client.shutdown = lambda: None

        first = QCloseEvent()
        self.window.closeEvent(first)
        self.assertTrue(self.window._closing)
        self.assertTrue(self.window._close_timer.isActive())

        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.No
        ), patch("app.main_window.os._exit"):
            self.window._on_close_timeout()

        self.assertFalse(self.window._closing)
        second = QCloseEvent()
        self.window.closeEvent(second)
        self.assertTrue(self.window._closing)
        self.assertTrue(self.window._close_timer.isActive())
        self.assertFalse(second.isAccepted())

        self.window._close_timer.stop()
        self.window._closing = False
        self.window.client.is_busy = lambda: False

    def test_prep_failed_owned_ignores_stale_username(self):
        page = self.window.config_page
        page.username_edit.setText("20230001")
        before = page.course_error.text()

        self.window._on_prep_failed_owned(
            "old-user", "NETWORK_ERROR", "GET https://example timed out"
        )
        self.assertEqual(page.course_error.text(), before)

        self.window._on_prep_failed_owned(
            "20230001", "NETWORK_ERROR", "GET https://example timed out"
        )
        self.assertIn("连接超时", page.course_error.text())

    def test_units_failed_keeps_loaded_course(self):
        page = self.window.config_page
        page.username_edit.setText("20230001")
        page.set_courses([{"id": "295", "name": "课程", "percent": 25}])
        page.set_units([{"index": 1, "unitname": "Unit 01", "name": "U1", "visible": True}])

        self.window._on_units_failed("NETWORK_ERROR", "GET https://example timed out")

        self.assertEqual(page.course_combo.currentData(), "295")
        self.assertIn("连接超时", page.unit_error.text())
        self.assertFalse(page.start_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
