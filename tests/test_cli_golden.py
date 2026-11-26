import io
import pathlib
import re
import unittest
from unittest.mock import patch

from core.cli import run_accuracy_cli, run_time_cli
from core.course import Chapter, Course, CourseMeta, Unit
from core.events import ChapterEvent, SummaryEvent

GOLDEN = pathlib.Path(__file__).resolve().parent / "golden"


async def _no_sleep(_seconds):
    return None


class CliGoldenTest(unittest.TestCase):
    def _capture_time(self) -> str:
        buffer = io.StringIO()
        answers = iter(["u", "1", "0", "", "", "30"])
        passwords = iter(["p"])

        def ask(prompt=""):
            buffer.write(prompt)
            return next(answers)

        def ask_password(prompt=""):
            buffer.write(prompt)
            return next(passwords)

        def out(text):
            buffer.write(text + "\n")

        def fake_run(http, meta, config, emit, concurrency=0, sleep=None):
            emit(
                ChapterEvent(
                    name="Unit 1 › A",
                    status="running",
                    detail="已学 : 00:00:00 将学 : 30",
                )
            )
            emit(ChapterEvent(name="Unit 1 › A", status="success", detail="模拟 30 秒"))
            return SummaryEvent(succeeded=1)

        with patch("core.cli._login"), patch(
            "core.cli.list_courses", return_value=[Course("295", "课程", 25)]
        ), patch("core.cli.load_meta", return_value=CourseMeta("295", "1", "2")), patch(
            "core.cli.list_units", return_value=[Unit(1, "Unit 01", "U1", True)]
        ), patch(
            "core.cli.list_chapters",
            return_value=[Chapter("9001", "Unit 1 › A", "00:00:00", True, "未完成")],
        ), patch("core.cli.run_duration", side_effect=fake_run):
            run_time_cli(
                ask=ask,
                out=out,
                http=object(),
                sleep=_no_sleep,
                write=buffer.write,
                ask_password=ask_password,
            )
        text = buffer.getvalue()
        return re.sub(
            r"\r?预计学习时长 : \d+ 已学习时长 : \d+", "<HEARTBEAT>", text
        )

    def _capture_accuracy(self) -> str:
        buffer = io.StringIO()
        answers = iter(["u", "1", "0", "", "100"])
        passwords = iter(["p"])

        def ask(prompt=""):
            buffer.write(prompt)
            return next(answers)

        def ask_password(prompt=""):
            buffer.write(prompt)
            return next(passwords)

        def out(text):
            buffer.write(text + "\n")

        def fake_run(http, config, emit, cancel=None, **kwargs):
            emit(ChapterEvent(name="A", status="running"))
            emit(
                ChapterEvent(
                    name="A",
                    status="success",
                    detail="正确率:100%  方式1:成功!!!  方式2:成功!!!",
                )
            )
            return SummaryEvent(succeeded=1, way1_succeeded=1, way2_succeeded=1)

        with patch("core.cli._login"), patch(
            "core.cli.list_courses", return_value=[Course("295", "课程", 25)]
        ), patch("core.cli.load_meta", return_value=CourseMeta("295", "1", "2")), patch(
            "core.cli.list_units", return_value=[Unit(1, "Unit 01", "U1", True)]
        ), patch(
            "core.cli.list_chapters",
            return_value=[Chapter("9001", "Unit 1 › A", "00:00:00", True, "未完成")],
        ), patch("core.cli.run_accuracy", side_effect=fake_run):
            run_accuracy_cli(ask=ask, out=out, http=object(), ask_password=ask_password)
        return buffer.getvalue()

    def test_time_output_matches_golden(self):
        expected = (GOLDEN / "cli_time_output.txt").read_text(encoding="utf-8")
        self.assertEqual(self._capture_time(), expected)

    def test_accuracy_output_matches_golden(self):
        expected = (GOLDEN / "cli_accuracy_output.txt").read_text(encoding="utf-8")
        self.assertEqual(self._capture_accuracy(), expected)


if __name__ == "__main__":
    unittest.main()
