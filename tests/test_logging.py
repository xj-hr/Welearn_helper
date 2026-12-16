import logging
import sys
import tempfile
import unittest
from pathlib import Path

from core.logging import (
    LOGGER_NAME,
    log_exception,
    log_line,
    mask_text,
    mask_username,
    setup_file_logging,
    setup_file_logging_safe,
)


class FileLoggingTest(unittest.TestCase):
    def setUp(self):
        self.logger = logging.getLogger(LOGGER_NAME)
        self.saved_handlers = list(self.logger.handlers)
        self.added_handlers = []
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        for handler in self.added_handlers:
            handler.close()
            self.logger.removeHandler(handler)
        for handler in self.saved_handlers:
            if handler not in self.logger.handlers:
                self.logger.addHandler(handler)
        self.tmp.cleanup()

    def _enable(self) -> Path:
        before = list(self.logger.handlers)
        path = setup_file_logging(Path(self.tmp.name))
        self.added_handlers = [
            handler for handler in self.logger.handlers if handler not in before
        ]
        return path

    def test_writes_masked_username(self):
        path = self._enable()
        log_line("info", "登录", "用户 13800138000 登录成功", "13800138000")

        for handler in self.added_handlers:
            handler.flush()
        text = path.read_text(encoding="utf-8")
        self.assertIn("1***0", text)
        self.assertNotIn("13800138000", text)
        self.assertIn("登录成功", text)

    def test_second_setup_reuses_handler(self):
        path = self._enable()
        again = setup_file_logging(Path(self.tmp.name))
        self.assertEqual(path, again)
        self.assertEqual(len(self.added_handlers), 1)

    def test_mask_username_short(self):
        self.assertEqual(mask_username("ab"), "***")
        self.assertEqual(mask_username(""), "未配置")

    def test_mask_text_handles_special_chars_and_truncation(self):
        username = "user.name+tag [x]"
        text = "hello %s again %s" % (username, username)
        masked = mask_text(text, username)
        self.assertNotIn(username, masked)
        self.assertIn("u***]", masked)
        self.assertEqual(len(mask_text("a" * 600, "u")), 500)

    def test_log_line_without_setup_is_noop(self):
        self.logger.handlers.clear()
        log_line("info", "任务", "hello")
        self.assertEqual(self.logger.handlers, [])

    def test_safe_setup_returns_none_for_unwritable_path(self):
        blocked = Path(self.tmp.name) / "blocked"
        blocked.write_text("x", encoding="utf-8")
        self.assertIsNone(setup_file_logging_safe(blocked))

    def test_log_exception_writes_traceback(self):
        path = self._enable()
        try:
            1 / 0
        except ZeroDivisionError:
            log_exception("崩溃", sys.exc_info())

        for handler in self.added_handlers:
            handler.flush()
        text = path.read_text(encoding="utf-8")
        self.assertIn("崩溃", text)
        self.assertIn("ZeroDivisionError", text)


if __name__ == "__main__":
    unittest.main()
