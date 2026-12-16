import json
import tempfile
import unittest
from pathlib import Path

from core.cache import CourseCache


class CourseCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = CourseCache(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip(self):
        courses = [{"id": "295", "name": "课程", "percent": 25}]
        self.cache.save("20230001", courses)

        loaded = self.cache.load("20230001")
        self.assertIsNotNone(loaded)
        items, saved_at = loaded
        self.assertEqual(items, courses)
        self.assertTrue(saved_at)

    def test_accounts_are_isolated(self):
        self.cache.save("a", [{"id": "1", "name": "A", "percent": 1}])
        self.assertIsNone(self.cache.load("b"))

    def test_expired_cache_is_ignored(self):
        self.cache.save("a", [{"id": "1", "name": "A", "percent": 1}])
        path = next(Path(self.tmp.name).glob("courses-*.json"))
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["saved_at"] = "2000-01-01T00:00:00"
        path.write_text(json.dumps(payload), encoding="utf-8")

        self.assertIsNone(self.cache.load("a"))

    def test_corrupt_cache_is_ignored(self):
        self.cache.save("a", [{"id": "1", "name": "A", "percent": 1}])
        path = next(Path(self.tmp.name).glob("courses-*.json"))
        path.write_text("{bad", encoding="utf-8")

        self.assertIsNone(self.cache.load("a"))

    def test_blank_username_is_not_persisted_or_loaded(self):
        self.cache.save("", [{"id": "1", "name": "A", "percent": 1}])
        self.cache.save("   ", [{"id": "1", "name": "A", "percent": 1}])

        self.assertEqual(list(Path(self.tmp.name).glob("courses-*.json")), [])
        self.assertIsNone(self.cache.load(""))
        self.assertIsNone(self.cache.load("   "))

    def test_saved_schema_and_invalid_fields(self):
        items = [
            {"name": "无 id", "percent": "bad"},
            {"id": "2", "name": "课程2", "percent": "bad"},
        ]
        self.cache.save("a", items)
        path = next(Path(self.tmp.name).glob("courses-*.json"))
        payload = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(payload["version"], 1)
        self.assertEqual(
            payload["courses"],
            [
                {"id": "", "name": "无 id", "percent": 0},
                {"id": "2", "name": "课程2", "percent": 0},
            ],
        )
        loaded = self.cache.load("a")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded[0], [{"id": "2", "name": "课程2", "percent": 0}])

    def test_nonfinite_cache_payload_is_ignored(self):
        self.cache.save("a", [{"id": "1", "name": "A", "percent": 1}])
        path = next(Path(self.tmp.name).glob("courses-*.json"))
        path.write_text(
            '{"version": 1, "saved_at": "2099-01-01T00:00:00", '
            '"courses": [{"id": "1", "name": "A", "percent": Infinity}]}',
            encoding="utf-8",
        )

        self.assertIsNone(self.cache.load("a"))


if __name__ == "__main__":
    unittest.main()
