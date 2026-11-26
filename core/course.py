"""课程、元信息、单元与章节查询。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from .errors import PlatformChangedError
from .http import HttpClient

BASE_URL = "https://welearn.sflep.com"
INDEX_REFERER = "https://welearn.sflep.com/2019/student/index.aspx"


@dataclass(frozen=True)
class Course:
    id: str
    name: str
    percent: int


@dataclass(frozen=True)
class CourseMeta:
    cid: str
    uid: str
    classid: str


@dataclass(frozen=True)
class Unit:
    index: int
    unitname: str
    name: str
    visible: bool


@dataclass(frozen=True)
class Chapter:
    id: str
    location: str
    learntime: str
    isvisible: bool
    iscomplete: str
    raw: Dict[str, Any] = field(default_factory=dict)


def _json(response: Any, action: str) -> Dict[str, Any]:
    try:
        payload = response.json()
    except Exception as exc:
        raise PlatformChangedError("%s 响应不是有效 JSON" % action) from exc
    if not isinstance(payload, dict):
        raise PlatformChangedError("%s 响应结构变化" % action)
    return payload


def list_courses(http: HttpClient) -> List[Course]:
    response = http.get(
        BASE_URL + "/ajax/authCourse.aspx?action=gmc",
        headers={"Referer": INDEX_REFERER},
    )
    payload = _json(response, "课程列表")
    clist = payload.get("clist")
    if not isinstance(clist, list):
        raise PlatformChangedError("课程列表响应缺少 clist")

    courses: List[Course] = []
    for item in clist:
        try:
            courses.append(
                Course(
                    id=str(item["cid"]),
                    name=str(item.get("name") or ""),
                    percent=int(item.get("per") or 0),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PlatformChangedError("课程列表字段变化") from exc
    return courses


def load_meta(http: HttpClient, course_id: str) -> CourseMeta:
    """保持原脚本的三次请求顺序；第一个响应不参与业务。"""
    http.get(
        BASE_URL + "/2019/student/course_info.aspx?cid=" + course_id,
        headers={"Referer": INDEX_REFERER},
    )
    response = http.get(BASE_URL + "/student/course_info.aspx?cid=" + course_id)

    uid_match = re.search(r'"uid":(.*?),', response.text)
    classid_match = re.search(r'"classid":"(.*?)"', response.text)
    if not uid_match or not classid_match:
        raise PlatformChangedError("课程页面缺少 uid 或 classid")
    return CourseMeta(cid=course_id, uid=uid_match.group(1), classid=classid_match.group(1))


def list_units(http: HttpClient, meta: CourseMeta) -> List[Unit]:
    response = http.get(
        BASE_URL + "/ajax/StudyStat.aspx",
        params={"action": "courseunits", "cid": meta.cid, "uid": meta.uid},
        headers={"Referer": "https://welearn.sflep.com/2019/student/course_info.aspx"},
    )
    payload = _json(response, "单元列表")
    info = payload.get("info")
    if not isinstance(info, list):
        raise PlatformChangedError("单元列表响应缺少 info")

    units: List[Unit] = []
    for position, item in enumerate(info, start=1):
        units.append(
            Unit(
                index=position,
                unitname=str(item.get("unitname") or ""),
                name=str(item.get("name") or ""),
                visible=str(item.get("visible")).lower() == "true",
            )
        )
    return units


def list_chapters(http: HttpClient, meta: CourseMeta, unit_index: int) -> List[Chapter]:
    response = http.get(
        BASE_URL + "/ajax/StudyStat.aspx",
        params={
            "action": "scoLeaves",
            "cid": meta.cid,
            "uid": meta.uid,
            "unitidx": str(unit_index),
            "classid": meta.classid,
        },
        headers={
            "Referer": "https://welearn.sflep.com/2019/student/course_info.aspx?cid=" + meta.cid
        },
    )
    if "异常" in response.text or "出错了" in response.text:
        raise PlatformChangedError("单元章节获取失败")

    payload = _json(response, "章节列表")
    info = payload.get("info")
    if not isinstance(info, list):
        raise PlatformChangedError("章节列表响应缺少 info")

    chapters: List[Chapter] = []
    for item in info:
        chapters.append(
            Chapter(
                id=str(item.get("id") or ""),
                location=str(item.get("location") or ""),
                learntime=str(item.get("learntime") or ""),
                isvisible=str(item.get("isvisible")).lower() != "false",
                iscomplete=str(item.get("iscomplete") or ""),
                raw=dict(item),
            )
        )
    return chapters
