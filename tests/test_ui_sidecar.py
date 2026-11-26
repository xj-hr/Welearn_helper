import io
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

        self.assertEqual(raw.calls[0][2]["timeout"], 7.5)
        self.assertEqual(raw.calls[1][2]["timeout"], 7.5)
        self.assertEqual(wrapper.headers["X-Test"], "1")

    def test_keeps_explicit_timeout(self):
        raw = _FakeSession()
        wrapper = _TimeoutSession(raw, timeout=7.5)

        wrapper.get("https://example.com", timeout=1)

        self.assertEqual(raw.calls[0][2]["timeout"], 1)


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


if __name__ == "__main__":
    unittest.main()
