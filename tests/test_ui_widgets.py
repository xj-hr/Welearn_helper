import unittest

from tests.qt_support import HAS_QT, ensure_app

if HAS_QT:
    from PySide6.QtWidgets import QLabel

    from app.core.contract import STATE_TONE, TaskMode, TaskState
    from app.widgets.card import Card, StatCard
    from app.widgets.mode_card import ModeCard
    from app.widgets.status_badge import StatusBadge


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class WidgetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def test_card_header(self):
        card = Card("账号", "说明文字", index="01", aside="Credentials")
        texts = [label.text() for label in card.findChildren(QLabel)]
        self.assertIn("01", texts)
        self.assertIn("账号", texts)
        self.assertIn("Credentials", texts)
        self.assertIn("说明文字", texts)

    def test_stat_card_tone_and_last(self):
        card = StatCard("RESULT / 成功 · 失败", "3 / 1")
        card.set_value("4 / 2", "danger")
        card.set_last(True)

        self.assertEqual(card.value_label.text(), "4 / 2")
        self.assertEqual(card.value_label.property("tone"), "danger")
        self.assertTrue(card.property("last"))

    def test_mode_card_selected_property(self):
        card = ModeCard(TaskMode.TIME, "学习时长", "模拟心跳")
        card.radio.setChecked(True)
        self.assertTrue(card.property("selected"))
        card.radio.setChecked(False)
        self.assertFalse(card.property("selected"))

    def test_status_badge(self):
        badge = StatusBadge()
        badge.set_state(TaskState.PAUSED)
        self.assertIn("已暂停", badge.text())
        self.assertEqual(badge.property("tone"), STATE_TONE[TaskState.PAUSED])


if __name__ == "__main__":
    unittest.main()
