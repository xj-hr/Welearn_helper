import unittest

from core.course import Chapter, Course, CourseMeta, list_chapters, list_courses, list_units, load_meta
from core.errors import PlatformChangedError
from core.http import HttpClient

from tests.fakes import FakeResponse, RecordingHttp

META = CourseMeta(cid="295", uid="1001", classid="2002")


class CourseListTest(unittest.TestCase):
    def setUp(self):
        self.http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(
                        payload={
                            "clist": [
                                {"cid": 295, "name": "教程3", "per": 12},
                                {"cid": 296, "name": "教程2", "per": 100},
                            ]
                        }
                    )
                ]
            )
        )

    def test_list_courses(self):
        courses = list_courses(self.http)
        self.assertEqual(
            courses,
            [Course(id="295", name="教程3", percent=12), Course(id="296", name="教程2", percent=100)],
        )
        call = self.http.raw.calls[0]
        self.assertIn("action=gmc", call["url"])
        self.assertEqual(call["headers"]["Referer"], "https://welearn.sflep.com/2019/student/index.aspx")

    def test_empty_course_list(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload={"clist": []})]))
        self.assertEqual(list_courses(http), [])

    def test_missing_clist(self):
        http = HttpClient(RecordingHttp([FakeResponse(payload={})]))
        with self.assertRaises(PlatformChangedError) as caught:
            list_courses(http)
        message = str(caught.exception)
        self.assertIn("status=200", message)
        self.assertIn("keys=", message)

    def test_invalid_json_retries_then_succeeds(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(status_code=200, text="<html>maintenance</html>"),
                    FakeResponse(payload={"clist": []}),
                ]
            ),
            retry_attempts=1,
            retry_delay=0,
        )

        self.assertEqual(list_courses(http), [])
        self.assertEqual(len(http.raw.calls), 2)

    def test_invalid_json_retry_exhausted(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(text='{"clist": ['),
                    FakeResponse(text='{"clist": ['),
                ]
            ),
            retry_attempts=1,
            retry_delay=0,
        )

        with self.assertRaises(PlatformChangedError):
            list_courses(http)
        self.assertEqual(len(http.raw.calls), 2)


class CourseMetaTest(unittest.TestCase):
    def test_load_meta_sequence(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(),
                    FakeResponse(text='var x = {"uid":1001,"classid":"2002"};'),
                ]
            )
        )
        meta = load_meta(http, "295")
        self.assertEqual(meta, META)
        calls = http.raw.calls
        self.assertEqual(calls[0]["url"], "https://welearn.sflep.com/2019/student/course_info.aspx?cid=295")
        self.assertEqual(calls[1]["url"], "https://welearn.sflep.com/student/course_info.aspx?cid=295")

    def test_missing_fields(self):
        http = HttpClient(RecordingHttp([FakeResponse(), FakeResponse(text="<html></html>")]))
        with self.assertRaises(PlatformChangedError):
            load_meta(http, "295")


class UnitTest(unittest.TestCase):
    def test_list_units(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(
                        payload={
                            "info": [
                                {"unitname": "Unit 01", "name": "Unit 1", "visible": "true"},
                                {"unitname": "Unit 02", "name": "Unit 2", "visible": "false"},
                            ]
                        }
                    )
                ]
            )
        )
        units = list_units(http, META)
        self.assertEqual(units[0].index, 1)
        self.assertTrue(units[0].visible)
        self.assertEqual(units[1].index, 2)
        self.assertFalse(units[1].visible)
        params = http.raw.calls[0]["params"]
        self.assertEqual(params, {"action": "courseunits", "cid": "295", "uid": "1001"})


class ChapterTest(unittest.TestCase):
    def test_list_chapters(self):
        http = HttpClient(
            RecordingHttp(
                [
                    FakeResponse(
                        text="",
                        payload={
                            "info": [
                                {
                                    "id": "9001",
                                    "location": "Unit 1 > Listening",
                                    "learntime": "00:01:00",
                                    "isvisible": "true",
                                    "iscomplete": "未完成",
                                }
                            ]
                        },
                    )
                ]
            )
        )
        chapters = list_chapters(http, META, 0)
        self.assertEqual(
            chapters[0],
            Chapter(
                id="9001",
                location="Unit 1 > Listening",
                learntime="00:01:00",
                isvisible=True,
                iscomplete="未完成",
                raw={
                    "id": "9001",
                    "location": "Unit 1 > Listening",
                    "learntime": "00:01:00",
                    "isvisible": "true",
                    "iscomplete": "未完成",
                },
            ),
        )
        params = http.raw.calls[0]["params"]
        self.assertEqual(params["action"], "scoLeaves")
        self.assertEqual(params["unitidx"], "0")
        self.assertEqual(
            http.raw.calls[0]["headers"]["Referer"],
            "https://welearn.sflep.com/2019/student/course_info.aspx?cid=295",
        )

    def test_platform_error_text(self):
        http = HttpClient(RecordingHttp([FakeResponse(text="出错了")]))
        with self.assertRaises(PlatformChangedError):
            list_chapters(http, META, 1)

    def test_invalid_chapter_payload(self):
        http = HttpClient(RecordingHttp([FakeResponse(text="", payload={"info": "bad"})]))
        with self.assertRaises(PlatformChangedError):
            list_chapters(http, META, 1)


if __name__ == "__main__":
    unittest.main()
