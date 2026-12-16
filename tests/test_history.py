import json
import tempfile
import threading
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

    def test_record_key_and_raw_disk_schema(self):
        self.assertEqual(record_key("295", 1, "time"), "295:1:time")
        store = HistoryStore(self.path)
        store.remember_selection("u1", "295", 1, "time", ["9001"], False)
        store.remember_result("u1", "295", 1, "time", ["9001"], 1, 0)

        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)
        record = payload["accounts"]["u1"]["295:1:time"]
        self.assertEqual(
            set(record),
            {
                "executed_ids",
                "selected_ids",
                "selection_saved",
                "skip_completed",
                "succeeded",
                "failed",
                "updated_at",
                "has_run",
            },
        )
        self.assertEqual(record["executed_ids"], ["9001"])
        self.assertEqual(record["selected_ids"], ["9001"])
        self.assertTrue(record["selection_saved"])
        self.assertFalse(record["skip_completed"])
        self.assertEqual(record["succeeded"], 1)
        self.assertEqual(record["failed"], 0)
        self.assertTrue(record["has_run"])
        self.assertTrue(record["updated_at"])

    def test_loaded_record_fields_are_normalized(self):
        payload = {
            "version": 1,
            "accounts": {
                "u1": {
                    "295:1:time": {
                        "executed_ids": ["9001", "", "9001", " 9002 "],
                        "selected_ids": ["", "9003", "9003"],
                        "succeeded": -5,
                        "failed": "bad",
                        "skip_completed": 0,
                        "has_run": 1,
                    },
                    "295:2:time": {"succeeded": 3, "failed": 2},
                }
            },
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")

        record = HistoryStore(self.path).get("u1", "295", 1, "time")
        self.assertIsNotNone(record)
        self.assertEqual(record.executed_ids, ["9001", "9002"])
        self.assertEqual(record.selected_ids, ["9003"])
        self.assertEqual(record.succeeded, 0)
        self.assertEqual(record.failed, 0)
        self.assertFalse(record.skip_completed)
        self.assertFalse(record.selection_saved)
        self.assertTrue(record.has_run)
        self.assertEqual(record.updated_at, "")

        valid = HistoryStore(self.path).get("u1", "295", 2, "time")
        self.assertIsNotNone(valid)
        self.assertEqual(valid.succeeded, 3)
        self.assertEqual(valid.failed, 2)
        self.assertTrue(valid.skip_completed)
        self.assertFalse(valid.has_run)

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

    def test_stale_instance_merges_before_write(self):
        runner_store = HistoryStore(self.path)
        config_store = HistoryStore(self.path)
        config_store.remember_selection("u", "295", 1, "time", ["9001"], False)

        runner_store.remember_result("u", "295", 1, "time", ["9001"], 1, 0)

        record = HistoryStore(self.path).get("u", "295", 1, "time")
        self.assertEqual(record.executed_ids, ["9001"])
        self.assertEqual(record.selected_ids, ["9001"])
        self.assertTrue(record.selection_saved)
        self.assertFalse(record.skip_completed)
        self.assertTrue(record.has_run)

    def test_concurrent_stores_keep_all_accounts(self):
        stores = [HistoryStore(self.path) for _ in range(8)]

        def worker(index):
            stores[index].remember_selection(
                "user%d" % index, "295", 1, "time", ["chapter%d" % index], True
            )

        threads = [
            threading.Thread(target=worker, args=(index,)) for index in range(8)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(
            set(payload["accounts"]), {"user%d" % index for index in range(8)}
        )

    def test_nonfinite_json_is_backed_up(self):
        self.path.write_text(
            '{"version": 1, "accounts": {"u": {"295:1:time": '
            '{"succeeded": Infinity}}}}',
            encoding="utf-8",
        )

        store = HistoryStore(self.path)

        self.assertIsNone(store.get("u", "295", 1, "time"))
        self.assertFalse(self.path.exists())
        self.assertEqual(
            len(list(Path(self.tmp.name).glob("history.json.corrupt-*.bak"))), 1
        )


if __name__ == "__main__":
    unittest.main()
