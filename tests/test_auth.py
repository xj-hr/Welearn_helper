import base64
import random
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest import mock

from core.auth import LoginPolicy, WelearnSession
from core.errors import AuthError, NetworkError, PlatformChangedError
from core.http import HttpClient, LOGIN_URL, PRELOGIN_URL, generate_cipher_text

from tests.fakes import EventCollector, FakeResponse, RecordingHttp

LOCATION = "a&b&c&d&code_challenge=CHALLENGE&f&state=STATE"


def build_session(responses, policy=None):
    http = HttpClient(RecordingHttp(responses))
    events = EventCollector()
    session = WelearnSession(
        http,
        events,
        policy,
        sleep=lambda _seconds: None,
        rng=random.Random(0),
    )
    return session, http, events


class ClockSkewTest(unittest.TestCase):
    def test_server_clock_skew_detects_offset(self):
        server = datetime.now(timezone.utc) - timedelta(seconds=600)
        response = FakeResponse(
            headers={"Date": format_datetime(server, usegmt=True)}
        )
        skew = WelearnSession._server_clock_skew(response)
        self.assertGreaterEqual(skew, 590)
        self.assertLessEqual(skew, 610)

    def test_clock_skew_hint_mentions_minutes(self):
        session, _, _ = build_session([])
        session._clock_skew_seconds = 600
        self.assertIn("快 10 分钟", session._clock_skew_hint())


class LoginTest(unittest.TestCase):
    def test_success_sequence(self):
        session, http, events = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")

        calls = http.raw.calls
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[0]["method"], "GET")
        self.assertEqual(calls[0]["url"], PRELOGIN_URL)
        self.assertEqual(calls[1]["method"], "POST")
        self.assertEqual(calls[1]["url"], LOGIN_URL)

        form = calls[1]["data"]
        self.assertEqual(form["account"], "u123")
        self.assertTrue(form["rturl"].endswith("code_challenge_method=S256&state=STATE"
                                               "&x-client-SKU=ID_NET472&x-client-ver=6.32.1.0"))
        self.assertIn("code_challenge=CHALLENGE", form["rturl"])
        encoded = base64.b64decode(form["pwd"]).decode("utf-8")
        self.assertTrue(encoded.startswith(form["ts"] + "*"))
        self.assertEqual(calls[2]["url"], "https://sso.sflep.com/idsvr/next")

        messages = [event.message for event in events.events]
        self.assertIn("登录成功", messages)

    def test_wrong_password(self):
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 1}),
            ]
        )
        with self.assertRaises(AuthError):
            session.login("u123", "bad")
        self.assertEqual(len(http.raw.calls), 2)

    def test_retry_when_code_minus_one(self):
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": -1}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")
        self.assertEqual(len(http.raw.calls), 4)
        self.assertEqual(http.raw.calls[2]["url"], LOGIN_URL)

    def test_follow_redirects(self):
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": "/n1"}),
                FakeResponse(status_code=302, headers={"Location": "https://x/final"}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")
        self.assertEqual(http.raw.calls[-1]["url"], "https://x/final")

    def test_follows_relative_redirect(self):
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": "/n1"}),
                FakeResponse(status_code=302, headers={"Location": "/final"}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")
        self.assertEqual(http.raw.calls[-1]["url"], "https://sso.sflep.com/final")

    def test_absolute_callback_url(self):
        target = "https://sso.sflep.com/idsvr/next"
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": target}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")
        self.assertEqual(http.raw.calls[-1]["url"], target)

    def test_network_error(self):
        session, http, _ = build_session(
            [RuntimeError("boom")], LoginPolicy(attempts=1)
        )
        with self.assertRaises(NetworkError):
            session.login("u123", "p123")
        self.assertEqual(len(http.raw.calls), 1)

    def test_missing_location(self):
        session, _, _ = build_session([FakeResponse(headers={})])
        with self.assertRaises(PlatformChangedError):
            session.login("u123", "p123")

    def test_prelogin_param_order_independent(self):
        location = (
            "https://sso.sflep.com/idsvr/connect/authorize?client_id=welearn_web"
            "&state=STATE&code_challenge=CHALLENGE&x=1"
        )
        session, http, _ = build_session(
            [
                FakeResponse(headers={"Location": location}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                FakeResponse(status_code=200),
            ]
        )
        session.login("u123", "p123")

        form = http.raw.calls[1]["data"]
        self.assertIn("code_challenge=CHALLENGE", form["rturl"])
        self.assertIn("state=STATE", form["rturl"])

    def test_prelogin_missing_params(self):
        location = (
            "https://sso.sflep.com/idsvr/connect/authorize"
            "?client_id=welearn_web&code_challenge=CHALLENGE"
        )
        session, http, _ = build_session([FakeResponse(headers={"Location": location})])
        with self.assertRaises(PlatformChangedError):
            session.login("u123", "p123")
        self.assertEqual(len(http.raw.calls), 1)

    def test_prelogin_callback_means_already_logged_in(self):
        session, http, events = build_session(
            [
                FakeResponse(
                    headers={
                        "Location": "http://welearn.sflep.com/user/loginredirect.aspx"
                    }
                )
            ]
        )

        session.login("u123", "p123")

        self.assertEqual(len(http.raw.calls), 1)
        self.assertEqual(http.raw.calls[0]["url"], PRELOGIN_URL)
        messages = [event.message for event in events.events]
        self.assertIn("登录成功（会话已存在）", messages)

    def test_retry_after_callback_timeout_uses_existing_session(self):
        session, http, events = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload={"code": 0, "data": "/next"}),
                TimeoutError("callback timeout"),
                FakeResponse(
                    headers={
                        "Location": "https://welearn.sflep.com/user/loginredirect.aspx"
                    }
                ),
            ]
        )

        session.login("u123", "p123")

        calls = http.raw.calls
        self.assertEqual(len(calls), 4)
        self.assertEqual([call["method"] for call in calls].count("POST"), 1)
        messages = [event.message for event in events.events]
        self.assertTrue(any("网络异常" in message for message in messages))
        self.assertIn("登录成功（会话已存在）", messages)

    def test_invalid_json(self):
        session, _, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload=None),
            ]
        )
        with self.assertRaises(PlatformChangedError):
            session.login("u123", "p123")


class CipherTextTest(unittest.TestCase):
    """服务端要求 ts 末两位等于密码字节的异或校验余数。"""

    def assert_aligned(self, t0, password="s3cret!"):
        with mock.patch("core.http.time.time", return_value=t0 / 1000.0):
            encoded, timestamp = generate_cipher_text(password)
        raw = base64.b64decode(encoded).decode("utf-8")
        prefix, hex_text = raw.split("*")
        self.assertEqual(int(prefix), timestamp)
        self.assertEqual(hex_text, password.encode("utf-8").hex())

        value = (timestamp >> 16) & 0xFF
        for byte in bytes.fromhex(hex_text):
            value ^= byte
        self.assertEqual(timestamp % 100, value % 100)
        self.assertTrue(abs(timestamp - t0) < 100)

    def test_timestamp_alignment(self):
        for t0 in (1795675344634, 1795675344600, 1795675344699):
            self.assert_aligned(t0)


if __name__ == "__main__":
    unittest.main()
