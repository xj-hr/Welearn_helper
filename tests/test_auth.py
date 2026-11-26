import base64
import random
import unittest

from core.auth import LoginPolicy, WelearnSession
from core.errors import AuthError, NetworkError, PlatformChangedError
from core.http import HttpClient, LOGIN_URL, PRELOGIN_URL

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

    def test_invalid_json(self):
        session, _, _ = build_session(
            [
                FakeResponse(headers={"Location": LOCATION}),
                FakeResponse(payload=None),
            ]
        )
        with self.assertRaises(PlatformChangedError):
            session.login("u123", "p123")


if __name__ == "__main__":
    unittest.main()
