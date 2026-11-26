import pathlib
import unittest

from core import platform

CORE_DIR = pathlib.Path(__file__).resolve().parents[1] / "core"


class PlatformConstantTest(unittest.TestCase):
    def test_endpoints(self):
        self.assertEqual(platform.WELEARN_BASE, "https://welearn.sflep.com")
        self.assertEqual(platform.SSO_BASE, "https://sso.sflep.com")
        self.assertEqual(
            platform.PRELOGIN_URL,
            "https://welearn.sflep.com/user/prelogin.aspx"
            "?loginret=http://welearn.sflep.com/user/loginredirect.aspx",
        )
        self.assertEqual(
            platform.LOGIN_URL, "https://sso.sflep.com/idsvr/account/login"
        )
        self.assertEqual(
            platform.SCO_AJAX_URL, "https://welearn.sflep.com/Ajax/SCO.aspx"
        )

    def test_actions_and_fields(self):
        self.assertEqual(platform.ACTION_COURSE_LIST, "gmc")
        self.assertEqual(platform.ACTION_UNIT_LIST, "courseunits")
        self.assertEqual(platform.ACTION_CHAPTER_LIST, "scoLeaves")
        self.assertEqual(platform.ACTION_GET_SCO_INFO, "getscoinfo_v7")
        self.assertEqual(platform.ACTION_START_SCO, "startsco160928")
        self.assertEqual(
            platform.ACTION_KEEP_SCO, "keepsco_with_getticket_with_updatecmitime"
        )
        self.assertEqual(platform.ACTION_SAVE_SCO, "savescoinfo160928")
        self.assertEqual(platform.ACTION_SET_SCO_INFO, "setscoinfo")
        self.assertEqual(platform.FIELD_COURSE_LIST, "clist")
        self.assertEqual(platform.FIELD_CHAPTER_COMPLETE, "iscomplete")

    def test_domain_only_in_platform_module(self):
        offenders = []
        for path in CORE_DIR.rglob("*.py"):
            if path.name == "platform.py":
                continue
            if "sflep.com" in path.read_text(encoding="utf-8"):
                offenders.append(str(path.relative_to(CORE_DIR)))
        self.assertEqual(offenders, [], "core 内除 platform.py 外不得硬编码平台域名")


if __name__ == "__main__":
    unittest.main()
