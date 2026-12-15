import tempfile
import unittest
from pathlib import Path

from core.history import (
    MAX_RECORDS_PER_ACCOUNT,
    HistoryStore,
    default_history_path,
    record_key,
)


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "history.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_corrupt_file_is_backed_up(self):
        self.path.write_text("{bad", encoding="utf-8")

        store = HistoryStore(self.path)

        self.assertEqual(store.history.accounts, {})
        self.assertFalse(self.path.exists())
        backups = list(Path(self.tmp.name).glob("history.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)

    def test_selection_persists_across_reload(self):
        store = HistoryStore(self.path)
        store.remember_selection("20230001", "295", 1, "time", ["9001", "9002"], False)

        reloaded = HistoryStore(self.path)
        record = reloaded.get("20230001", "295", 1, "time")
        self.assertIsNotNone(record)
        self.assertEqual(record.selected_ids, ["9001", "9002"])
        self.assertFalse(record.skip_completed)
        self.assertTrue(record.selection_saved)
        self.assertFalse(record.has_result())
        self.assertTrue(record.updated_at)

    def test_modes_and_accounts_are_isolated(self):
        store = HistoryStore(self.path)
        store.remember_selection("20230001", "295", 1, "time", ["9001"], True)
        store.remember_selection("20230001", "295", 1, "accuracy", ["9002"], False)
        store.remember_selection("20230002", "295", 1, "time", ["9003"], True)

        self.assertEqual(store.get("20230001", "295", 1, "time").selected_ids, ["9001"])
        self.assertEqual(
            store.get("20230001", "295", 1, "accuracy").selected_ids, ["9002"]
        )
        self.assertEqual(store.get("20230002", "295", 1, "time").selected_ids, ["9003"])
        self.assertIsNone(store.get("20230003", "295", 1, "time"))

    def test_result_merges_executed_ids_and_counts(self):
        store = HistoryStore(self.path)
        store.remember_result("20230001", "295", 1, "time", ["9001"], 1, 0)
        store.remember_result("20230001", "295", 1, "time", ["9002", "9001"], 1, 1)

        record = store.get("20230001", "295", 1, "time")
        self.assertEqual(record.executed_ids, ["9001", "9002"])
        self.assertEqual(record.succeeded, 1)
        self.assertEqual(record.failed, 1)

    def test_records_are_capped_per_account(self):
        store = HistoryStore(self.path)
        for index in range(MAX_RECORDS_PER_ACCOUNT + 5):
            store.remember_selection(
                "20230001", "295", index, "time", ["9001"], True
            )

        records = store.history.accounts["20230001"]
        self.assertEqual(len(records), MAX_RECORDS_PER_ACCOUNT)
        self.assertNotIn(record_key("295", 0, "time"), records)

    def test_corrupted_file_is_ignored(self):
        self.path.write_text("{not-json", encoding="utf-8")
        store = HistoryStore(self.path)
        self.assertIsNone(store.get("20230001", "295", 1, "time"))

        store.remember_selection("20230001", "295", 1, "time", ["9001"], True)
        self.assertTrue(self.path.exists())

    def test_no_password_written(self):
        store = HistoryStore(self.path)
        store.remember_selection("20230001", "295", 1, "time", ["9001"], True)

        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn("password", text)
        self.assertNotIn("pwd", text)
        leftovers = list(self.path.parent.glob(".history-*"))
        self.assertEqual(leftovers, [])

    def test_default_path_is_under_app_dir(self):
        self.assertEqual(default_history_path().name, "history.json")


if __name__ == "__main__":
    unittest.main()
