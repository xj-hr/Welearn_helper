import unittest

from core.errors import NetworkError
from core.http import HttpClient

from tests.fakes import FakeResponse, RecordingHttp


class HttpClientRetryTest(unittest.TestCase):
    def test_retries_get_then_succeeds(self):
        raw = RecordingHttp([RuntimeError("boom"), FakeResponse(text="ok")])
        http = HttpClient(raw, retry_attempts=1, retry_delay=0)

        self.assertEqual(http.get("https://x").text, "ok")
        self.assertEqual(len(raw.calls), 2)

    def test_retries_post_then_succeeds(self):
        raw = RecordingHttp([RuntimeError("boom"), FakeResponse(text="ok")])
        http = HttpClient(raw, retry_attempts=1, retry_delay=0)

        self.assertEqual(http.post("https://x", data={"a": "b"}).text, "ok")
        self.assertEqual(len(raw.calls), 2)

    def test_no_retry_by_default(self):
        raw = RecordingHttp([RuntimeError("boom")])
        http = HttpClient(raw)

        with self.assertRaises(NetworkError):
            http.get("https://x")
        self.assertEqual(len(raw.calls), 1)

    def test_raises_after_exhausting_retries(self):
        raw = RecordingHttp([RuntimeError("a"), RuntimeError("b")])
        http = HttpClient(raw, retry_attempts=1, retry_delay=0)

        with self.assertRaises(NetworkError):
            http.get("https://x")
        self.assertEqual(len(raw.calls), 2)


if __name__ == "__main__":
    unittest.main()
