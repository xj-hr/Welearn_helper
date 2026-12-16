import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.qt_support import HAS_QT, ensure_app, flush_deferred_deletes

if HAS_QT:
    from PySide6.QtCore import QEventLoop, QTimer

    from app.core.contract import RangeParam, TaskConfig, TaskMode, TaskState
    from app.core.core_runner import CoreRunner

    from tests.fakes import FakeResponse, RecordingHttp

LOCATION = "a&b&c&d&code_challenge=CH&f&state=ST"


class _ClosableSession:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


async def fast_sleep(_seconds):
    return None


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class CoreRunnerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def setUp(self):
        self.runner = None
        self.session = None
        self.tmp = tempfile.TemporaryDirectory()
        self.history_path = Path(self.tmp.name) / "history.json"
        self.finished = []
        self.courses = []
        self.units = []
        self.chapters = []
        self.chapter_lists = []
        self.summaries = []
        self.states = []
        self.prep_errors = []
        self.owned_prep_errors = []
        self.units_errors = []
        self.chapters_errors = []
        self.logs = []
        self.stages = []
        self.owned_courses = []

    def tearDown(self):
        if self.runner is not None:
            self.runner.shutdown()
            self.runner.deleteLater()
        self.app.processEvents()
        flush_deferred_deletes()
        self.tmp.cleanup()

    def _pump(self, ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def _wait(self, predicate, timeout_ms: int = 8000) -> bool:
        import time

        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            self.app.processEvents()
            if predicate():
                return True
            self._pump(50)
        return predicate()

    def _make_runner(self, responses):
        session = RecordingHttp(responses)
        self.session = session
        runner = CoreRunner(
            session_factory=lambda: session,
            sleep=fast_sleep,
            history_path=self.history_path,
        )
        runner.courses_ready.connect(self.courses.append)
        runner.courses_ready_owned.connect(
            lambda username, items: self.owned_courses.append((username, items))
        )
        runner.units_ready.connect(self.units.append)
        runner.chapters_ready.connect(self.chapter_lists.append)
        runner.prep_failed.connect(lambda code, message: self.prep_errors.append((code, message)))
        runner.prep_failed_owned.connect(
            lambda username, code, message: self.owned_prep_errors.append(
                (username, code, message)
            )
        )
        runner.units_failed.connect(
            lambda code, message: self.units_errors.append((code, message))
        )
        runner.chapters_failed.connect(
            lambda code, message: self.chapters_errors.append((code, message))
        )
        runner.prep_stage.connect(self.stages.append)
        runner.chapter_updated.connect(self.chapters.append)
        runner.summary_ready.connect(self.summaries.append)
        runner.state_changed.connect(self.states.append)
        runner.finished.connect(self.finished.append)
        runner.log_emitted.connect(
            lambda level, source, message: self.logs.append((level, source, message))
        )
        self.runner = runner
        return runner

    @staticmethod
    def _login_responses():
        return [
            FakeResponse(headers={"Location": LOCATION}),
            FakeResponse(payload={"code": 0, "data": "/next"}),
            FakeResponse(status_code=200),
        ]

    def test_prep_stage_sequence(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": []}),
        ]
        runner = self._make_runner(responses)

        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))
        self.assertIn("正在登录…", self.stages)
        self.assertIn("正在获取课程…", self.stages)
        self.assertIn("正在解析课程…", self.stages)
        self.assertEqual(self.owned_courses[0][0], "u")
        self.assertEqual(self.owned_courses[0][1], [])

    def test_units_failure_emits_units_signal(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(payload={"info": "bad"}),
        ]
        runner = self._make_runner(responses)
        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))

        runner.request_units("295")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 2))

        self.assertEqual(self.prep_errors, [])
        self.assertEqual(
            self.units_errors,
            [("PLATFORM_CHANGED", "单元列表响应缺少 info")],
        )

    def test_chapters_failure_emits_chapters_signal(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(
                payload={
                    "info": [
                        {"unitname": "Unit 01", "name": "U1", "visible": "true"}
                    ]
                }
            ),
            FakeResponse(payload={"info": "bad"}),
        ]
        runner = self._make_runner(responses)
        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))

        runner.request_chapters("295", 1)
        self.assertTrue(self._wait(lambda: len(self.finished) >= 2))

        self.assertEqual(self.prep_errors, [])
        self.assertEqual(
            self.chapters_errors,
            [("PLATFORM_CHANGED", "章节列表响应缺少 info")],
        )

    def test_courses_failure_keeps_prep_failed_and_owner(self):
        responses = (
            self._login_responses()
            + [FakeResponse(payload={})]
            + self._login_responses()
            + [FakeResponse(payload={})]
        )
        runner = self._make_runner(responses)
        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))

        self.assertEqual(self.courses, [])
        self.assertEqual(self.prep_errors[-1][0], "PLATFORM_CHANGED")
        self.assertEqual(self.owned_prep_errors[-1][0], "u")
        self.assertEqual(self.owned_prep_errors[-1][1], "PLATFORM_CHANGED")
        self.assertEqual(self.units_errors, [])
        self.assertEqual(self.chapters_errors, [])

    def test_prepare_units_and_time_task(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(payload={"info": [{"unitname": "Unit 01", "name": "U1", "visible": "true"}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(payload={"info": [{"unitname": "Unit 01", "name": "U1", "visible": "true"}]}),
            FakeResponse(
                payload={
                    "info": [
                        {
                            "id": "9001",
                            "location": "Unit 1 › A",
                            "learntime": "00:00:00",
                            "isvisible": "true",
                            "iscomplete": "未完成",
                        }
                    ]
                }
            ),
            FakeResponse(payload={"comment": "{}"}),
            FakeResponse(text=""),
            FakeResponse(text=""),
        ]
        runner = self._make_runner(responses)

        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))
        self.assertEqual(self.courses[0][0]["id"], "295")

        runner.request_units("295")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 2))
        self.assertEqual(self.units[0][0]["index"], 1)

        config = TaskConfig(
            username="u",
            password="p",
            mode=TaskMode.TIME,
            course_id="295",
            unit_index=1,
            duration=RangeParam(fixed=1),
        )
        runner.start_task(config)
        self.assertTrue(
            self._wait(
                lambda: len(self.finished) >= 3
                and any(state is TaskState.COMPLETED for state in self.states)
            )
        )
        self.assertEqual(self.states[-1], TaskState.COMPLETED)
        self.assertEqual(self.chapters[-1].status, "success")
        self.assertEqual(self.summaries[-1].succeeded, 1)

        from core.history import HistoryStore

        record = HistoryStore(self.history_path).get("u", "295", 1, "time")
        self.assertIsNotNone(record)
        self.assertEqual(record.executed_ids, ["9001"])
        self.assertEqual(record.succeeded, 1)
        self.assertEqual(record.failed, 0)

    def test_accuracy_completed_chapter_maps_to_skipped(self):
        from app.core.contract import ChapterRecord
        from app.core.core_runner import _RunnerWorker
        from core.events import CHAPTER_SUCCESS, ChapterEvent

        runner = CoreRunner(history_path=self.history_path)
        self.runner = runner
        updated = []
        runner.chapter_updated.connect(updated.append)
        worker = _RunnerWorker(runner, "accuracy")

        worker._event_sink(
            ChapterEvent(
                name="Unit 1 › A",
                status=CHAPTER_SUCCESS,
                detail="已完成",
                chapter_id="9001",
                executed=False,
            )
        )

        self.assertIsInstance(updated[-1], ChapterRecord)
        self.assertEqual(updated[-1].status, "skipped")
        self.assertEqual(updated[-1].detail, "已完成")
        self.assertEqual(updated[-1].chapter_id, "9001")

    def test_tagged_prep_responses_carry_request_id_and_course(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(
                payload={
                    "info": [
                        {"unitname": "Unit 01", "name": "U1", "visible": "true"}
                    ]
                }
            ),
        ]
        runner = self._make_runner(responses)
        courses_tagged = []
        units_tagged = []
        runner.courses_ready_tagged.connect(
            lambda rid, username, items: courses_tagged.append((rid, username, items))
        )
        runner.units_ready_tagged.connect(
            lambda rid, course_id, items: units_tagged.append((rid, course_id, items))
        )

        runner.prepare("u", "p", request_id=11)
        self.assertTrue(self._wait(lambda: len(courses_tagged) >= 1))
        runner.request_units("295", request_id=22)
        self.assertTrue(self._wait(lambda: len(units_tagged) >= 1))

        self.assertEqual(courses_tagged[-1][0], 11)
        self.assertEqual(courses_tagged[-1][1], "u")
        self.assertEqual(units_tagged[-1][0], 22)
        self.assertEqual(units_tagged[-1][1], "295")
        self.assertEqual(units_tagged[-1][2][0]["index"], 1)

    def test_history_saved_before_finished_signal(self):
        runner = CoreRunner(history_path=self.history_path)
        self.runner = runner
        events = []
        saved = []

        class Worker:
            mode = "time"
            config = TaskConfig(
                username="u",
                password="p",
                mode=TaskMode.TIME,
                course_id="295",
                unit_index=1,
            )

        runner._worker = Worker()
        runner._executed_ids = ["9001"]
        runner._executed_succeeded = 1
        runner._executed_failed = 0
        runner._history.remember_result = lambda *args: (
            saved.append(args),
            events.append("history"),
        )
        runner.finished.connect(lambda code: events.append("finished"))

        runner._on_done(runner._worker, 0)
        self.app.processEvents()

        self.assertEqual(events, ["history", "finished"])
        self.assertEqual(saved[0][4], ["9001"])
        self.assertEqual(saved[0][5], 1)

    def test_request_chapters(self):
        responses = self._login_responses() + [
            FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]}),
            FakeResponse(),
            FakeResponse(text='{"uid":1001,"classid":"2002"}'),
            FakeResponse(payload={"info": [{"unitname": "Unit 01", "name": "U1", "visible": "true"}]}),
            FakeResponse(
                payload={
                    "info": [
                        {
                            "id": "9001",
                            "location": "Unit 1 › A",
                            "learntime": "00:00:00",
                            "isvisible": "true",
                            "iscomplete": "未完成",
                        },
                        {
                            "id": "9002",
                            "location": "Unit 1 › B",
                            "learntime": "00:00:00",
                            "isvisible": "true",
                            "iscomplete": "已完成",
                        },
                    ]
                }
            ),
        ]
        runner = self._make_runner(responses)

        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))

        runner.request_chapters("295", 1)
        self.assertTrue(self._wait(lambda: len(self.finished) >= 2))

        payload = self.chapter_lists[-1]
        self.assertEqual(payload["course_id"], "295")
        self.assertEqual(payload["unit_index"], 1)
        self.assertEqual([item["id"] for item in payload["items"]], ["9001", "9002"])
        self.assertFalse(payload["items"][0]["completed"])
        self.assertTrue(payload["items"][1]["completed"])

    def test_busy_query_is_queued_and_replayed(self):
        runner = self._make_runner([])
        runner._username = "u"
        runner._password = "p"

        with patch.object(runner, "_busy", return_value=True):
            runner.request_chapters("295", 1)

        self.assertEqual(runner._pending_query[0], "chapters")
        self.assertEqual(runner._pending_query[1].unit_index, 1)

        worker = object()
        runner._worker = worker
        started = []
        with patch.object(
            runner,
            "_start_worker",
            side_effect=lambda mode, config=None: started.append((mode, config)),
        ):
            runner._on_done(worker, 0)

        self.assertEqual(started[0][0], "chapters")
        self.assertIsNone(runner._pending_query)

    def test_prepare_auth_failure(self):
        responses = [
            FakeResponse(headers={"Location": LOCATION}),
            FakeResponse(payload={"code": 1}),
        ]
        runner = self._make_runner(responses)
        runner.prepare("u", "bad")

        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))
        self.assertEqual(self.prep_errors[-1][0], "LOGIN_FAILED")
        self.assertEqual(self.finished[-1], 3)

    def test_relogin_when_session_expired(self):
        responses = (
            self._login_responses()
            + [FakeResponse(text='<html><form action="/idsvr/account/login"></form></html>')]
            + self._login_responses()
            + [FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]})]
        )
        runner = self._make_runner(responses)

        runner.prepare("u", "p")

        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))
        self.assertEqual(self.courses[0][0]["id"], "295")
        login_posts = [call for call in self.session.calls if call["method"] == "POST"]
        self.assertEqual(len(login_posts), 2)
        self.assertTrue(any("重新登录" in message for _, _, message in self.logs))

    def test_relogin_when_session_expires_mid_task(self):
        chapter = {
            "id": "9001",
            "location": "Unit 1 › A",
            "learntime": "00:00:00",
            "isvisible": "true",
            "iscomplete": "未完成",
        }
        meta = [FakeResponse(), FakeResponse(text='{"uid":1001,"classid":"2002"}')]
        units = [
            FakeResponse(
                payload={"info": [{"unitname": "Unit 01", "name": "U1", "visible": "true"}]}
            )
        ]
        responses = (
            self._login_responses()
            + [FakeResponse(payload={"clist": [{"cid": 295, "name": "课程", "per": 25}]})]
            + meta
            + units
            + meta
            + units
            + [FakeResponse(payload={"info": [chapter]})]
            + [FakeResponse(text='<html><form action="/idsvr/account/login"></form></html>')]
            + self._login_responses()
            + [
                FakeResponse(payload={"comment": "{}"}),
                FakeResponse(text=""),
                FakeResponse(text=""),
            ]
        )
        runner = self._make_runner(responses)

        runner.prepare("u", "p")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 1))

        runner.request_units("295")
        self.assertTrue(self._wait(lambda: len(self.finished) >= 2))

        config = TaskConfig(
            username="u",
            password="p",
            mode=TaskMode.TIME,
            course_id="295",
            unit_index=1,
            duration=RangeParam(fixed=1),
        )
        runner.start_task(config)
        self.assertTrue(
            self._wait(
                lambda: len(self.finished) >= 3
                and any(state is TaskState.COMPLETED for state in self.states)
            )
        )
        self.assertEqual(self.summaries[-1].succeeded, 1)
        from core.http import LOGIN_URL

        login_posts = [
            call
            for call in self.session.calls
            if call["method"] == "POST" and call["url"] == LOGIN_URL
        ]
        self.assertEqual(len(login_posts), 2)

    def test_shutdown_closes_idle_session(self):
        session = _ClosableSession()
        runner = CoreRunner(session_factory=lambda: session)
        self.runner = runner
        runner._session = session

        runner.shutdown()

        self.assertTrue(session.closed)
        self.assertIsNone(runner._session)

    def test_shutdown_defers_close_until_worker_done(self):
        session = _ClosableSession()
        runner = CoreRunner(session_factory=lambda: session)
        self.runner = runner
        runner._session = session
        worker = object()
        runner._worker = worker

        runner.shutdown()
        self.assertFalse(session.closed)

        runner._on_done(worker, 0)
        self.assertTrue(session.closed)
        self.assertIsNone(runner._worker)


if __name__ == "__main__":
    unittest.main()
