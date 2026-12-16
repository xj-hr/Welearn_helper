import io
import json
import threading
import time
import unittest

import ui_sidecar as sidecar

from ui_sidecar import _TimeoutSession


class _FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return "get"

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return "post"

    @property
    def headers(self):
        return {"X-Test": "1"}


class TimeoutSessionTest(unittest.TestCase):
    def test_injects_default_timeout(self):
        raw = _FakeSession()
        wrapper = _TimeoutSession(raw, timeout=7.5)

        wrapper.get("https://example.com")
        wrapper.post("https://example.com")

        self.assertEqual(raw.calls[0][2]["timeout_seconds"], 7)
        self.assertEqual(raw.calls[1][2]["timeout_seconds"], 7)
        self.assertEqual(wrapper.headers["X-Test"], "1")

    def test_keeps_explicit_timeout(self):
        raw = _FakeSession()
        wrapper = _TimeoutSession(raw, timeout=7.5)

        wrapper.get("https://example.com", timeout_seconds=1)

        self.assertEqual(raw.calls[0][2]["timeout_seconds"], 1)


class StoppableSessionTest(unittest.TestCase):
    def tearDown(self):
        sidecar.CONTROL.active = False
        sidecar.CONTROL.mode = ""
        sidecar.CONTROL.stop = False
        sidecar.CONTROL.pause = False

    def test_requests_raise_when_stopped(self):
        raw = _FakeSession()
        wrapper = sidecar._StoppableSession(raw)
        sidecar.CONTROL.stop = True

        with self.assertRaises(sidecar._TaskStopped):
            wrapper.get("https://example.com")
        with self.assertRaises(sidecar._TaskStopped):
            wrapper.post("https://example.com")

        self.assertEqual(raw.calls, [])

    def test_accuracy_stop_is_cooperative(self):
        sidecar.CONTROL.active = True
        sidecar.CONTROL.mode = "accuracy"
        sidecar.CONTROL.stop = False
        buffer = io.StringIO()
        original = sidecar._STDOUT
        sidecar._STDOUT = buffer
        try:
            sidecar._handle_control("stop")
        finally:
            sidecar._STDOUT = original

        self.assertTrue(sidecar.CONTROL.stop)
        self.assertIn('"state": "stopping"', buffer.getvalue())

    def _wait_for_text(self, buffer, text, timeout=1.5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if text in buffer.getvalue():
                return True
            time.sleep(0.02)
        return text in buffer.getvalue()

    def test_pause_emits_state_and_resume_continues(self):
        raw = _FakeSession()
        wrapper = sidecar._StoppableSession(raw)
        buffer = io.StringIO()
        original = sidecar._STDOUT
        sidecar._STDOUT = buffer
        sidecar.CONTROL.active = True
        sidecar.CONTROL.pause = True
        sidecar.CONTROL.stop = False
        results = []

        def call():
            results.append(wrapper.get("https://example.com"))

        thread = threading.Thread(target=call)
        try:
            thread.start()
            self.assertTrue(
                self._wait_for_text(buffer, '"state": "paused"'),
                buffer.getvalue(),
            )
            self.assertTrue(thread.is_alive())
            self.assertEqual(raw.calls, [])

            sidecar._handle_control("resume")
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertEqual(results, ["get"])
            self.assertEqual(len(raw.calls), 1)
            events = [
                json.loads(line)
                for line in buffer.getvalue().splitlines()
                if line.strip()
            ]
            states = [event.get("state") for event in events if event["type"] == "state"]
            self.assertEqual(states, ["paused", "running"])
            self.assertTrue(any(event.get("message") == "继续运行" for event in events))
        finally:
            sidecar.CONTROL.pause = False
            sidecar.CONTROL.active = False
            sidecar._STDOUT = original

    def test_stop_while_paused_raises_without_request(self):
        raw = _FakeSession()
        wrapper = sidecar._StoppableSession(raw)
        buffer = io.StringIO()
        original = sidecar._STDOUT
        sidecar._STDOUT = buffer
        sidecar.CONTROL.active = True
        sidecar.CONTROL.pause = True
        sidecar.CONTROL.stop = False
        errors = []

        def call():
            try:
                wrapper.get("https://example.com")
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=call)
        try:
            thread.start()
            self.assertTrue(self._wait_for_text(buffer, '"state": "paused"'))
            sidecar._handle_control("stop")
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertEqual(len(errors), 1)
            self.assertIsInstance(errors[0], sidecar._TaskStopped)
            self.assertEqual(raw.calls, [])
        finally:
            sidecar.CONTROL.pause = False
            sidecar.CONTROL.stop = False
            sidecar.CONTROL.active = False
            sidecar._STDOUT = original


class WatchdogTest(unittest.TestCase):
    def setUp(self):
        self.buffer = io.StringIO()
        self.original_stdout = sidecar._STDOUT
        sidecar._STDOUT = self.buffer
        sidecar.CONTROL.active = True
        sidecar.CONTROL.stalled = False
        sidecar.CONTROL.stop = False
        sidecar.CONTROL.pause = False
        sidecar.CONTROL.last_event = 100.0

    def tearDown(self):
        sidecar._STDOUT = self.original_stdout
        sidecar.CONTROL.active = False
        sidecar.CONTROL.stalled = False
        sidecar.CONTROL.stop = False
        sidecar.CONTROL.pause = False

    def events(self):
        return [
            json.loads(line)
            for line in self.buffer.getvalue().splitlines()
            if line.strip()
        ]

    def test_pause_skips_timeout_and_refreshes_last_event(self):
        sidecar.CONTROL.pause = True

        sidecar._watchdog_once(now=200.0)

        self.assertFalse(sidecar.CONTROL.stop)
        self.assertFalse(sidecar.CONTROL.stalled)
        self.assertEqual(sidecar.CONTROL.last_event, 200.0)
        self.assertEqual(self.events(), [])

    def test_unpaused_stall_requests_stop(self):
        sidecar.CONTROL.pause = False

        sidecar._watchdog_once(now=131.0)

        self.assertTrue(sidecar.CONTROL.stop)
        self.assertTrue(sidecar.CONTROL.stalled)
        events = self.events()
        self.assertEqual(events[-1]["type"], "error")
        self.assertEqual(events[-1]["code"], "NETWORK_ERROR")
        self.assertIn("超过 30 秒", events[-1]["message"])

    def test_within_threshold_does_not_stop(self):
        sidecar._watchdog_once(now=130.0)

        self.assertFalse(sidecar.CONTROL.stop)
        self.assertFalse(sidecar.CONTROL.stalled)
        self.assertEqual(self.events(), [])


class ProtocolTest(unittest.TestCase):
    """sidecar stdin/stdout JSON 协议的最小覆盖。"""

    def setUp(self):
        self.buffer = io.StringIO()
        self.original_stdout = sidecar._STDOUT
        sidecar._STDOUT = self.buffer
        self.original_session = sidecar._session
        sidecar._session = None

    def tearDown(self):
        sidecar._STDOUT = self.original_stdout
        sidecar._session = self.original_session
        sidecar.CONTROL.active = False
        sidecar.CONTROL.mode = ""
        sidecar.CONTROL.stop = False
        sidecar.CONTROL.pause = False

    def events(self):
        return [
            json.loads(line)
            for line in self.buffer.getvalue().splitlines()
            if line.strip()
        ]

    def test_emit_json_line_schema(self):
        sidecar._emit("log", level="info", source="测试", message="ok")

        event = self.events()[-1]
        self.assertEqual(event["v"], 1)
        self.assertEqual(event["type"], "log")
        self.assertIn("ts", event)
        self.assertEqual(event["message"], "ok")

    def test_validate_config_missing_fields(self):
        self.assertIsNone(sidecar._validate_config({}))

        event = self.events()[-1]
        self.assertEqual(event["type"], "error")
        self.assertEqual(event["code"], "CONFIG_INVALID")

    def test_validate_config_normalizes_range(self):
        config = sidecar._validate_config(
            {
                "username": "u",
                "password": "p",
                "mode": "time",
                "course_id": "295",
                "unit_index": 1,
                "duration": {"mode": "random", "min": 5, "max": 3},
            }
        )

        self.assertIsNotNone(config)
        self.assertEqual(config["duration"]["mode"], "random")
        self.assertEqual(config["duration"]["min"], 3)
        self.assertEqual(config["duration"]["max"], 5)

    def test_prepare_requires_credentials(self):
        sidecar._handle_prepare({})

        self.assertEqual(self.events()[-1]["code"], "CONFIG_INVALID")

    def test_units_requires_login(self):
        sidecar._handle_units({"course_id": "295"})

        self.assertEqual(self.events()[-1]["code"], "CONFIG_INVALID")


if __name__ == "__main__":
    unittest.main()
