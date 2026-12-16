import json
import random
import unittest

from core.config import RangeParam, TaskConfig, TaskMode
from core.errors import (
    AuthError,
    CancelledError,
    ConfigError,
    PlatformChangedError,
    SecurityCheckError,
)
from core.events import (
    LIFECYCLE_CANCELLED,
    LIFECYCLE_COMPLETED,
    LIFECYCLE_FAILED,
    LIFECYCLE_PAUSED,
    LIFECYCLE_PAUSING,
    LIFECYCLE_RUNNING,
    ChapterEvent,
    LifecycleEvent,
    LogEvent,
    ProgressEvent,
    SummaryEvent,
)
from core.http import HttpClient
from core.tasks.accuracy import AJAX_URL, run_accuracy

from tests.fakes import EventCollector, FakeResponse, RecordingHttp

META_TEXT = 'var x = {"uid":1001,"classid":"2002"};'


def chapter(scoid, location, visible="true", complete="未完成"):
    return {
        "id": scoid,
        "location": location,
        "learntime": "00:00:00",
        "isvisible": visible,
        "iscomplete": complete,
    }


def make_config(unit_index=1, accuracy=None, chapter_ids=None):
    return TaskConfig(
        username="u",
        password="p",
        mode=TaskMode.ACCURACY,
        course_id="295",
        unit_index=unit_index,
        chapter_ids=list(chapter_ids or []),
        accuracy=accuracy or RangeParam(mode="fixed", fixed=100),
    )


def base_responses(chapters, units=1, courses=None):
    return [
        FakeResponse(payload={"clist": courses or [{"cid": 295, "name": "课程", "per": 25}]}),
        FakeResponse(),
        FakeResponse(text=META_TEXT),
        FakeResponse(
            payload={
                "info": [
                    {"unitname": "Unit %02d" % (index + 1), "name": "Unit %d" % (index + 1), "visible": "true"}
                    for index in range(units)
                ]
            }
        ),
        FakeResponse(text="", payload={"info": chapters}),
    ]


def post_actions(http):
    return [
        call["data"]["action"]
        for call in http.raw.calls
        if call.get("method") == "POST"
    ]


class _CancelOnAction(RecordingHttp):
    """在指定 action 的响应返回后触发取消，模拟章节中途停止。"""

    def __init__(self, responses, cancel, action):
        super().__init__(responses)
        self.cancel = cancel
        self.action = action

    def post(self, url, **kwargs):
        response = super().post(url, **kwargs)
        if (kwargs.get("data") or {}).get("action") == self.action:
            self.cancel.cancel()
        return response


class AccuracyRunTest(unittest.TestCase):
    def setUp(self):
        self.events = EventCollector()

    def test_mixed_chapters(self):
        responses = base_responses(
            [
                chapter("9001", "Unit 1 › A"),
                chapter("9002", "Unit 1 › B", complete="已完成"),
                chapter("9003", "Unit 1 › C", visible="false"),
            ]
        )
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":0}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events)

        self.assertEqual(summary.succeeded, 1)
        self.assertEqual(summary.failed, 0)
        self.assertEqual(summary.way1_succeeded, 1)
        self.assertEqual(summary.way1_failed, 0)
        self.assertEqual(summary.way2_succeeded, 1)
        self.assertEqual(summary.way2_failed, 0)
        self.assertEqual(
            post_actions(http),
            ["startsco160928", "setscoinfo", "savescoinfo160928"],
        )

        chapter_events = [event for event in self.events.events if isinstance(event, ChapterEvent)]
        self.assertEqual(
            [event.status for event in chapter_events],
            ["running", "success", "success", "skipped"],
        )
        self.assertEqual(
            [event.chapter_id for event in chapter_events],
            ["9001", "9001", "9002", "9003"],
        )
        self.assertTrue(chapter_events[1].executed)
        self.assertFalse(chapter_events[2].executed)
        self.assertFalse(chapter_events[3].executed)
        progress = [event for event in self.events.events if isinstance(event, ProgressEvent)]
        self.assertEqual(progress[-1].done, 3)
        self.assertEqual(progress[-1].total, 0)
        self.assertEqual(
            [event.kind for event in self.events.events if isinstance(event, LifecycleEvent)][-1],
            LIFECYCLE_COMPLETED,
        )

    def test_submission_payload(self):
        responses = base_responses([chapter("9001", "A")])
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":0}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        run_accuracy(http, make_config(), self.events)

        calls = [call for call in http.raw.calls if call.get("method") == "POST"]
        self.assertEqual(calls[1]["data"]["data"], _expected_body("100"))
        self.assertEqual(calls[1]["data"]["isend"], "False")
        self.assertEqual(calls[2]["data"]["progress"], "100")
        self.assertEqual(calls[2]["data"]["crate"], "100")
        self.assertEqual(calls[2]["data"]["cstatus"], "completed")
        self.assertEqual(calls[2]["data"]["trycount"], "0")
        self.assertIn("classid=2002", calls[0]["headers"]["Referer"])
        self.assertIn("sco=9001", calls[0]["headers"]["Referer"])

    def test_random_accuracy_in_range(self):
        responses = base_responses([chapter("9001", "A"), chapter("9002", "B")])
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":0}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        config = make_config(
            accuracy=RangeParam(mode="random", fixed=50, minimum=95, maximum=100)
        )
        run_accuracy(http, config, self.events, rng=random.Random(3))

        crates = [
            json.loads(call["data"]["data"].split("[INTERACTIONINFO]")[0])["cmi"]["score"]["scaled"]
            for call in http.raw.calls
            if call.get("method") == "POST"
            and call["data"].get("action") == "setscoinfo"
        ]
        self.assertEqual(len(crates), 2)
        self.assertTrue(all(95 <= int(crate) <= 100 for crate in crates))
        self.assertGreater(len(set(crates)), 1)

    def test_way1_failure_marks_failed(self):
        responses = base_responses([chapter("9001", "A")])
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":1}'),
                FakeResponse(text='{"ret":0}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events)

        self.assertEqual(summary.succeeded, 0)
        self.assertEqual(summary.failed, 1)
        self.assertEqual(summary.errors, ["A"])
        self.assertEqual(summary.way1_failed, 1)
        self.assertEqual(summary.way2_succeeded, 1)
        chapter_events = [event for event in self.events.events if isinstance(event, ChapterEvent)]
        self.assertEqual(chapter_events[-1].status, "failed")
        self.assertIn("正确率:100%", chapter_events[-1].detail)
        self.assertIn("方式1:失败", chapter_events[-1].detail)
        self.assertIn("方式2:成功", chapter_events[-1].detail)

    def test_way2_failure_marks_failed(self):
        responses = base_responses([chapter("9001", "A")])
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":1}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events)

        self.assertEqual(summary.succeeded, 0)
        self.assertEqual(summary.failed, 1)
        self.assertEqual(summary.way1_succeeded, 1)
        self.assertEqual(summary.way2_failed, 1)
        chapter_events = [event for event in self.events.events if isinstance(event, ChapterEvent)]
        self.assertEqual(chapter_events[-1].status, "failed")
        self.assertIn("正确率:100%", chapter_events[-1].detail)
        self.assertIn("方式1:成功", chapter_events[-1].detail)
        self.assertIn("方式2:失败", chapter_events[-1].detail)

    def test_already_complete_and_invisible_do_not_submit(self):
        responses = base_responses(
            [
                chapter("9001", "A", complete="已完成"),
                chapter("9002", "B", visible="false"),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events)

        self.assertEqual(summary, SummaryEvent())
        self.assertEqual(post_actions(http), [])

    def test_chapter_ids_filter(self):
        responses = base_responses(
            [chapter("9001", "A"), chapter("9002", "B")]
        )
        responses.extend(
            [
                FakeResponse(text=""),
                FakeResponse(text='{"ret":0}'),
                FakeResponse(text='{"ret":0}'),
            ]
        )
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(
            http, make_config(chapter_ids=["9002"]), self.events
        )

        self.assertEqual(summary.succeeded, 1)
        submitted = [
            call["data"]["scoid"]
            for call in http.raw.calls
            if call.get("method") == "POST"
        ]
        self.assertEqual(submitted, ["9002", "9002", "9002"])

    def test_unknown_chapter_ids_warns(self):
        http = HttpClient(
            RecordingHttp(base_responses([chapter("9001", "A")]))
        )
        summary = run_accuracy(
            http, make_config(chapter_ids=["9999"]), self.events
        )

        self.assertEqual(summary, SummaryEvent())
        self.assertEqual(post_actions(http), [])
        logs = [event for event in self.events.events if isinstance(event, LogEvent)]
        self.assertTrue(any("指定章节均未找到" in event.message for event in logs))

    def test_pause_at_chapter_boundary(self):
        import threading
        import time

        from core.cancel import PauseGate

        pause = PauseGate()
        pause.request_pause()

        def resume_later():
            time.sleep(0.05)
            pause.request_resume()

        threading.Thread(target=resume_later, daemon=True).start()

        responses = base_responses([chapter("9001", "A")]) + [
            FakeResponse(text=""),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text='{"ret":0}'),
        ]
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events, pause=pause)

        self.assertEqual(summary.succeeded, 1)
        kinds = [
            event.kind
            for event in self.events.events
            if isinstance(event, LifecycleEvent)
        ]
        self.assertIn(LIFECYCLE_PAUSING, kinds)
        self.assertIn(LIFECYCLE_PAUSED, kinds)
        self.assertGreaterEqual(kinds.count(LIFECYCLE_RUNNING), 2)

    def test_interval_throttles_between_submissions(self):
        responses = base_responses(
            [chapter("9001", "A"), chapter("9002", "B")]
        ) + [
            FakeResponse(text=""),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text=""),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text='{"ret":0}'),
        ]
        sleeps = []
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(
            http, make_config(), self.events, interval=1.0, sleep=sleeps.append
        )

        self.assertEqual(summary.succeeded, 2)
        self.assertEqual(sleeps, [1.0, 1.0])

    def test_security_check_stops_task(self):
        responses = base_responses([chapter("9001", "A")]) + [
            FakeResponse(text="<html>请输入验证码</html>")
        ]
        http = HttpClient(RecordingHttp(responses))

        with self.assertRaises(SecurityCheckError):
            run_accuracy(http, make_config(), self.events)

        self.assertEqual(post_actions(http), ["startsco160928"])
        self.assertIn(
            "failed",
            [
                event.kind
                for event in self.events.events
                if isinstance(event, LifecycleEvent)
            ],
        )

    def test_unit_platform_error_is_skipped(self):
        responses = base_responses([])
        responses[-1] = FakeResponse(text="出错了")
        http = HttpClient(RecordingHttp(responses))
        summary = run_accuracy(http, make_config(), self.events)

        self.assertEqual(summary, SummaryEvent())
        self.assertEqual(
            [event.kind for event in self.events.events if isinstance(event, LifecycleEvent)][-1],
            LIFECYCLE_COMPLETED,
        )

    def test_empty_course_list(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload={"clist": []})]))
        with self.assertRaises(PlatformChangedError):
            run_accuracy(http, make_config(), self.events)

    def test_course_not_found(self):
        http = HttpClient(
            RecordingHttp(
                [FakeResponse(payload={"clist": [{"cid": 999, "name": "X", "per": 1}]})]
            )
        )
        with self.assertRaises(ConfigError):
            run_accuracy(http, make_config(), self.events)

    def test_unit_index_out_of_range(self):
        http = HttpClient(RecordingHttp(base_responses([])))
        with self.assertRaises(ConfigError):
            run_accuracy(http, make_config(unit_index=2), self.events)

    def test_cancel_between_submission_requests(self):
        from core.cancel import CancelToken

        cancel = CancelToken()
        responses = base_responses([chapter("9001", "A")]) + [
            FakeResponse(text=""),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text='{"ret":0}'),
        ]
        http = HttpClient(_CancelOnAction(responses, cancel, "startsco160928"))

        with self.assertRaises(CancelledError):
            run_accuracy(http, make_config(), self.events, cancel)

        self.assertEqual(post_actions(http), ["startsco160928"])
        summaries = [
            event for event in self.events.events if isinstance(event, SummaryEvent)
        ]
        self.assertTrue(summaries)
        self.assertEqual(summaries[-1].succeeded, 0)

    def test_cancel_before_first_chapter(self):
        from core.cancel import CancelToken

        cancel = CancelToken()
        cancel.cancel()
        http = HttpClient(RecordingHttp(base_responses([chapter("9001", "A")])))
        with self.assertRaises(CancelledError):
            run_accuracy(http, make_config(), self.events, cancel)

        self.assertIn(
            LIFECYCLE_CANCELLED,
            [event.kind for event in self.events.events if isinstance(event, LifecycleEvent)],
        )
        summaries = [
            event for event in self.events.events if isinstance(event, SummaryEvent)
        ]
        self.assertTrue(summaries)

    def test_auth_error_during_reauth_is_not_swallowed(self):
        responses = base_responses([chapter("9001", "A")]) + [
            FakeResponse(text='<form action="/idsvr/account/login"></form>')
        ]

        def reauth():
            raise AuthError("账号或密码错误")

        http = HttpClient(RecordingHttp(responses), reauth=reauth)
        with self.assertRaises(AuthError):
            run_accuracy(http, make_config(), self.events)

        self.assertEqual(post_actions(http), ["startsco160928"])
        kinds = [
            event.kind
            for event in self.events.events
            if isinstance(event, LifecycleEvent)
        ]
        self.assertNotIn(LIFECYCLE_COMPLETED, kinds)
        self.assertNotIn(LIFECYCLE_FAILED, kinds)

    def test_request_targets_and_meta_sequence(self):
        responses = base_responses([chapter("9001", "A")]) + [
            FakeResponse(text=""),
            FakeResponse(text='{"ret":0}'),
            FakeResponse(text='{"ret":0}'),
        ]
        http = HttpClient(RecordingHttp(responses))

        run_accuracy(http, make_config(), self.events)

        gets = [
            call["url"].split("sflep.com")[-1]
            for call in http.raw.calls
            if call["method"] == "GET"
        ]
        self.assertEqual(
            gets,
            [
                "/ajax/authCourse.aspx?action=gmc",
                "/2019/student/course_info.aspx?cid=295",
                "/student/course_info.aspx?cid=295",
                "/ajax/StudyStat.aspx",
                "/ajax/StudyStat.aspx",
            ],
        )
        for call in http.raw.calls:
            if call["method"] == "POST":
                self.assertTrue(
                    call["headers"]["Referer"].startswith(
                        "https://welearn.sflep.com/student/StudyCourse.aspx?"
                    )
                )


def _expected_body(crate):
    return (
        '{"cmi":{"completion_status":"completed","interactions":[],"launch_data":"",'
        '"progress_measure":"1","score":{"scaled":"' + crate + '","raw":"100"},'
        '"session_time":"0","success_status":"unknown","total_time":"0","mode":"normal"},'
        '"adl":{"data":[]},"cci":{"data":[],"service":{"dictionary":{"headword":"",'
        '"short_cuts":""},"new_words":[],"notes":[],"writing_marking":[],"record":'
        '{"files":[]},"play":{"offline_media_id":"9999"}},"retry_count":"0",'
        '"submit_time":""}}[INTERACTIONINFO]'
    )


if __name__ == "__main__":
    unittest.main()
