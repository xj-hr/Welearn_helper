import unittest
from unittest.mock import patch

from core.cli import (
    _expected_seconds,
    _print_errors,
    _task_http,
    run_accuracy_cli,
    run_time_cli,
)
from core.config import RangeParam, TaskMode
from core.course import Chapter, Course, CourseMeta, Unit
from core.errors import AuthError
from core.events import ChapterEvent, SummaryEvent
from core.http import BUSINESS_TIMEOUT_SECONDS, HttpClient

from tests.fakes import FakeResponse, RecordingHttp


def answers(values):
    iterator = iter(values)
    return lambda prompt="": next(iterator)


async def _no_sleep(_seconds):
    return None


class TimeCliTest(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.out = self.lines.append
        self.http = object()

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.list_chapters")
    @patch("core.cli.run_duration")
    def test_time_flow(
        self, run_duration, list_chapters, list_units, load_meta, list_courses, login
    ):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]
        list_chapters.return_value = []

        captured = {"configs": []}

        def fake_run(http, meta, config, emit, concurrency=0, sleep=None):
            captured["configs"].append(config)
            captured["concurrency"] = concurrency
            emit(ChapterEvent(name="Unit 1 › A", status="running"))
            emit(ChapterEvent(name="Unit 1 › A", status="success", detail="模拟 30 秒"))
            return SummaryEvent(succeeded=1)

        run_duration.side_effect = fake_run

        code = run_time_cli(
            ask=answers(["u", "1", "1", "30", "1", "0", "30"]),
            out=self.out,
            http=self.http,
            sleep=_no_sleep,
            write=self.lines.append,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertEqual(
            [config.unit_index for config in captured["configs"]], [1, 0]
        )
        first = captured["configs"][0]
        self.assertEqual(first.mode, TaskMode.TIME)
        self.assertEqual(first.duration.fixed, 30)
        self.assertEqual(captured["concurrency"], 0)
        text = "\n".join(self.lines)
        self.assertIn("[序号: 1] [id:295]  完成度  25%  课程", text)
        self.assertIn("Unit 01", text)
        self.assertIn("章节 : Unit 1 › A", text)
        self.assertIn("本单元结束！错误 : 0个", text)
        self.assertIn("回到选课处！！", text)
        self.assertIn("错误: 0 个", text)
        self.assertTrue(any("预计学习时长" in line for line in self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.list_chapters")
    @patch("core.cli.run_duration")
    def test_chapter_selection_and_skip(
        self, run_duration, list_chapters, list_units, load_meta, list_courses, login
    ):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]
        list_chapters.return_value = [
            Chapter("9001", "A", "00:00:00", True, "未完成"),
            Chapter("9002", "B", "00:00:00", True, "已完成"),
        ]
        captured = {}

        def fake_run(http, meta, config, emit, concurrency=0, sleep=None):
            captured["config"] = config
            return SummaryEvent()

        run_duration.side_effect = fake_run

        code = run_time_cli(
            ask=answers(["u", "1", "0", "2", "y", "30"]),
            out=self.out,
            http=self.http,
            sleep=_no_sleep,
            write=self.lines.append,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertEqual(captured["config"].chapter_ids, ["9002"])
        self.assertTrue(captured["config"].skip_completed)
        text = "\n".join(self.lines)
        self.assertIn("章节列表:", text)
        self.assertIn("[ 2] [已完成] Unit 01 · B", text)

    def test_time_summary_layout_matches_legacy(self):
        lines = []
        _print_errors(lines.append, SummaryEvent())

        self.assertEqual(lines[0], "运行结束!!\n错误: 0 个")
        self.assertTrue(lines[1].startswith("\n\n\n**********"))
        self.assertTrue(lines[1].endswith("***************************************************\n\n\n\n"))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.list_chapters")
    def test_invalid_duration_format(
        self, list_chapters, list_units, load_meta, list_courses, login
    ):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]
        list_chapters.return_value = []

        code = run_time_cli(
            ask=answers(["u", "1", "1", "abc"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )
        self.assertEqual(code, 2)
        self.assertIn("格式异常", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_course_index_zero_rejected(self, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_time_cli(
            ask=answers(["u", "0"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 2)
        self.assertIn("课程序号异常", "\n".join(self.lines))

    @patch("core.cli._login")
    def test_auth_error_mapping(self, login):
        login.side_effect = AuthError("账号或密码错误")
        code = run_time_cli(
            ask=answers(["u"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )
        self.assertEqual(code, 3)
        self.assertIn("LOGIN_FAILED", "\n".join(self.lines))

    @patch("core.cli.getpass.getpass", return_value="secret")
    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_password_is_read_with_getpass(self, list_courses, login, getpass_mock):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_time_cli(
            ask=answers(["u", "0"]),
            out=self.out,
            http=self.http,
        )

        self.assertEqual(code, 2)
        getpass_mock.assert_called_once_with("请输入密码=>")
        login.assert_called_once()
        self.assertEqual(login.call_args[0][2], "secret")
        self.assertNotIn("secret", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_q_exits_without_error(self, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_time_cli(
            ask=answers(["u", "q"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertIn("已退出", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.list_chapters")
    @patch("core.cli.run_duration")
    def test_course_selected_by_real_id(
        self, run_duration, list_chapters, list_units, load_meta, list_courses, login
    ):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]
        list_chapters.return_value = []
        captured = {}

        def fake_run(http, meta, config, emit, concurrency=0, sleep=None):
            captured["config"] = config
            return SummaryEvent()

        run_duration.side_effect = fake_run

        code = run_time_cli(
            ask=answers(["u", "295", "0", "30"]),
            out=self.out,
            http=self.http,
            sleep=_no_sleep,
            write=self.lines.append,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertEqual(captured["config"].course_id, "295")

    def test_expected_seconds_uses_random_lower_bound(self):
        self.assertEqual(
            _expected_seconds(RangeParam(mode="random", fixed=30, minimum=10, maximum=30)),
            18,
        )
        self.assertEqual(
            _expected_seconds(RangeParam(mode="fixed", fixed=30, minimum=10, maximum=30)),
            38,
        )

    def test_task_http_uses_business_timeout(self):
        client = HttpClient(RecordingHttp([FakeResponse()]))
        task = _task_http(client, "u", "p", self.out)
        self.assertIsInstance(task, HttpClient)
        self.assertEqual(task.timeout, BUSINESS_TIMEOUT_SECONDS)
        self.assertEqual(task.reauth_remaining, 1)


class AccuracyCliTest(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.out = self.lines.append
        self.http = object()

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_course_index_zero_rejected(self, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_accuracy_cli(
            ask=answers(["u", "0"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 2)
        self.assertIn("课程序号异常", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_q_exits_without_error(self, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_accuracy_cli(
            ask=answers(["u", "q"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertIn("已退出", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.list_chapters")
    @patch("core.cli.run_accuracy")
    def test_accuracy_flow(
        self, run_accuracy, list_chapters, list_units, load_meta, list_courses, login
    ):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]
        list_chapters.return_value = []

        captured = {}

        def fake_run(http, config, emit, cancel=None, **kwargs):
            captured["config"] = config
            emit(ChapterEvent(name="A", status="running"))
            emit(ChapterEvent(
                name="A",
                status="success",
                detail="正确率:100%  方式1:成功!!!  方式2:成功!!!",
            ))
            emit(ChapterEvent(name="B", status="skipped", detail="未开放"))
            return SummaryEvent(
                succeeded=1, way1_succeeded=1, way2_succeeded=1
            )

        run_accuracy.side_effect = fake_run

        code = run_accuracy_cli(
            ask=answers(["u", "1", "1", "95,100"]),
            out=self.out,
            http=self.http,
            ask_password=answers(["p"]),
        )

        self.assertEqual(code, 0)
        self.assertEqual(captured["config"].mode, TaskMode.ACCURACY)
        self.assertEqual(captured["config"].accuracy.mode, "random")
        self.assertEqual(captured["config"].accuracy.minimum, 95)
        text = "\n".join(self.lines)
        self.assertIn("[即将完成]    A", text)
        self.assertIn(">>>>>>>>>>>>>>正确率:100%  方式1:成功!!!  方式2:成功!!!", text)
        self.assertIn("[!!跳过!!]    B", text)
        self.assertIn("-" * 51, text)
        self.assertIn("全部完成!!", text)
        self.assertIn("方式1: 1 成功, 0 失败", text)
        self.assertIn("方式2: 1 成功, 0 失败", text)
        self.assertIn("本软件遵守GPLv3协议", text)
        block = next(line for line in self.lines if "全部完成!!" in line)
        self.assertTrue(block.startswith("\n    ***************************************************\n"))
        self.assertIn("\n    方式1: 1 成功, 0 失败\n", block)


if __name__ == "__main__":
    unittest.main()
