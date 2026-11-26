import tempfile
import unittest
from pathlib import Path

from tests.qt_support import HAS_QT, ensure_app

if HAS_QT:
    from app.core.contract import TaskMode
    from app.core.store import TaskStore
    from app.pages.config_page import ConfigPage

COURSES = [
    {"id": "295", "name": "全新版大学英语视听说教程3", "percent": 25},
    {"id": "296", "name": "全新版大学英语视听说教程2", "percent": 100},
]
UNITS = [
    {"index": 1, "unitname": "Unit 01", "name": "Bringing Dreams to Life", "visible": True},
    {"index": 2, "unitname": "Unit 02", "name": "Say It Your Way", "visible": True},
]


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class ConfigPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings_path = Path(self.tmp.name) / "settings.json"
        self.store = TaskStore()
        self.page = ConfigPage(self.store, settings_path=self.settings_path)
        self.page.blockSignals(True)

    def tearDown(self):
        self.page.blockSignals(False)
        self.page.deleteLater()
        self.store.deleteLater()
        self.app.processEvents()
        self.tmp.cleanup()

    def fill_account(self):
        self.page.username_edit.setText("20230001")
        self.page.password_edit.setText("test-pass")

    def load_target(self):
        self.page.set_courses(COURSES)
        self.page.set_units(UNITS)

    # ---- 摘要卡 ----

    def test_summary_defaults(self):
        self.assertEqual(self.page.summary_type.text(), "完成度与正确率")
        self.assertEqual(self.page.summary_param.text(), "100% · 固定")
        self.assertEqual(self.page.summary_course.text(), "—")

    def test_summary_updates_with_target_and_mode(self):
        self.load_target()
        self.assertEqual(self.page.summary_course.text(), "全新版大学英语视听说教程3")

        self.page.unit_combo.setCurrentIndex(2)
        self.assertIn("Unit 02", self.page.summary_unit.text())

        self.page.time_card.radio.setChecked(True)
        self.page._on_mode_changed()
        self.assertEqual(self.page.summary_type.text(), "学习时长")
        self.assertEqual(self.page.summary_param.text(), "30 秒 · 固定")

        self.page.duration_fixed_spin.setValue(45)
        self.assertEqual(self.page.summary_param.text(), "45 秒 · 固定")

        self.page.duration_random_radio.setChecked(True)
        self.assertIn("随机", self.page.summary_param.text())

    # ---- 校验与配置 ----

    def test_start_button_requires_account_and_course(self):
        self.assertFalse(self.page.start_button.isEnabled())

        self.fill_account()
        self.assertFalse(self.page.start_button.isEnabled())

        self.page.set_courses(COURSES)
        self.assertTrue(self.page.start_button.isEnabled())

        self.page.password_edit.clear()
        self.assertFalse(self.page.start_button.isEnabled())

    def test_build_config(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(2)
        self.page.time_card.radio.setChecked(True)
        self.page._on_mode_changed()
        self.page.duration_fixed_spin.setValue(10)

        config = self.page.build_config(show_errors=True)
        self.assertIsNotNone(config)
        self.assertEqual(config.mode, TaskMode.TIME)
        self.assertEqual(config.course_id, "295")
        self.assertEqual(config.unit_index, 2)
        self.assertEqual(config.duration.fixed, 10)

    def test_build_config_blocks_invalid_input(self):
        self.assertIsNone(self.page.build_config(show_errors=True))

    def test_invalid_random_range(self):
        self.fill_account()
        self.page.set_courses(COURSES)
        self.page.time_card.radio.setChecked(True)
        self.page._on_mode_changed()
        self.page.duration_random_radio.setChecked(True)
        self.page.duration_min_spin.setValue(60)
        self.page.duration_max_spin.setValue(10)

        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertTrue(self.page.param_error.isVisibleTo(self.page))

    def test_units_loading_placeholder(self):
        self.page.set_courses(COURSES)
        self.assertIn("加载中", self.page.unit_combo.currentText())

    # ---- 章节清单 ----

    def _load_chapters(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)
        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 1,
                "items": [
                    {
                        "id": "9001",
                        "name": "Unit 1 › A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    },
                    {
                        "id": "9002",
                        "name": "Unit 1 › B",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": True,
                        "visible": True,
                    },
                ],
            }
        )

    def test_chapters_default_skip_completed(self):
        self._load_chapters()
        self.assertEqual(self.page.chapter_list.count(), 2)
        self.assertIn("已选 1 章", self.page.chapter_status.text())
        self.assertEqual(self.page.summary_chapters.text(), "已选 1 / 2 章")

        config = self.page.build_config(show_errors=True)
        self.assertIsNotNone(config)
        self.assertEqual(config.chapter_ids, ["9001"])
        self.assertTrue(config.skip_completed)

    def test_chapters_include_completed_when_skip_off(self):
        self._load_chapters()
        self.page.skip_completed_check.setChecked(False)

        config = self.page.build_config(show_errors=True)
        self.assertEqual(config.chapter_ids, ["9001", "9002"])

    def test_no_chapter_selected_blocks_start(self):
        self._load_chapters()
        self.page._set_all_chapters_checked(False)

        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertTrue(self.page.chapter_error.isVisibleTo(self.page))

    # ---- 队列与本地配置 ----

    def test_enqueue_and_remove(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)

        self.page._enqueue_current()

        self.assertEqual(len(self.store.queue), 1)
        self.assertEqual(self.page.queue_list.count(), 1)
        self.assertIn("全新版大学英语视听说教程3", self.page.queue_list.item(0).text())

        self.page.queue_list.setCurrentRow(0)
        self.page._remove_selected_queue()
        self.assertEqual(self.store.queue, [])
        self.assertEqual(self.page.queue_list.count(), 0)

    def test_remember_config_persists_non_sensitive_fields(self):
        from core.settings import load_settings

        self.fill_account()
        self.load_target()
        config = self.page.build_config(show_errors=True)
        self.page.remember_config(config)

        saved = load_settings(self.settings_path)
        self.assertEqual(saved.last_username, "20230001")
        self.assertIn("20230001", saved.usernames)
        self.assertEqual(saved.last_course_id, "295")
        text = self.settings_path.read_text(encoding="utf-8")
        self.assertNotIn("test-pass", text)

    def test_account_history_fills_username(self):
        self.page.settings.remember_username("20230002")
        self.page._refresh_account_history()
        self.page.account_combo.setCurrentIndex(1)

        self.assertEqual(self.page.username_edit.text(), "20230002")
        self.assertEqual(self.page.password_edit.text(), "")

    def test_all_completed_blocks_start_with_skip(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)
        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 1,
                "items": [
                    {
                        "id": "9002",
                        "name": "B",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": True,
                        "visible": True,
                    }
                ],
            }
        )

        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertIn("请至少选择一个章节", self.page.chapter_error.text())


if __name__ == "__main__":
    unittest.main()
