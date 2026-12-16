import json
import tempfile
import unittest
from pathlib import Path

from core.config import RangeParam
from core.settings import (
    AppSettings,
    _is_writable,
    load_settings,
    save_settings,
)


class SettingsRoundTripTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "settings.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_corrupt_file_is_backed_up(self):
        self.path.write_text("{bad", encoding="utf-8")

        settings = load_settings(self.path)

        self.assertEqual(settings.usernames, [])
        self.assertFalse(self.path.exists())
        backups = list(Path(self.tmp.name).glob("settings.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertRegex(
            backups[0].name,
            r"^settings\.json\.corrupt-\d{8}-\d{6}-\d{6}\.bak$",
        )

    def test_round_trip(self):
        settings = AppSettings(
            usernames=["20230001", "20230002"],
            last_username="20230002",
            last_mode="time",
            last_course_id="296",
            last_unit_index=3,
            accuracy=RangeParam(mode="random", fixed=100, minimum=70, maximum=90),
            duration=RangeParam(mode="fixed", fixed=45, minimum=10, maximum=30),
        )
        save_settings(settings, self.path)
        loaded = load_settings(self.path)

        self.assertEqual(loaded.usernames, ["20230001", "20230002"])
        self.assertEqual(loaded.last_username, "20230002")
        self.assertEqual(loaded.last_mode, "time")
        self.assertEqual(loaded.last_course_id, "296")
        self.assertEqual(loaded.last_unit_index, 3)
        self.assertEqual(loaded.accuracy.mode, "random")
        self.assertEqual(loaded.accuracy.maximum, 90)
        self.assertEqual(loaded.duration.fixed, 45)

    def test_password_never_written(self):
        settings = AppSettings(last_username="20230001")
        save_settings(settings, self.path)
        text = self.path.read_text(encoding="utf-8")
        payload = json.loads(text)

        self.assertNotIn("password", text.lower())
        self.assertNotIn("pwd", payload)
        self.assertEqual(
            set(payload),
            {
                "usernames",
                "last_username",
                "last_mode",
                "last_course_id",
                "last_unit_index",
                "accuracy",
                "duration",
            },
        )

    def test_save_creates_nested_parent_directories(self):
        nested = Path(self.tmp.name) / "nested" / "deeper" / "settings.json"

        save_settings(AppSettings(last_username="u1"), nested)

        self.assertTrue(nested.exists())
        self.assertEqual(load_settings(nested).last_username, "u1")

    def test_load_partial_settings_uses_defaults(self):
        self.path.write_text(
            json.dumps({"last_mode": "bad", "last_unit_index": "-2"}),
            encoding="utf-8",
        )

        loaded = load_settings(self.path)

        self.assertEqual(loaded.last_mode, "accuracy")
        self.assertEqual(loaded.last_unit_index, 0)
        self.assertEqual(loaded.last_course_id, "")

    def test_missing_file_returns_defaults(self):
        loaded = load_settings(Path(self.tmp.name) / "missing.json")
        self.assertEqual(loaded.usernames, [])
        self.assertEqual(loaded.last_mode, "accuracy")

    def test_corrupt_file_returns_defaults(self):
        self.path.write_text("{not-json", encoding="utf-8")
        loaded = load_settings(self.path)
        self.assertEqual(loaded, AppSettings())

    def test_remember_username_orders_and_deduplicates(self):
        settings = AppSettings(usernames=["old", "20230001"])
        settings.remember_username("20230001")
        self.assertEqual(settings.usernames[0], "20230001")
        self.assertEqual(settings.usernames.count("20230001"), 1)
        self.assertEqual(settings.last_username, "20230001")

    def test_remember_username_limits_history(self):
        settings = AppSettings()
        for index in range(15):
            settings.remember_username("user%02d" % index)
        self.assertEqual(len(settings.usernames), 10)

    def test_nonfinite_json_is_backed_up(self):
        self.path.write_text(
            '{"last_unit_index": Infinity, "accuracy": {"fixed": Infinity}}',
            encoding="utf-8",
        )

        loaded = load_settings(self.path)

        self.assertEqual(loaded, AppSettings())
        self.assertFalse(self.path.exists())
        self.assertEqual(
            len(list(Path(self.tmp.name).glob("settings.json.corrupt-*.bak"))), 1
        )

    def test_invalid_numeric_values_use_defaults(self):
        self.path.write_text(
            json.dumps(
                {
                    "last_unit_index": "not-int",
                    "accuracy": {"fixed": "bad", "min": None, "max": "bad"},
                }
            ),
            encoding="utf-8",
        )

        loaded = load_settings(self.path)

        self.assertEqual(loaded.last_unit_index, 0)
        self.assertEqual(loaded.accuracy.fixed, 100)
        self.assertEqual(loaded.accuracy.minimum, 70)
        self.assertEqual(loaded.accuracy.maximum, 100)


class ConfigDirWriteTest(unittest.TestCase):
    def test_temp_dir_is_writable(self):
        with tempfile.TemporaryDirectory() as name:
            self.assertTrue(_is_writable(Path(name)))

    def test_file_is_not_writable_dir(self):
        with tempfile.TemporaryDirectory() as name:
            blocked = Path(name) / "blocked"
            blocked.write_text("x", encoding="utf-8")
            self.assertFalse(_is_writable(blocked))

    def test_nested_directory_is_writable(self):
        with tempfile.TemporaryDirectory() as name:
            self.assertTrue(_is_writable(Path(name) / "nested" / "dir"))


if __name__ == "__main__":
    unittest.main()
