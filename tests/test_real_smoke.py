"""可选真实接口冒烟测试：仅登录与课程列表，不写入课程数据。

默认跳过；显式启用：
    WELEARN_REAL_SMOKE=1 WELEARN_REAL_USERNAME=... WELEARN_REAL_PASSWORD=... \
        python3 -m unittest tests.test_real_smoke -v
"""

import os
import unittest

from core.auth import WelearnSession
from core.course import list_courses
from core.http import (
    BUSINESS_TIMEOUT_SECONDS,
    LOGIN_TIMEOUT_SECONDS,
    HttpClient,
    create_session,
)

ENABLED = (
    os.environ.get("WELEARN_REAL_SMOKE") == "1"
    and bool(os.environ.get("WELEARN_REAL_USERNAME"))
    and bool(os.environ.get("WELEARN_REAL_PASSWORD"))
)


@unittest.skipUnless(ENABLED, "未启用真实接口冒烟测试")
class RealSmokeTest(unittest.TestCase):
    def test_login_and_list_courses(self):
        username = os.environ["WELEARN_REAL_USERNAME"]
        password = os.environ["WELEARN_REAL_PASSWORD"]

        login_http = HttpClient(
            create_session(), timeout=LOGIN_TIMEOUT_SECONDS, retry_attempts=2
        )
        WelearnSession(login_http, lambda event: None).login(username, password)

        http = HttpClient(
            login_http.raw, timeout=BUSINESS_TIMEOUT_SECONDS, retry_attempts=2
        )
        courses = list_courses(http)
        self.assertTrue(courses, "账号下没有课程")


if __name__ == "__main__":
    unittest.main()
