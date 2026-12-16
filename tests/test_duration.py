import asyncio
import json
import unittest

from core import platform
from core.config import RangeParam, TaskConfig, TaskMode
from core.course import CourseMeta
from core.errors import AuthError, CancelledError, ConfigError, SecurityCheckError
from core.events import (
    LIFECYCLE_CANCELLED,
    LIFECYCLE_COMPLETED,
    LIFECYCLE_FAILED,
    LIFECYCLE_PAUSED,
    LIFECYCLE_PAUSING,
    LIFECYCLE_RUNNING,
    LIFECYCLE_STARTED,
    ChapterEvent,
    LifecycleEvent,
    ProgressEvent,
    SummaryEvent,
)
from core.http import HttpClient
from core.cancel import sleep_cancellable
from core.tasks.duration import (
    AJAX_URL,
    _pick_learning_time,
    simulate_chapter,
    run_duration,
)

from tests.fakes import EventCollector, FakeResponse, RecordingHttp

META = CourseMeta(cid="295", uid="1001", classid="2002")


def units_payload(count=1):
    return {
        "info": [
            {"unitname": "Unit %02d" % (index + 1), "name": "Unit %d" % (index + 1), "visible": "true"}
            for index in range(count)
        ]
    }


def chapters_payload(names):
    return {
        "info": [
            {
                "id": str(9000 + index),
                "location": name,
                "learntime": "00:00:00",
                "isvisible": "true",
                "iscomplete": "未完成",
            }
            for index, name in enumerate(names)
        ]
    }


def chapter_chapter(name="Unit 1 › Listening"):
    from core.course import Chapter

    return Chapter(
        id="9001",
        location=name,
        learntime="00:00:00",
        isvisible=True,
        iscomplete="未完成",
        raw={},
    )


async def fast_sleep(_seconds):
    return None


async def yielding_sleep(_seconds):
    await asyncio.sleep(0)


def make_config(
    unit_index=1, duration=1, chapter_ids=None, skip_completed=False
):
    return TaskConfig(
        username="u",
        password="p",
        mode=TaskMode.TIME,
        course_id="295",
        unit_index=unit_index,
        chapter_ids=list(chapter_ids or []),
        skip_completed=skip_completed,
        duration=RangeParam(mode="fixed", fixed=duration, minimum=1, maximum=1),
    )


def actions(http):
    return [call.get("data", {}).get("action") for call in http.raw.calls if "data" in call]


class SimulateChapterTest(unittest.TestCase):
    def setUp(self):
        self.events = EventCollector()

    def test_request_sequence(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        ok = asyncio.run(
            simulate_chapter(http, META, chapter_chapter(), 2, self.events, _cancel(), fast_sleep)
        )
        self.assertTrue(ok)
        self.assertEqual(
            actions(http),
            [
                "getscoinfo_v7",
                "keepsco_with_getticket_with_updatecmitime",
                "savescoinfo160928",
            ],
        )
        statuses = [event.status for event in self.events.events if isinstance(event, ChapterEvent)]
        self.assertEqual(statuses, ["running", "success"])
        self.assertIsInstance(
            [event for event in self.events.events if isinstance(event, ChapterEvent)][-1].duration_ms,
            int,
        )

    def test_request_url_and_headers(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        ok = asyncio.run(
            simulate_chapter(http, META, chapter_chapter(), 2, self.events, _cancel(), fast_sleep)
        )
        self.assertTrue(ok)
        self.assertEqual(len(http.raw.calls), 3)
        for call in http.raw.calls:
            self.assertEqual(call["method"], "POST")
            self.assertEqual(call["url"], platform.SCO_AJAX_URL)
            self.assertEqual(
                call["headers"], {"Referer": platform.STUDY_COURSE_REFERER}
            )

    def test_retry_when_data_invalid(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(text="学习数据不正确"),
                    FakeResponse(text=""),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        ok = asyncio.run(
            simulate_chapter(http, META, chapter_chapter(), 1, self.events, _cancel(), fast_sleep)
        )
        self.assertTrue(ok)
        self.assertEqual(
            actions(http),
            [
                "getscoinfo_v7",
                "startsco160928",
                "getscoinfo_v7",
                "keepsco_with_getticket_with_updatecmitime",
                "savescoinfo160928",
            ],
        )

    def test_double_invalid_returns_false(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(text="学习数据不正确"),
                    FakeResponse(text=""),
                    FakeResponse(text="学习数据不正确"),
                ]
            )
        )
        ok = asyncio.run(
            simulate_chapter(http, META, chapter_chapter(), 1, self.events, _cancel(), fast_sleep)
        )
        self.assertFalse(ok)
        self.assertEqual(len(http.raw.calls), 3)
        chapter_events = [event for event in self.events.events if isinstance(event, ChapterEvent)]
        self.assertEqual(chapter_events[-1].status, "failed")
        self.assertIn("学习数据不正确", chapter_events[-1].detail)

    def test_keepalive_every_sixty_seconds(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        asyncio.run(
            simulate_chapter(http, META, chapter_chapter(), 60, self.events, _cancel(), fast_sleep)
        )
        action_list = actions(http)
        self.assertEqual(
            action_list.count("keepsco_with_getticket_with_updatecmitime"), 2
        )
        self.assertEqual(action_list[-1], "savescoinfo160928")

    def test_cancel_during_loop(self):
        cancel = _cancel()
        counter = {"n": 0}

        async def cancelling_sleep(seconds):
            counter["n"] += 1
            if counter["n"] >= 3:
                cancel.cancel()

        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                ]
            )
        )
        with self.assertRaises(CancelledError):
            asyncio.run(
                simulate_chapter(
                    http, META, chapter_chapter(), 30, self.events, cancel, cancelling_sleep
                )
            )
        self.assertNotIn("savescoinfo160928", actions(http))


class RunDurationTest(unittest.TestCase):
    def setUp(self):
        self.events = EventCollector()

    def test_single_chapter_end_to_end(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["Unit 1 › A"])),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        summary = asyncio.run(
            run_duration(http, META, make_config(), self.events, sleep=fast_sleep)
        )

        self.assertEqual(summary.succeeded, 1)
        self.assertEqual(summary.failed, 0)
        kinds = _lifecycle_kinds(self.events)
        self.assertEqual(kinds[0], LIFECYCLE_STARTED)
        self.assertIn(LIFECYCLE_RUNNING, kinds)
        self.assertEqual(kinds[-1], LIFECYCLE_COMPLETED)

        progress = [event for event in self.events.events if isinstance(event, ProgressEvent)]
        self.assertEqual(progress[-1].done, 1)
        self.assertEqual(progress[-1].total, 1)

    def test_two_chapters_sequential(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A", "B"])),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        summary = asyncio.run(
            run_duration(
                http, META, make_config(), self.events, concurrency=1, sleep=fast_sleep
            )
        )
        self.assertEqual(summary.succeeded, 2)
        statuses = [
            event.status
            for event in self.events.events
            if isinstance(event, ChapterEvent) and event.status == "success"
        ]
        self.assertEqual(len(statuses), 2)

    def test_no_chapters_completes(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload([])),
                ]
            )
        )
        summary = asyncio.run(run_duration(http, META, make_config(), self.events))
        self.assertEqual(summary, SummaryEvent())
        self.assertEqual(_lifecycle_kinds(self.events)[-1], LIFECYCLE_COMPLETED)

    def test_unit_index_out_of_range(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload=units_payload(1))]))
        with self.assertRaises(ConfigError):
            asyncio.run(run_duration(http, META, make_config(unit_index=3), self.events))

    def test_cancel_before_chapter(self):
        cancel = _cancel()
        cancel.cancel()
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A"])),
                ]
            )
        )
        with self.assertRaises(CancelledError):
            asyncio.run(
                run_duration(
                    http, META, make_config(), self.events, cancel=cancel, sleep=fast_sleep
                )
            )
        self.assertIn(LIFECYCLE_CANCELLED, _lifecycle_kinds(self.events))
        summaries = [
            event for event in self.events.events if isinstance(event, SummaryEvent)
        ]
        self.assertTrue(summaries)
        self.assertEqual(summaries[-1].succeeded, 0)
        self.assertFalse(
            any(
                isinstance(event, ChapterEvent)
                for event in self.events.events
            ),
            "未开始的章节不应产生章节事件",
        )

    def test_skip_completed_chapters(self):
        chapters = chapters_payload(["A", "B"])
        chapters["info"][0]["iscomplete"] = "已完成"
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        summary = asyncio.run(
            run_duration(
                http,
                META,
                make_config(skip_completed=True),
                self.events,
                sleep=fast_sleep,
            )
        )
        self.assertEqual(summary.succeeded, 1)
        statuses = [
            event.status
            for event in self.events.events
            if isinstance(event, ChapterEvent)
        ]
        self.assertEqual(statuses, ["skipped", "running", "success"])

    def test_skips_invisible_chapters(self):
        chapters = chapters_payload(["A", "B"])
        chapters["info"][1]["isvisible"] = "false"
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        summary = asyncio.run(
            run_duration(
                http,
                META,
                make_config(),
                self.events,
                sleep=fast_sleep,
            )
        )
        self.assertEqual(summary.succeeded, 1)
        chapter_events = [
            event
            for event in self.events.events
            if isinstance(event, ChapterEvent)
        ]
        self.assertEqual(
            [event.status for event in chapter_events],
            ["skipped", "running", "success"],
        )
        self.assertEqual(chapter_events[0].detail, "未开放")
        self.assertEqual(chapter_events[0].name, "B")

    def test_chapter_ids_filter(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A", "B"])),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )
        summary = asyncio.run(
            run_duration(
                http,
                META,
                make_config(chapter_ids=["9001"]),
                self.events,
                sleep=fast_sleep,
            )
        )
        self.assertEqual(summary.succeeded, 1)
        progress = [event for event in self.events.events if isinstance(event, ProgressEvent)]
        self.assertEqual(progress[0].total, 1)

    def test_unknown_chapter_id_raises(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A"])),
                ]
            )
        )
        with self.assertRaises(ConfigError):
            asyncio.run(
                run_duration(
                    http,
                    META,
                    make_config(chapter_ids=["9999"]),
                    self.events,
                    sleep=fast_sleep,
                )
            )

    def test_security_check_stops_task(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A"])),
                    FakeResponse(text="<html>请输入验证码</html>"),
                ]
            )
        )
        with self.assertRaises(SecurityCheckError):
            asyncio.run(
                run_duration(http, META, make_config(), self.events, sleep=fast_sleep)
            )

        self.assertIn(LIFECYCLE_FAILED, _lifecycle_kinds(self.events))
        self.assertNotIn("savescoinfo160928", actions(http))

    def test_pause_emits_states_and_resumes(self):
        from core.cancel import PauseGate

        pause = PauseGate()
        pause.request_pause()
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A"])),
                    FakeResponse(payload={"comment": "{}"}),
                    FakeResponse(text=""),
                    FakeResponse(text=""),
                ]
            )
        )

        async def main():
            async def resume_later():
                await asyncio.sleep(0.01)
                pause.request_resume()

            asyncio.ensure_future(resume_later())
            return await run_duration(
                http, META, make_config(), self.events, pause=pause, sleep=yielding_sleep
            )

        summary = asyncio.run(main())
        self.assertEqual(summary.succeeded, 1)
        kinds = _lifecycle_kinds(self.events)
        self.assertIn(LIFECYCLE_PAUSING, kinds)
        self.assertIn(LIFECYCLE_PAUSED, kinds)
        self.assertGreaterEqual(kinds.count(LIFECYCLE_RUNNING), 2)

    def test_auth_error_during_reauth_is_not_swallowed(self):
        def reauth():
            raise AuthError("账号或密码错误")

        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(payload=units_payload(1)),
                    FakeResponse(payload=chapters_payload(["A"])),
                    FakeResponse(text='<form action="/idsvr/account/login"></form>'),
                ]
            ),
            reauth=reauth,
        )

        with self.assertRaises(AuthError):
            asyncio.run(
                run_duration(http, META, make_config(), self.events, sleep=fast_sleep)
            )

        self.assertEqual(actions(http), ["getscoinfo_v7"])
        kinds = _lifecycle_kinds(self.events)
        self.assertNotIn(LIFECYCLE_COMPLETED, kinds)
        self.assertNotIn(LIFECYCLE_FAILED, kinds)


class RandomDurationTest(unittest.TestCase):
    def test_random_sample_stays_in_range(self):
        import random

        param = RangeParam(mode="random", fixed=3, minimum=2, maximum=5)
        samples = [
            _pick_learning_time(param, random.Random(seed)) for seed in range(50)
        ]
        self.assertTrue(all(2 <= value <= 5 for value in samples))
        self.assertEqual(len(set(samples)) > 1, True)


class HttpThreadTest(unittest.TestCase):
    def test_requests_run_off_event_loop_thread(self):
        import threading

        class _ThreadHttp:
            def __init__(self):
                self.threads = []

            def post(self, url, **kwargs):
                self.threads.append(threading.current_thread())
                return FakeResponse(payload={"comment": "{}"})

        http = _ThreadHttp()
        asyncio.run(
            simulate_chapter(
                http,
                META,
                chapter_chapter(),
                1,
                EventCollector(),
                _cancel(),
                fast_sleep,
            )
        )

        self.assertTrue(http.threads)
        self.assertFalse(any(thread is threading.main_thread() for thread in http.threads))


class SleepCancellableTest(unittest.TestCase):
    def test_cancel_during_sleep_raises(self):
        cancel = _cancel()
        calls = {"count": 0}

        async def sleep(_seconds):
            calls["count"] += 1
            if calls["count"] == 2:
                cancel.cancel()

        with self.assertRaises(CancelledError):
            asyncio.run(sleep_cancellable(cancel, 1.0, sleep=sleep))

    def test_sleep_completes_without_cancel(self):
        cancel = _cancel()

        async def sleep(_seconds):
            return None

        asyncio.run(sleep_cancellable(cancel, 0.5, sleep=sleep))
        self.assertFalse(cancel.cancelled)


def _cancel():
    from core.cancel import CancelToken

    return CancelToken()


def _lifecycle_kinds(collector):
    return [
        event.kind for event in collector.events if isinstance(event, LifecycleEvent)
    ]


if __name__ == "__main__":
    unittest.main()
