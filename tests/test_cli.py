import unittest
from unittest.mock import patch

from core.cli import _print_errors, run_accuracy_cli, run_time_cli
from core.config import TaskMode
from core.course import Course, CourseMeta, Unit
from core.errors import AuthError
from core.events import ChapterEvent, SummaryEvent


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
    @patch("core.cli.run_duration")
    def test_time_flow(self, run_duration, list_units, load_meta, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]

        captured = {"configs": []}

        def fake_run(http, meta, config, emit, concurrency=0, sleep=None):
            captured["configs"].append(config)
            captured["concurrency"] = concurrency
            emit(ChapterEvent(name="Unit 1 › A", status="running"))
            emit(ChapterEvent(name="Unit 1 › A", status="success", detail="模拟 30 秒"))
            return SummaryEvent(succeeded=1)

        run_duration.side_effect = fake_run

        code = run_time_cli(
            ask=answers(["u", "p", "1", "1", "30", "1", "0", "30"]),
            out=self.out,
            http=self.http,
            sleep=_no_sleep,
            write=self.lines.append,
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
        self.assertIn("[id: 1]  完成度  25%  课程", text)
        self.assertIn("Unit 01", text)
        self.assertIn("章节 : Unit 1 › A", text)
        self.assertIn("本单元结束！错误 : 0个", text)
        self.assertIn("回到选课处！！", text)
        self.assertIn("错误: 0 个", text)
        self.assertTrue(any("预计学习时长" in line for line in self.lines))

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
    def test_invalid_duration_format(self, list_units, load_meta, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]

        code = run_time_cli(
            ask=answers(["u", "p", "1", "1", "abc"]),
            out=self.out,
            http=self.http,
        )
        self.assertEqual(code, 2)
        self.assertIn("格式异常", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    def test_course_index_zero_rejected(self, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]

        code = run_time_cli(
            ask=answers(["u", "p", "0"]),
            out=self.out,
            http=self.http,
        )

        self.assertEqual(code, 2)
        self.assertIn("课程序号异常", "\n".join(self.lines))

    @patch("core.cli._login")
    def test_auth_error_mapping(self, login):
        login.side_effect = AuthError("账号或密码错误")
        code = run_time_cli(ask=answers(["u", "p"]), out=self.out, http=self.http)
        self.assertEqual(code, 3)
        self.assertIn("LOGIN_FAILED", "\n".join(self.lines))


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
            ask=answers(["u", "p", "0"]),
            out=self.out,
            http=self.http,
        )

        self.assertEqual(code, 2)
        self.assertIn("课程序号异常", "\n".join(self.lines))

    @patch("core.cli._login")
    @patch("core.cli.list_courses")
    @patch("core.cli.load_meta")
    @patch("core.cli.list_units")
    @patch("core.cli.run_accuracy")
    def test_accuracy_flow(self, run_accuracy, list_units, load_meta, list_courses, login):
        list_courses.return_value = [Course(id="295", name="课程", percent=25)]
        load_meta.return_value = CourseMeta(cid="295", uid="1", classid="2")
        list_units.return_value = [Unit(index=1, unitname="Unit 01", name="U1", visible=True)]

        captured = {}

        def fake_run(http, config, emit, cancel=None):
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
            ask=answers(["u", "p", "1", "1", "95,100"]),
            out=self.out,
            http=self.http,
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
