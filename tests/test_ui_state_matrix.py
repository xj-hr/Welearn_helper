import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from PySide6.QtWidgets import QMessageBox

    from app.core.contract import TaskConfig, TaskMode, TaskState
    from app.main_window import MainWindow

# 每个状态期望：(start_vis, start_en, pause_vis, pause_en, resume_vis,
# stop_vis, stop_en, editable, header_progress, mon_pause_vis, mon_pause_en,
# mon_resume_vis, mon_stop_vis, mon_stop_en)
STATE_EXPECTATIONS = {
    TaskState.IDLE: (True, True, False, False, False, False, False, True, False, False, False, False, False, False),
    TaskState.READY: (True, True, False, False, False, False, False, True, False, False, False, False, False, False),
    TaskState.STARTING: (True, False, False, False, False, True, True, False, True, False, False, False, True, True),
    TaskState.RUNNING: (False, False, True, True, False, True, True, False, True, True, True, False, True, True),
    TaskState.PAUSING: (False, False, True, False, False, True, True, False, True, True, False, False, True, True),
    TaskState.PAUSED: (False, False, False, False, True, True, True, False, True, False, False, True, True, True),
    TaskState.STOPPING: (False, False, False, False, False, True, False, False, True, False, False, False, True, False),
    TaskState.COMPLETED: (True, True, False, False, False, False, False, True, False, False, False, False, False, False),
    TaskState.FAILED: (True, True, False, False, False, False, False, True, False, False, False, False, False, False),
    TaskState.CANCELLED: (True, True, False, False, False, False, False, True, False, False, False, False, False, False),
}


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class StateMatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.window = MainWindow(settings_path=Path(cls.tmp.name) / "settings.json")
        cls.window.config_page.blockSignals(True)

    @classmethod
    def tearDownClass(cls):
        cls.window.config_page.blockSignals(False)
        cls.window.close()
        cls.window.deleteLater()
        cls.app.processEvents()
        flush_deferred_deletes()
        cls.tmp.cleanup()

    def setUp(self):
        self.window.store.clear_queue()
        self.window.store.logs.clear()
        self.window.store.set_config(
            TaskConfig(
                mode=TaskMode.TIME,
                username="20230001",
                course_id="295",
                course_name="课程",
                unit_index=1,
            )
        )
        self.window.store.state = TaskState.IDLE
        self.window.store.state_changed.emit(TaskState.IDLE)

    def _set_state(self, state):
        self.window.store.state = state
        self.window.store.state_changed.emit(state)
        self.app.processEvents()

    def test_buttons_and_editability_follow_state_matrix(self):
        for state, expected in STATE_EXPECTATIONS.items():
            with self.subTest(state=state.value):
                self._set_state(state)
                (
                    start_vis,
                    start_en,
                    pause_vis,
                    pause_en,
                    resume_vis,
                    stop_vis,
                    stop_en,
                    editable,
                    progress_vis,
                    mon_pause_vis,
                    mon_pause_en,
                    mon_resume_vis,
                    mon_stop_vis,
                    mon_stop_en,
                ) = expected
                self.assertEqual(not self.window.start_button.isHidden(), start_vis)
                self.assertEqual(self.window.start_button.isEnabled(), start_en)
                self.assertEqual(not self.window.pause_button.isHidden(), pause_vis)
                self.assertEqual(self.window.pause_button.isEnabled(), pause_en)
                self.assertEqual(not self.window.resume_button.isHidden(), resume_vis)
                self.assertEqual(not self.window.stop_button.isHidden(), stop_vis)
                self.assertEqual(self.window.stop_button.isEnabled(), stop_en)
                self.assertEqual(self.window.config_page._editable, editable)
                self.assertEqual(self.window.config_page.username_edit.isEnabled(), editable)
                self.assertEqual(not self.window.header_progress.isHidden(), progress_vis)
                monitor = self.window.monitor_page
                self.assertEqual(not monitor.pause_button.isHidden(), mon_pause_vis)
                self.assertEqual(monitor.pause_button.isEnabled(), mon_pause_en)
                self.assertEqual(not monitor.resume_button.isHidden(), mon_resume_vis)
                self.assertEqual(not monitor.stop_button.isHidden(), mon_stop_vis)
                self.assertEqual(monitor.stop_button.isEnabled(), mon_stop_en)

    def test_action_guards_reject_invalid_states(self):
        calls = []
        with patch.object(
            self.window.client, "isRunning", return_value=True
        ), patch.object(
            self.window.client, "request_pause", side_effect=lambda: calls.append("pause")
        ), patch.object(
            self.window.client, "request_resume", side_effect=lambda: calls.append("resume")
        ), patch.object(
            self.window.client, "request_stop", side_effect=lambda: calls.append("stop")
        ), patch(
            "app.main_window.QMessageBox.question", return_value=QMessageBox.Yes
        ):
            self._set_state(TaskState.PAUSED)
            self.window._pause_task()
            self._set_state(TaskState.RUNNING)
            self.window._resume_task()
            self._set_state(TaskState.STOPPING)
            self.window._stop_task()
            self.assertEqual(calls, [])

            self._set_state(TaskState.PAUSED)
            self.window._resume_task()
            self._set_state(TaskState.RUNNING)
            self.window._pause_task()
            self.window._stop_task()
            self.assertEqual(calls, ["resume", "pause", "stop"])

    def test_stop_requires_confirmation(self):
        calls = []
        self._set_state(TaskState.RUNNING)
        with patch.object(
            self.window.client, "isRunning", return_value=True
        ), patch.object(
            self.window.client, "request_stop", side_effect=lambda: calls.append("stop")
        ):
            with patch(
                "app.main_window.QMessageBox.question", return_value=QMessageBox.No
            ):
                self.window._stop_task()
            self.assertEqual(calls, [])
            self.assertIs(self.window.store.state, TaskState.RUNNING)

            with patch(
                "app.main_window.QMessageBox.question", return_value=QMessageBox.Yes
            ):
                self.window._stop_task()
            self.assertEqual(calls, ["stop"])
            self.assertIs(self.window.store.state, TaskState.STOPPING)

    def test_queue_stop_confirmation_mentions_queue_clear(self):
        self.window.store.enqueue(
            TaskConfig(mode=TaskMode.TIME, username="u", course_id="295")
        )
        self.window._queue_running = True
        self._set_state(TaskState.RUNNING)
        with patch.object(
            self.window.client, "isRunning", return_value=True
        ), patch.object(self.window.client, "request_stop") as request_stop, patch(
            "app.main_window.QMessageBox.question", return_value=QMessageBox.Yes
        ) as question:
            self.window._stop_task()
        request_stop.assert_called_once()
        self.assertIn("队列", question.call_args[0][2])
        self.assertEqual(self.window.store.queue, [])
        self.assertFalse(self.window._queue_running)

    def test_start_blocked_while_client_busy(self):
        with patch.object(
            self.window.client, "isRunning", return_value=False
        ), patch.object(self.window.client, "is_busy", return_value=True):
            before = len(self.window.store.logs)
            self.window._start_task()
            self.assertEqual(len(self.window.store.logs), before + 1)
            self.assertIn("正在加载课程信息", self.window.store.logs[-1].message)
            self.assertIs(self.window.store.state, TaskState.IDLE)

    def test_queue_start_guards_empty_and_busy(self):
        with patch.object(
            self.window.client, "isRunning", return_value=False
        ), patch.object(self.window.client, "is_busy", return_value=False):
            self.window._start_queue()
            self.assertFalse(self.window._queue_running)

            self.window.store.enqueue(
                TaskConfig(mode=TaskMode.TIME, username="u", course_id="295")
            )
            with patch.object(self.window.client, "is_busy", return_value=True):
                self.window._start_queue()
            self.assertFalse(self.window._queue_running)
            self.assertEqual(len(self.window.store.queue), 1)


if __name__ == "__main__":
    unittest.main()
