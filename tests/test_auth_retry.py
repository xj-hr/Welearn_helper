import random
import unittest

from core.auth import LoginPolicy, WelearnSession
from core.errors import AuthError, NetworkError, PlatformChangedError
from core.http import DEFAULT_TIMEOUT_SECONDS, HttpClient

from tests.fakes import EventCollector, FakeResponse, RecordingHttp

LOCATION = "a&b&c&d&code_challenge=CHALLENGE&f&state=STATE"


def build(responses, policy=None):
    http = HttpClient(RecordingHttp(responses))
    events = EventCollector()
    delays = []
    session = WelearnSession(
        http,
        events,
        policy or LoginPolicy(),
        sleep=delays.append,
        rng=random.Random(7),
    )
    return session, http, delays, events


class LoginRetryTest(unittest.TestCase):
    def test_network_error_retries_then_succeeds(self):
        session, http, delays, events = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                RuntimeError("i/o timeout"),
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                FakeResponse(status_code=200),
            ],
            LoginPolicy(attempts=3, base_delay=2.0, max_delay=10.0, jitter_ratio=0.0),
        )
        session.login("u", "p")

        self.assertEqual(len(http.raw.calls), 5)
        self.assertEqual(delays, [2.0])
        warnings = [event for event in events.events if event.level == "warning"]
        self.assertTrue(warnings)
        self.assertIn("重试", warnings[0].message)

    def test_retries_exhausted(self):
        session, http, delays, _ = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                RuntimeError("timeout-1"),
                FakeResponse(headers={"Location": LOCATION}),
                RuntimeError("timeout-2"),
                FakeResponse(headers={"Location": LOCATION}),
                RuntimeError("timeout-3"),
            ],
            LoginPolicy(attempts=3, base_delay=2.0, max_delay=10.0, jitter_ratio=0.0),
        )
        with self.assertRaises(NetworkError):
            session.login("u", "p")

        self.assertEqual(len(http.raw.calls), 6)
        self.assertEqual(delays, [2.0, 4.0])

    def test_auth_error_is_not_retried(self):
        session, http, delays, _ = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 1}),
            ],
            LoginPolicy(attempts=3),
        )
        with self.assertRaises(AuthError):
            session.login("u", "wrong")

        self.assertEqual(len(http.raw.calls), 2)
        self.assertEqual(delays, [])

    def test_code_minus_one_backoff_then_success(self):
        session, http, delays, events = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": -1}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                FakeResponse(status_code=200),
            ],
            LoginPolicy(code_retry_limit=3, code_base_delay=1.0, jitter_ratio=0.0),
        )
        session.login("u", "p")

        self.assertEqual(delays, [1.0])
        self.assertEqual(len(http.raw.calls), 4)
        warnings = [event for event in events.events if event.level == "warning"]
        self.assertTrue(any("返回 -1" in event.message for event in warnings))

    def test_code_minus_one_with_message_fails_fast(self):
        session, http, delays, _ = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": -1, "msg": "请求参数无效"}),
            ],
            LoginPolicy(code_retry_limit=5),
        )
        with self.assertRaises(PlatformChangedError):
            session.login("u", "p")

        self.assertEqual(len(http.raw.calls), 2)
        self.assertEqual(delays, [])

    def test_extra_check_requires_manual_action(self):
        session, http, delays, _ = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": -1, "extraCheck": {"type": "captcha"}}),
            ]
        )
        with self.assertRaises(PlatformChangedError):
            session.login("u", "p")

        self.assertEqual(len(http.raw.calls), 2)
        self.assertEqual(delays, [])

    def test_code_minus_one_limit(self):
        session, http, delays, _ = build(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": -1}),
                FakeResponse(payload={"code": -1}),
                FakeResponse(payload={"code": -1}),
            ],
            LoginPolicy(code_retry_limit=2, code_base_delay=1.0, jitter_ratio=0.0),
        )
        with self.assertRaises(NetworkError):
            session.login("u", "p")

        self.assertEqual(delays, [1.0, 2.0])
        self.assertEqual(len(http.raw.calls), 4)


class TimeoutAndJitterTest(unittest.TestCase):
    def test_default_timeout_is_sent_with_request(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload={})]))
        http.get("https://example.test/")
        self.assertEqual(
            http.raw.calls[0]["timeout"], DEFAULT_TIMEOUT_SECONDS
        )

    def test_custom_timeout(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload={})]), timeout=7.5)
        http.get("https://example.test/")
        self.assertEqual(http.raw.calls[0]["timeout"], 7.5)

    def test_jitter_bounds(self):
        policy = LoginPolicy(base_delay=2.0, max_delay=10.0, jitter_ratio=0.3)
        rng = random.Random(1)
        for _ in range(50):
            delay = policy.retry_delay(1, rng)
            self.assertGreaterEqual(delay, 1.4)
            self.assertLessEqual(delay, 2.6)

    def test_zero_jitter_is_deterministic(self):
        policy = LoginPolicy(base_delay=2.0, jitter_ratio=0.0)
        self.assertEqual(policy.retry_delay(1, random.Random(1)), 2.0)
        self.assertEqual(policy.retry_delay(2, random.Random(1)), 4.0)
        self.assertEqual(policy.retry_delay(10, random.Random(1)), 10.0)


if __name__ == "__main__":
    unittest.main()
