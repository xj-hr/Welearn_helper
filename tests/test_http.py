import unittest

from core.errors import NetworkError
from core.http import (
    BUSINESS_TIMEOUT_SECONDS,
    LOGIN_TIMEOUT_SECONDS,
    HttpClient,
    _detect_timeout_keyword,
)

from tests.fakes import FakeResponse, RecordingHttp

LOGIN_PAGE = '<html><form action="/idsvr/account/login"></form></html>'


class _TimeoutSecondsSession:
    """模拟 tls_client 1.0.1：execute_request 只接受 timeout_seconds。"""

    def __init__(self):
        self.kwargs = None

    def execute_request(self, method, url, timeout_seconds=None):
        return None

    def get(self, url, **kwargs):
        self.kwargs = kwargs
        return FakeResponse(text="ok")


class _TimeoutSession:
    """模拟只接受 timeout 的会话。"""

    def __init__(self):
        self.kwargs = None

    def execute_request(self, method, url, timeout=None):
        return None

    def get(self, url, **kwargs):
        self.kwargs = kwargs
        return FakeResponse(text="ok")


class TimeoutKeywordTest(unittest.TestCase):
    def test_uses_timeout_seconds_for_tls_client_1(self):
        raw = _TimeoutSecondsSession()
        http = HttpClient(raw, timeout=10)

        http.get("https://x")

        self.assertEqual(raw.kwargs, {"timeout_seconds": 10})

    def test_uses_timeout_for_legacy_session(self):
        raw = _TimeoutSession()
        http = HttpClient(raw, timeout=10)

        http.get("https://x")

        self.assertEqual(raw.kwargs, {"timeout": 10})

    def test_signature_failure_falls_back_to_timeout_keyword(self):
        class _BadSignatureSession:
            execute_request = dict

        self.assertEqual(_detect_timeout_keyword(_BadSignatureSession()), "timeout")

    def test_timeout_seconds_branch_removes_legacy_timeout(self):
        raw = _TimeoutSecondsSession()
        http = HttpClient(raw, timeout=10)

        http.get("https://x", timeout=99)

        self.assertEqual(raw.kwargs, {"timeout_seconds": 10})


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

    def test_preserves_target_url(self):
        raw = RecordingHttp([FakeResponse(text="ok")])
        http = HttpClient(raw, timeout=10)

        http.get("https://target")

        self.assertEqual(raw.calls[0]["url"], "https://target")

    def test_get_retries_transient_status_then_succeeds(self):
        raw = RecordingHttp(
            [
                FakeResponse(status_code=503, text="<html>503</html>"),
                FakeResponse(status_code=200, text="ok"),
            ]
        )
        http = HttpClient(raw, retry_attempts=1, retry_delay=0)

        response = http.get("https://x")

        self.assertEqual(response.text, "ok")
        self.assertEqual(len(raw.calls), 2)

    def test_get_retries_429_then_exhausts(self):
        raw = RecordingHttp(
            [
                FakeResponse(status_code=429, text="<html>429</html>"),
                FakeResponse(status_code=429, text="<html>429</html>"),
            ]
        )
        http = HttpClient(raw, retry_attempts=1, retry_delay=0)

        with self.assertRaises(NetworkError):
            http.get("https://x")
        self.assertEqual(len(raw.calls), 2)

    def test_post_does_not_retry_http_status(self):
        raw = RecordingHttp(
            [
                FakeResponse(status_code=503, text="<html>503</html>"),
                FakeResponse(status_code=200, text="ok"),
            ]
        )
        http = HttpClient(raw, retry_attempts=2, retry_delay=0)

        response = http.post("https://x", data={"a": "b"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(len(raw.calls), 1)


class SessionRecoveryTest(unittest.TestCase):
    def test_reauth_on_login_page_then_retry(self):
        expired = RecordingHttp([FakeResponse(text=LOGIN_PAGE)])
        renewed = RecordingHttp([FakeResponse(text='{"clist": []}')])
        calls = {"reauth": 0}

        def reauth():
            calls["reauth"] += 1
            return renewed

        http = HttpClient(expired, reauth=reauth)
        response = http.get("https://welearn.sflep.com/ajax/authCourse.aspx")

        self.assertIn("clist", response.text)
        self.assertEqual(calls["reauth"], 1)
        self.assertIs(http.raw, renewed)
        self.assertEqual(len(renewed.calls), 1)

    def test_reauth_is_bounded(self):
        first = RecordingHttp([FakeResponse(text=LOGIN_PAGE)])
        second = RecordingHttp([FakeResponse(text=LOGIN_PAGE)])
        calls = {"reauth": 0}

        def reauth():
            calls["reauth"] += 1
            return second

        http = HttpClient(first, reauth=reauth)
        response = http.get("https://welearn.sflep.com/ajax/StudyStat.aspx")

        self.assertIn("idsvr/account/login", response.text)
        self.assertEqual(calls["reauth"], 1)
        self.assertEqual(http.reauth_remaining, 0)

    def test_login_redirect_triggers_reauth(self):
        first = RecordingHttp(
            [
                FakeResponse(
                    status_code=302,
                    headers={"Location": "https://sso.sflep.com/idsvr/account/login"},
                )
            ]
        )
        second = RecordingHttp([FakeResponse(text='{"ret":0}')])

        http = HttpClient(first, reauth=lambda: second)
        response = http.get("https://welearn.sflep.com/Ajax/SCO.aspx")

        self.assertEqual(response.text, '{"ret":0}')

    def test_timeout_constants(self):
        self.assertEqual(LOGIN_TIMEOUT_SECONDS, 15.0)
        self.assertEqual(BUSINESS_TIMEOUT_SECONDS, 10.0)
        http = HttpClient(RecordingHttp([FakeResponse(text="ok")]), timeout=7.5)
        http.get("https://x")
        self.assertEqual(http.raw.calls[0]["timeout"], 7.5)

if __name__ == "__main__":
    unittest.main()
