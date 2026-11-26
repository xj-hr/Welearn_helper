import unittest
from unittest.mock import patch

import welearn_accuracy
import welearn_time


class EntryShellTest(unittest.TestCase):
    def test_time_shell_delegates_to_core(self):
        calls = []

        def fake_run(ask):
            calls.append("run")
            return 0

        with patch.object(welearn_time, "run_time_cli", side_effect=fake_run), patch.object(
            welearn_time, "ask", side_effect=lambda _prompt: calls.append("wait") or ""
        ):
            code = welearn_time.welearn_time_run()

        self.assertEqual(code, 0)
        self.assertEqual(calls, ["run", "wait"])

    def test_accuracy_shell_delegates_to_core(self):
        calls = []

        def fake_run(ask):
            calls.append("run")
            return 0

        with patch.object(
            welearn_accuracy, "run_accuracy_cli", side_effect=fake_run
        ), patch.object(
            welearn_accuracy, "ask", side_effect=lambda _prompt: calls.append("wait") or ""
        ):
            code = welearn_accuracy.welearn_accuracy_run()

        self.assertEqual(code, 0)
        self.assertEqual(calls, ["run", "wait"])


if __name__ == "__main__":
    unittest.main()
