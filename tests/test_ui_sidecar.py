import unittest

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


if __name__ == "__main__":
    unittest.main()
