import io
import json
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
