"""平台适配常量：域名、接口地址、动作名、响应字段与平台文案。

平台改版或更换域名时优先修改本文件；业务模块不直接写死这些值。
"""

from __future__ import annotations

# ---- 域名 ----

WELEARN_BASE = "https://welearn.sflep.com"
SSO_BASE = "https://sso.sflep.com"
SSO_HOST = "sso.sflep.com"

# ---- 登录 ----

PRELOGIN_URL = (
    WELEARN_BASE + "/user/prelogin.aspx"
    "?loginret=http://welearn.sflep.com/user/loginredirect.aspx"
)
# prelogin 在会话已登录时直接跳回该回调，不再返回 code_challenge/state
LOGIN_CALLBACK_MARKER = "loginredirect.aspx"
LOGIN_URL = SSO_BASE + "/idsvr/account/login"
SSO_CALLBACK_PREFIX = SSO_BASE + "/idsvr"
AUTHORIZE_CALLBACK_PATH = "/connect/authorize/callback"
AUTHORIZE_REDIRECT_URI = "https%3A%2F%2Fwelearn.sflep.com%2Fsignin-sflep"

# ---- 业务接口 ----

COURSE_LIST_URL = WELEARN_BASE + "/ajax/authCourse.aspx"
COURSE_INFO_2019_URL = WELEARN_BASE + "/2019/student/course_info.aspx"
COURSE_INFO_URL = WELEARN_BASE + "/student/course_info.aspx"
STUDY_STAT_URL = WELEARN_BASE + "/ajax/StudyStat.aspx"
SCO_AJAX_URL = WELEARN_BASE + "/Ajax/SCO.aspx"

INDEX_REFERER = WELEARN_BASE + "/2019/student/index.aspx"
COURSE_INFO_REFERER = WELEARN_BASE + "/2019/student/course_info.aspx"
STUDY_COURSE_REFERER = WELEARN_BASE + "/student/StudyCourse.aspx"

# ---- 接口动作名 ----

ACTION_COURSE_LIST = "gmc"
ACTION_UNIT_LIST = "courseunits"
ACTION_CHAPTER_LIST = "scoLeaves"
ACTION_GET_SCO_INFO = "getscoinfo_v7"
ACTION_START_SCO = "startsco160928"
ACTION_KEEP_SCO = "keepsco_with_getticket_with_updatecmitime"
ACTION_SAVE_SCO = "savescoinfo160928"
ACTION_SET_SCO_INFO = "setscoinfo"

# ---- 响应字段键 ----

FIELD_COURSE_LIST = "clist"
FIELD_COURSE_ID = "cid"
FIELD_COURSE_NAME = "name"
FIELD_COURSE_PERCENT = "per"

FIELD_UNIT_LIST = "info"
FIELD_UNIT_NAME = "unitname"
FIELD_UNIT_TITLE = "name"
FIELD_UNIT_VISIBLE = "visible"

FIELD_CHAPTER_ID = "id"
FIELD_CHAPTER_LOCATION = "location"
FIELD_CHAPTER_LEARNTIME = "learntime"
FIELD_CHAPTER_VISIBLE = "isvisible"
FIELD_CHAPTER_COMPLETE = "iscomplete"

FIELD_SCO_COMMENT = "comment"
FIELD_SCO_CMI = "cmi"

# ---- 平台文案与响应标记 ----

TEXT_STUDY_DATA_INVALID = "学习数据不正确"
TEXT_PLATFORM_ERROR_MARKERS = ("异常", "出错了")
TEXT_RET_OK = '"ret":0'
TEXT_SECURITY_CHECK_MARKERS = ("验证码", "captcha")
