import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLineEdit

    from app.core.contract import TaskMode, TaskState
    from app.core.store import TaskStore
    from app.pages.config_page import ConfigPage, _to_int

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
        flush_deferred_deletes()
        self.tmp.cleanup()

    def fill_account(self):
        self.page.username_edit.setText("20230001")
        self.page.password_edit.setText("test-pass")

    def load_target(self):
        self.page.set_courses(COURSES)
        self.page.set_units(UNITS)

    def complete_chapters(self, items=None):
        course_id = str(self.page.course_combo.currentData())
        unit_index = int(self.page.unit_combo.currentData() or 0)
        if items is None:
            items = [
                {
                    "id": "9001",
                    "name": "Unit 1 › A",
                    "unit_index": unit_index,
                    "unit_name": "Unit 01",
                    "completed": False,
                    "visible": True,
                }
            ]
        self.page.set_chapters(
            {"course_id": course_id, "unit_index": unit_index, "items": items}
        )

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
        self.page.set_units(UNITS)
        self.complete_chapters()
        self.assertTrue(self.page.start_button.isEnabled())

        self.page.password_edit.clear()
        self.assertFalse(self.page.start_button.isEnabled())

    def test_build_config(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(2)
        self.complete_chapters()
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
        self.page.time_card.radio.setChecked(True)
        self.page.skip_completed_check.setChecked(False)

        config = self.page.build_config(show_errors=True)
        self.assertEqual(config.chapter_ids, ["9001", "9002"])

    def test_no_chapter_selected_blocks_start(self):
        self._load_chapters()
        self.page._set_all_chapters_checked(False)

        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertTrue(self.page.chapter_error.isVisibleTo(self.page))

    def test_units_loading_blocks_start(self):
        self.fill_account()
        self.page.set_courses(COURSES)

        self.assertTrue(self.page._units_loading)
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertIn("单元加载中", self.page.unit_error.text())
        self.assertEqual(self.page.summary_chapters.text(), "单元加载中…")
        self.assertIsNone(self.page.build_config(show_errors=True))

    def test_chapters_loading_blocks_start_and_enqueue(self):
        self.fill_account()
        self.load_target()

        self.assertTrue(self.page._chapters_loading())
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertIn("章节加载中", self.page.chapter_error.text())
        self.assertEqual(self.page.summary_chapters.text(), "章节加载中…")
        self.assertIsNone(self.page.build_config(show_errors=True))
        self.page._enqueue_current()
        self.assertEqual(self.store.queue, [])

        self.complete_chapters()
        self.assertTrue(self.page.start_button.isEnabled())

    def test_reload_history_reapplies_skip_filter(self):
        self._prepare_two_chapters()
        self.assertEqual(self._selected_ids(), ["9001"])

        self.page.history.remember_result(
            "20230001", "295", 1, "accuracy", ["9001"], 1, 0
        )
        self.page.reload_history()

        item = self.page.chapter_list.item(0)
        self.assertFalse(self.page._item_enabled(item))
        self.assertEqual(item.checkState(), Qt.Unchecked)
        self.assertEqual(self._selected_ids(), [])
        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertIn("成功 1", self.page.summary_last.text())

    def test_lock_masks_password_when_visible(self):
        self.fill_account()
        self.page.show_password.setChecked(True)
        self.assertEqual(self.page.password_edit.echoMode(), QLineEdit.Normal)

        self.page.set_editable(False)

        self.assertEqual(self.page.password_edit.echoMode(), QLineEdit.Password)
        self.assertFalse(self.page.show_password.isChecked())
        self.assertEqual(self.page.show_password.text(), "显示")

    # ---- 队列与本地配置 ----

    def test_enqueue_and_remove(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)
        self.complete_chapters()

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
        self.complete_chapters()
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

    # ---- 实测问题回归 ----

    def test_mode_card_switch_refreshes_param_and_summary(self):
        self.page.time_card.radio.setChecked(True)

        self.assertEqual(self.page.param_stack.currentIndex(), 1)
        self.assertEqual(self.page.summary_type.text(), "学习时长")
        self.assertEqual(self.page.summary_param.text(), "30 秒 · 固定")

        self.page.accuracy_card.radio.setChecked(True)
        self.assertEqual(self.page.param_stack.currentIndex(), 0)
        self.assertEqual(self.page.summary_type.text(), "完成度与正确率")

    def test_chapter_buttons_disabled_until_loaded(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)

        self.assertFalse(self.page.chapters_all_button.isEnabled())
        self.assertFalse(self.page.chapters_none_button.isEnabled())

        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 1,
                "items": [
                    {
                        "id": "9001",
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    }
                ],
            }
        )

        self.assertTrue(self.page.chapters_all_button.isEnabled())
        self.assertEqual(self.page.summary_chapters.text(), "已选 1 / 1 章")

    def test_stale_all_unit_payload_keeps_current_unit_scope(self):
        self.fill_account()
        self.page.set_courses(COURSES)
        self.page.set_units(UNITS)
        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 0,
                "items": [
                    {
                        "id": "9001",
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    },
                    {
                        "id": "9101",
                        "name": "B",
                        "unit_index": 2,
                        "unit_name": "Unit 02",
                        "completed": False,
                        "visible": True,
                    },
                ],
            }
        )
        self.assertEqual(self.page.summary_chapters.text(), "已选 2 / 2 章")

        self.page.unit_combo.setCurrentIndex(1)
        self.assertEqual(self.page.chapter_list.count(), 0)
        self.assertEqual(self.page.summary_chapters.text(), "章节加载中…")

        # 迟到的全部单元结果不得覆盖当前单元
        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 0,
                "items": [
                    {
                        "id": "9101",
                        "name": "B",
                        "unit_index": 2,
                        "unit_name": "Unit 02",
                        "completed": False,
                        "visible": True,
                    }
                ],
            }
        )
        self.assertEqual(self.page.chapter_list.count(), 0)
        self.assertEqual(self.page.summary_chapters.text(), "章节加载中…")

        self.page.set_chapters(
            {
                "course_id": "295",
                "unit_index": 1,
                "items": [
                    {
                        "id": "9001",
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    }
                ],
            }
        )
        self.assertEqual(self.page.chapter_list.count(), 1)
        self.assertEqual(self.page.summary_chapters.text(), "已选 1 / 1 章")

    def test_account_change_signal_emits_username(self):
        received = []
        self.page.blockSignals(False)
        self.page.account_changed.connect(received.append)

        self.page.username_edit.setText("20230001")

        self.assertEqual(received[-1], "20230001")

    def test_select_all_reenables_completed_chapters(self):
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
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": True,
                        "visible": True,
                    },
                    {
                        "id": "9002",
                        "name": "B",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": True,
                        "visible": True,
                    },
                ],
            }
        )
        self.assertTrue(self.page.skip_completed_check.isChecked())
        self.assertEqual(self.page.summary_chapters.text(), "已选 0 / 2 章")

        self.page.time_card.radio.setChecked(True)
        self.page.chapters_all_button.click()

        self.assertFalse(self.page.skip_completed_check.isChecked())
        self.assertEqual(self.page.summary_chapters.text(), "已选 2 / 2 章")
        config = self.page.build_config(show_errors=True)
        self.assertEqual(config.chapter_ids, ["9001", "9002"])

    # ---- 按类型记录 ----

    def _two_chapter_payload(self):
        return {
            "course_id": "295",
            "unit_index": 1,
            "items": [
                {
                    "id": "9001",
                    "name": "A",
                    "unit_index": 1,
                    "unit_name": "Unit 01",
                    "completed": False,
                    "visible": True,
                },
                {
                    "id": "9002",
                    "name": "B",
                    "unit_index": 1,
                    "unit_name": "Unit 01",
                    "completed": True,
                    "visible": True,
                },
            ],
        }

    def _prepare_two_chapters(self):
        self.fill_account()
        self.load_target()
        self.page.unit_combo.setCurrentIndex(1)
        self.page.set_chapters(self._two_chapter_payload())

    def _selected_ids(self):
        return self.page._selected_chapter_ids()

    def test_selection_and_skip_are_per_type(self):
        self._prepare_two_chapters()
        self.assertTrue(self.page.skip_completed_check.isChecked())
        self.assertEqual(self._selected_ids(), ["9001"])

        self.page.time_card.radio.setChecked(True)
        self.page.skip_completed_check.setChecked(False)
        self.page.chapter_list.item(1).setCheckState(Qt.Checked)
        self.assertEqual(self._selected_ids(), ["9001", "9002"])

        self.page.accuracy_card.radio.setChecked(True)
        self.assertTrue(self.page.skip_completed_check.isChecked())
        self.assertEqual(self._selected_ids(), ["9001"])

        self.page.time_card.radio.setChecked(True)
        self.assertFalse(self.page.skip_completed_check.isChecked())
        self.assertEqual(self._selected_ids(), ["9001", "9002"])

    def test_executed_marker_and_skip_follow_mode(self):
        self._prepare_two_chapters()
        self.page.history.remember_result("20230001", "295", 1, "time", ["9001"], 1, 0)
        self.page.reload_history()

        self.page.time_card.radio.setChecked(True)
        self.assertIn("本类型已执行", self.page.chapter_list.item(0).text())
        self.assertNotIn("本类型已执行", self.page.chapter_list.item(1).text())
        self.assertFalse(self.page._item_enabled(self.page.chapter_list.item(0)))
        self.assertIn("成功 1", self.page.summary_last.text())

        self.page.accuracy_card.radio.setChecked(True)
        self.assertNotIn("本类型已执行", self.page.chapter_list.item(0).text())
        self.assertTrue(self.page._item_enabled(self.page.chapter_list.item(0)))
        self.assertEqual(self.page.summary_last.text(), "—")

    def test_queue_shows_last_result(self):
        self._prepare_two_chapters()
        self.page.history.remember_result(
            "20230001", "295", 1, "time", ["9999"], 1, 0
        )
        self.page.time_card.radio.setChecked(True)

        self.page._enqueue_current()

        self.assertEqual(self.page.queue_list.count(), 1)
        self.assertIn("上次 成功1/失败0", self.page.queue_list.item(0).text())

    # ---- 刷新兜底 ----

    def test_invalid_course_percent_is_tolerated(self):
        self.page.set_courses([{"id": "1", "name": "课程", "percent": "bad"}])
        self.assertTrue(self.page.refresh_button.isEnabled())
        self.assertIn("完成度 0%", self.page.course_combo.itemText(0))

    def test_to_int_handles_overflow(self):
        self.assertEqual(_to_int(float("inf"), 7), 7)

    def test_username_change_invalidates_loaded_courses(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.assertTrue(self.page.start_button.isEnabled())

        self.page.username_edit.setText("20230002")

        self.assertIsNone(self.page.course_combo.currentData())
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertIsNone(self.page.build_config(show_errors=True))
        self.assertIn("账号已变更", self.page.course_error.text())

    def test_refresh_inflight_username_change_discards_stale_response(self):
        self.fill_account()
        self.page._refresh_courses()
        self.assertTrue(self.page._courses_loading)

        self.page.username_edit.setText("20230002")
        self.assertFalse(self.page._courses_loading)
        self.assertTrue(self.page.refresh_button.isEnabled())

        self.page.set_courses(COURSES, owner="20230001")
        self.assertIsNone(self.page.course_combo.currentData())
        self.assertIn("账号已变更", self.page.course_combo.currentText())
        self.assertIsNone(self.page.cache.load("20230001"))
        self.assertIsNone(self.page.cache.load("20230002"))

        self.page.set_courses(COURSES, owner="20230002")
        self.assertEqual(self.page.course_combo.count(), 2)
        self.assertIsNotNone(self.page.cache.load("20230002"))

    def test_unit_error_preserves_course_and_blocks_start(self):
        self.fill_account()
        self.load_target()

        self.page.set_units_error("NETWORK_ERROR", "GET https://example timed out")

        self.assertEqual(self.page.course_combo.currentData(), "295")
        self.assertIsNone(self.page.unit_combo.currentData())
        self.assertIn("连接超时", self.page.unit_error.text())
        self.assertTrue(self.page.unit_error.isVisibleTo(self.page))
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertIsNone(self.page.build_config(show_errors=True))

        self.page.set_units(UNITS)
        self.assertEqual(self.page.unit_error.text(), "")
        self.assertFalse(self.page.unit_error.isVisibleTo(self.page))

    def test_chapter_error_preserves_course_and_unit_and_blocks_start(self):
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
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    }
                ],
            }
        )

        self.page.set_chapters_error("PLATFORM_CHANGED", "章节列表响应缺少 info")

        self.assertEqual(self.page.course_combo.currentData(), "295")
        self.assertEqual(self.page.unit_combo.currentData(), 1)
        self.assertIn("平台响应异常", self.page.chapter_error.text())
        self.assertTrue(self.page.chapter_error.isVisibleTo(self.page))
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertIsNone(self.page.build_config(show_errors=True))

    def test_prep_error_uses_friendly_message(self):
        self.page.set_prep_error("NETWORK_ERROR", "GET https://example 失败")
        self.assertIn("网络连接失败", self.page.course_error.text())
        self.assertTrue(self.page.refresh_button.isEnabled())

    def test_refresh_timeout_restores_controls(self):
        self.page.refresh_button.setEnabled(False)
        self.page._on_refresh_timeout()
        self.assertTrue(self.page.refresh_button.isEnabled())
        self.assertIn("超时", self.page._load_error)

    def test_network_timeout_message(self):
        self.page.set_prep_error("NETWORK_ERROR", "GET https://example timed out")
        self.assertIn("连接超时", self.page.course_error.text())

    def test_dns_failure_message(self):
        self.page.set_prep_error("NETWORK_ERROR", "getaddrinfo failed")
        self.assertIn("域名解析", self.page.course_error.text())

    def test_network_cache_fallback(self):
        self.fill_account()
        self.page.cache.save("20230001", COURSES)

        self.page.set_prep_error("NETWORK_ERROR", "GET https://example timed out")

        self.assertTrue(self.page._courses_from_cache)
        self.assertEqual(self.page.course_combo.count(), 2)
        self.assertIn("离线缓存", self.page.course_combo.itemText(0))
        self.assertIn("离线缓存", self.page.course_error.text())
        self.assertFalse(self.page.start_button.isEnabled())


    def test_empty_course_list_clears_units_and_chapters(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.assertEqual(self.page.chapter_list.count(), 1)

        self.page._refresh_courses()
        self.assertEqual(self.page.chapter_list.count(), 0)
        self.assertIn("等待课程列表", self.page.unit_combo.currentText())

        self.page.set_courses([], owner="20230001")

        self.assertEqual(self.page.course_combo.currentText(), "账号下没有课程")
        self.assertEqual(self.page.unit_combo.count(), 1)
        self.assertEqual(self.page.unit_combo.currentText(), "全部单元")
        self.assertEqual(self.page.chapter_list.count(), 0)
        self.assertFalse(self.page._chapters_loaded)
        self.assertFalse(self.page._units_loading)
        self.assertFalse(self.page.start_button.isEnabled())

    def test_stale_units_ignored_by_course_and_generation(self):
        self.fill_account()
        self.page.set_courses(COURSES)
        seq = self.page._units_seq

        self.page.set_units(UNITS, course_id="296", request_id=seq)
        self.assertTrue(self.page._units_loading)
        self.assertIn("单元加载中", self.page.unit_combo.currentText())

        self.page.set_units(UNITS, course_id="295", request_id=seq - 1)
        self.assertTrue(self.page._units_loading)
        self.assertIn("单元加载中", self.page.unit_combo.currentText())

        self.page.set_units(UNITS, course_id="295", request_id=seq)
        self.assertFalse(self.page._units_loading)
        self.assertEqual(self.page.unit_combo.count(), 3)

    def test_timeout_discards_late_courses_response(self):
        self.fill_account()
        self.page._refresh_courses()
        old_seq = self.page._courses_seq
        self.assertTrue(self.page._courses_loading)

        self.page._on_refresh_timeout()
        self.assertFalse(self.page._courses_loading)
        self.assertIn("超时", self.page.course_combo.currentText())

        self.page.set_courses(COURSES, owner="20230001", request_id=old_seq)
        self.assertIn("超时", self.page.course_combo.currentText())

        self.page._refresh_courses()
        new_seq = self.page._courses_seq
        self.page.set_courses(COURSES, owner="20230001", request_id=old_seq)
        self.assertIn("正在登录", self.page.course_combo.currentText())
        self.page.set_courses(COURSES, owner="20230001", request_id=new_seq)
        self.assertEqual(self.page.course_combo.count(), 2)

    def test_hidden_chapters_disabled_and_not_selected(self):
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
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    },
                    {
                        "id": "9002",
                        "name": "Hidden",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": False,
                    },
                ],
            }
        )

        hidden = self.page.chapter_list.item(1)
        self.assertFalse(self.page._item_enabled(hidden))
        self.assertEqual(hidden.checkState(), Qt.Unchecked)
        self.assertEqual(self.page._selected_chapter_ids(), ["9001"])
        self.assertIn("未开放 1 章", self.page.chapter_status.text())
        config = self.page.build_config(show_errors=True)
        self.assertEqual(config.chapter_ids, ["9001"])

    def test_accuracy_mode_hides_skip_and_always_filters_completed(self):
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
                        "name": "A",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": False,
                        "visible": True,
                    },
                    {
                        "id": "9002",
                        "name": "B",
                        "unit_index": 1,
                        "unit_name": "Unit 01",
                        "completed": True,
                        "visible": True,
                    },
                ],
            }
        )

        self.assertFalse(self.page.skip_completed_check.isVisibleTo(self.page))
        completed = self.page.chapter_list.item(1)
        self.assertFalse(self.page._item_enabled(completed))
        self.assertEqual(completed.checkState(), Qt.Unchecked)
        self.page.skip_completed_check.setChecked(False)
        self.assertEqual(self.page._selected_chapter_ids(), ["9001"])

        self.page.time_card.radio.setChecked(True)
        self.assertTrue(self.page.skip_completed_check.isVisibleTo(self.page))
        self.page.skip_completed_check.setChecked(False)
        self.assertEqual(self.page._selected_chapter_ids(), ["9001", "9002"])

    def test_prep_error_codes_are_actionable_and_recoverable(self):
        self.fill_account()
        cases = (
            ("AUTH_ERROR", "账号或密码错误", "detail"),
            ("SECURITY_CHECK", "平台要求额外验证", "detail"),
            ("PLATFORM_CHANGED", "平台响应异常", "detail"),
            ("TIMEOUT", "请求超时", "detail"),
            ("UNEXPECTED", "内部异常", "内部异常"),
        )
        for code, expected, message in cases:
            with self.subTest(code=code):
                self.page.set_prep_error(code, message)
                self.assertIn(expected, self.page.course_error.text())
                self.assertTrue(self.page.refresh_button.isEnabled())
                self.assertFalse(self.page.start_button.isEnabled())

        self.page.set_courses(COURSES, owner="20230001")
        self.assertEqual(self.page.course_error.text(), "")

    def test_key_controls_have_accessible_names(self):
        expected = {
            self.page.username_edit: "用户名",
            self.page.password_edit: "密码",
            self.page.show_password: "显示或隐藏密码",
            self.page.account_combo: "历史账号",
            self.page.course_combo: "课程",
            self.page.unit_combo: "单元",
            self.page.chapter_list: "章节清单",
            self.page.start_button: "开始任务",
        }
        for widget, name in expected.items():
            self.assertEqual(widget.accessibleName(), name)

    def test_next_step_guidance_and_disabled_reason(self):
        self.assertIn("填写账号与密码", self.page.next_step_label.text())
        self.assertFalse(self.page.start_button.isEnabled())
        self.assertTrue(self.page.start_button.toolTip())

        self.fill_account()
        self.page.set_courses(COURSES)
        self.assertIn("等待单元", self.page.next_step_label.text())
        self.page.set_units(UNITS)
        self.assertIn("等待章节", self.page.next_step_label.text())
        self.complete_chapters()
        self.assertIn("准备就绪", self.page.next_step_label.text())

        self.page.password_edit.clear()
        self.assertIn("填写账号与密码", self.page.next_step_label.text())

        self.page.set_editable(False)
        self.assertIn("配置已锁定", self.page.next_step_label.text())
        self.assertIn("锁定", self.page.start_button.toolTip())

    def test_build_config_scrolls_to_first_error(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.page.username_edit.clear()

        with patch.object(self.page._scroll, "ensureWidgetVisible") as ensure:
            self.assertIsNone(self.page.build_config(show_errors=True))
        ensure.assert_called_once()
        self.assertIs(ensure.call_args[0][0], self.page.username_edit)

    def test_build_config_scrolls_to_chapter_error(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.page.chapter_list.clear()
        with patch.object(self.page._scroll, "ensureWidgetVisible") as ensure:
            self.assertIsNone(self.page.build_config(show_errors=True))
        ensure.assert_called_once()
        self.assertIs(ensure.call_args[0][0], self.page.chapter_list)

    def test_queue_clear_requires_confirmation(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.page._enqueue_current()
        self.assertEqual(len(self.store.queue), 1)

        with patch("app.pages.config_page.confirm", return_value=False):
            self.page._clear_queue_confirmed()
        self.assertEqual(len(self.store.queue), 1)

        with patch("app.pages.config_page.confirm", return_value=True) as confirm:
            self.page._clear_queue_confirmed()
        self.assertEqual(confirm.call_args.kwargs.get("accept_text"), "清空队列")
        self.assertEqual(self.store.queue, [])

    def test_reset_requires_confirmation_and_clears_password(self):
        self.fill_account()
        self.page.password_edit.setText("secret")

        with patch("app.pages.config_page.confirm", return_value=False):
            self.page._on_reset_clicked()
        self.assertEqual(self.page.username_edit.text(), "20230001")
        self.assertEqual(self.page.password_edit.text(), "secret")

        with patch("app.pages.config_page.confirm", return_value=True) as confirm:
            self.page._on_reset_clicked()
        self.assertEqual(confirm.call_args.kwargs.get("accept_text"), "重置配置")
        self.assertEqual(self.page.username_edit.text(), "")
        self.assertEqual(self.page.password_edit.text(), "")

    def test_clear_password_button(self):
        self.fill_account()
        self.page.show_password.setChecked(True)
        self.assertEqual(self.page.password_edit.echoMode(), QLineEdit.Normal)

        self.page.clear_password_button.click()

        self.assertEqual(self.page.password_edit.text(), "")
        self.assertEqual(self.page.password_edit.echoMode(), QLineEdit.Password)
        self.assertFalse(self.page.show_password.isChecked())
        self.assertEqual(self.page.show_password.text(), "显示")

    def test_running_hint_follows_state(self):
        expected = (
            (TaskState.STARTING, "正在启动"),
            (TaskState.RUNNING, "任务运行中"),
            (TaskState.PAUSING, "当前章节结束后暂停"),
            (TaskState.PAUSED, "已暂停"),
            (TaskState.STOPPING, "等待当前请求结束"),
        )
        for state, text in expected:
            with self.subTest(state=state.value):
                self.store.state = state
                self.page.set_editable(False)
                self.assertIn(text, self.page.running_hint.text())

    def test_error_actions_retry_and_log(self):
        self.fill_account()
        self.page.set_prep_error("NETWORK_ERROR", "GET https://example timed out")
        self.assertTrue(self.page.retry_error_button.isVisibleTo(self.page))
        self.assertTrue(self.page.error_log_button.isVisibleTo(self.page))
        self.assertEqual(self.page.retry_error_button.text(), "重新刷新课程")

        with patch.object(self.page, "_refresh_courses") as refresh:
            self.page.retry_error_button.click()
        refresh.assert_called_once()

        log_requests = []
        self.page.blockSignals(False)
        self.page.log_requested.connect(lambda: log_requests.append(1))
        self.page.error_log_button.click()
        self.assertEqual(len(log_requests), 1)

        self.load_target()
        self.page.set_units_error("NETWORK_ERROR", "timed out")
        self.assertEqual(self.page.retry_error_button.text(), "重新加载单元")
        with patch.object(self.page, "_request_units") as retry_units:
            self.page.retry_error_button.click()
        retry_units.assert_called_once()

        self.page.set_units(UNITS, course_id="295")
        self.page.set_chapters_error("NETWORK_ERROR", "timed out")
        self.assertEqual(self.page.retry_error_button.text(), "重新加载章节")
        with patch.object(self.page, "_request_chapters") as retry_chapters:
            self.page.retry_error_button.click()
        retry_chapters.assert_called_once()

    def test_refresh_clears_chapters_while_loading(self):
        self.fill_account()
        self.load_target()
        self.complete_chapters()
        self.page._refresh_courses()
        self.assertEqual(self.page.chapter_list.count(), 0)
        self.assertEqual(self.page.chapter_status.text(), "等待课程列表…")


if __name__ == "__main__":
    unittest.main()
