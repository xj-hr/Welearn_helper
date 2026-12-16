import json
import sys
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.cache import CourseCache
from core.history import HistoryStore
from core.settings import AppSettings, load_settings, save_settings


class PersistenceConcurrencyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_concurrent_history_writers_keep_both_accounts(self):
        path = self.base / "history.json"
        barrier = threading.Barrier(2)
        errors = []

        def writer(username):
            try:
                store = HistoryStore(path)
                barrier.wait(timeout=5)
                store.remember_result(username, "295", 1, "time", ["9001"], 1, 0)
            except Exception as exc:  # pragma: no cover - 失败时收集
                errors.append(exc)

        threads = [
            threading.Thread(target=writer, args=("user_a",)),
            threading.Thread(target=writer, args=("user_b",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(errors, [])
        history = HistoryStore(path)
        self.assertIsNotNone(history.get("user_a", "295", 1, "time"))
        self.assertIsNotNone(history.get("user_b", "295", 1, "time"))

    def test_concurrent_settings_writes_leave_valid_json(self):
        path = self.base / "settings.json"
        barrier = threading.Barrier(2)
        errors = []

        def writer(name):
            try:
                settings = AppSettings()
                settings.remember_username(name)
                barrier.wait(timeout=5)
                save_settings(settings, path)
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [
            threading.Thread(target=writer, args=("user_a",)),
            threading.Thread(target=writer, args=("user_b",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(errors, [])
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn(payload["last_username"], ("user_a", "user_b"))
        loaded = load_settings(path)
        self.assertIn(loaded.last_username, ("user_a", "user_b"))

    def test_old_and_partial_files_load_with_defaults(self):
        settings_path = self.base / "settings.json"
        settings_path.write_text(
            json.dumps({"last_username": "old_user", "unknown": 1}), encoding="utf-8"
        )
        loaded = load_settings(settings_path)
        self.assertEqual(loaded.last_username, "old_user")
        self.assertEqual(loaded.last_mode, "accuracy")

        history_path = self.base / "history.json"
        history_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "accounts": {
                        "old_user": {
                            "295:1:time": {
                                "executed_ids": ["9001"],
                                "has_run": True,
                                "extra_field": "ignored",
                            }
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        history = HistoryStore(history_path)
        record = history.get("old_user", "295", 1, "time")
        self.assertIsNotNone(record)
        self.assertEqual(record.executed_ids, ["9001"])

        cache = CourseCache(self.base / "cache")
        cache.save("u", [{"id": "295", "name": "课程", "percent": 25}])
        loaded_cache = cache.load("u")
        self.assertIsNotNone(loaded_cache)
        self.assertEqual(loaded_cache[0][0]["id"], "295")

    def test_corrupt_backup_does_not_break_subsequent_load(self):
        path = self.base / "settings.json"
        path.write_text("{broken", encoding="utf-8")
        self.assertEqual(load_settings(path).last_username, "")
        backups = list(self.base.glob("settings.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)
        save_settings(AppSettings(usernames=["u"], last_username="u"), path)
        self.assertEqual(load_settings(path).last_username, "u")


if __name__ == "__main__":
    unittest.main()
