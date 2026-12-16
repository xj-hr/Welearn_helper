import time
import unittest

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from app.core.contract import ChapterRecord, TaskState
    from app.core.store import TaskStore
    from app.pages.log_page import LogPage
    from app.pages.monitor_page import MonitorPage


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class UiPerformanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def test_log_5000_rows_and_filter_rebuild(self):
        store = TaskStore()
        page = LogPage(store)
        started = time.perf_counter()
        for index in range(5000):
            store.add_log(
                "info" if index % 5 else "error", "任务", "message %d" % index
            )
        add_seconds = time.perf_counter() - started

        started = time.perf_counter()
        page.level_combo.setCurrentIndex(page.level_combo.findData("error"))
        self.app.processEvents()
        filter_seconds = time.perf_counter() - started
        self.assertEqual(page.table.rowCount(), 1000)

        started = time.perf_counter()
        page.level_combo.setCurrentIndex(0)
        self.app.processEvents()
        rebuild_seconds = time.perf_counter() - started
        self.assertEqual(page.table.rowCount(), 5000)

        self.assertLess(add_seconds, 8.0)
        self.assertLess(filter_seconds, 2.0)
        self.assertLess(rebuild_seconds, 3.0)
        page.deleteLater()
        store.deleteLater()
        self.app.processEvents()
        flush_deferred_deletes()

    def test_monitor_300_chapters_update(self):
        store = TaskStore()
        page = MonitorPage(store)
        store.set_state(TaskState.RUNNING)
        started = time.perf_counter()
        for index in range(300):
            store.upsert_chapter(
                ChapterRecord(
                    name="Ch%d" % index,
                    status="success",
                    duration_ms=1000,
                    detail="正确率:100% 方式1:成功 方式2:成功",
                    chapter_id=str(index),
                )
            )
        self.app.processEvents()
        elapsed = time.perf_counter() - started
        self.assertEqual(page.table.rowCount(), 300)
        self.assertLess(elapsed, 2.0)
        page.deleteLater()
        store.deleteLater()
        self.app.processEvents()
        flush_deferred_deletes()


if __name__ == "__main__":
    unittest.main()
