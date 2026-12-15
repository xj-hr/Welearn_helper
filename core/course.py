"""课程、元信息、单元与章节查询。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from . import platform
from .errors import PlatformChangedError
from .http import LOGIN_PAGE_MARKER, HttpClient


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

    @property
    def is_completed(self) -> bool:
        """沿用旧脚本口径：状态文本含「未」视为未完成，其余视为已完成。"""
        return "未" not in self.iscomplete


def _response_diagnostics(response: Any) -> str:
    """生成不含凭据的响应摘要，用于定位接口异常。"""
    status = getattr(response, "status_code", "?")
    headers = getattr(response, "headers", None) or {}
    content_type = ""
    for key in ("Content-Type", "content-type"):
        if headers.get(key):
            content_type = str(headers.get(key))
            break
    text = getattr(response, "text", "") or ""
    lowered = text.lower()
    marker = "login-page" if LOGIN_PAGE_MARKER in lowered else "-"
    keys = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            keys = ",".join(str(key) for key in list(payload.keys())[:8])
    except Exception:
        pass
    snippet = re.sub(r"\s+", " ", text)[:200]
    return "status=%s content_type=%s keys=%s marker=%s body=%s" % (
        status,
        content_type or "-",
        keys or "-",
        marker,
        snippet,
    )


def _json(response: Any, action: str) -> Dict[str, Any]:
    try:
        payload = response.json()
    except Exception as exc:
        raise PlatformChangedError(
            "%s 响应不是有效 JSON（%s）" % (action, _response_diagnostics(response))
        ) from exc
    if not isinstance(payload, dict):
        raise PlatformChangedError(
            "%s 响应结构变化（%s）" % (action, _response_diagnostics(response))
        )
    return payload


def list_courses(http: HttpClient) -> List[Course]:
    response = http.get(
        platform.COURSE_LIST_URL + "?action=" + platform.ACTION_COURSE_LIST,
        headers={"Referer": platform.INDEX_REFERER},
    )
    payload = _json(response, "课程列表")
    clist = payload.get(platform.FIELD_COURSE_LIST)
    if not isinstance(clist, list):
        raise PlatformChangedError(
            "课程列表响应缺少 clist（%s）" % _response_diagnostics(response)
        )

    courses: List[Course] = []
    for item in clist:
        try:
            courses.append(
                Course(
                    id=str(item[platform.FIELD_COURSE_ID]),
                    name=str(item.get(platform.FIELD_COURSE_NAME) or ""),
                    percent=int(item.get(platform.FIELD_COURSE_PERCENT) or 0),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PlatformChangedError(
                "课程列表字段变化（%s）" % _response_diagnostics(response)
            ) from exc
    return courses


def load_meta(http: HttpClient, course_id: str) -> CourseMeta:
    """保持原脚本的三次请求顺序；第一个响应不参与业务。"""
    http.get(
        platform.COURSE_INFO_2019_URL + "?cid=" + course_id,
        headers={"Referer": platform.INDEX_REFERER},
    )
    response = http.get(platform.COURSE_INFO_URL + "?cid=" + course_id)

    uid_match = re.search(r'"uid":(.*?),', response.text)
    classid_match = re.search(r'"classid":"(.*?)"', response.text)
    if not uid_match or not classid_match:
        raise PlatformChangedError("课程页面缺少 uid 或 classid")
    return CourseMeta(cid=course_id, uid=uid_match.group(1), classid=classid_match.group(1))


def list_units(http: HttpClient, meta: CourseMeta) -> List[Unit]:
    response = http.get(
        platform.STUDY_STAT_URL,
        params={
            "action": platform.ACTION_UNIT_LIST,
            "cid": meta.cid,
            "uid": meta.uid,
        },
        headers={"Referer": platform.COURSE_INFO_REFERER},
    )
    payload = _json(response, "单元列表")
    info = payload.get(platform.FIELD_UNIT_LIST)
    if not isinstance(info, list):
        raise PlatformChangedError("单元列表响应缺少 info")

    units: List[Unit] = []
    for position, item in enumerate(info, start=1):
        units.append(
            Unit(
                index=position,
                unitname=str(item.get(platform.FIELD_UNIT_NAME) or ""),
                name=str(item.get(platform.FIELD_UNIT_TITLE) or ""),
                visible=str(item.get(platform.FIELD_UNIT_VISIBLE)).lower() == "true",
            )
        )
    return units


def list_chapters(http: HttpClient, meta: CourseMeta, unit_index: int) -> List[Chapter]:
    response = http.get(
        platform.STUDY_STAT_URL,
        params={
            "action": platform.ACTION_CHAPTER_LIST,
            "cid": meta.cid,
            "uid": meta.uid,
            "unitidx": str(unit_index),
            "classid": meta.classid,
        },
        headers={
            "Referer": platform.COURSE_INFO_REFERER + "?cid=" + meta.cid
        },
    )
    if any(marker in response.text for marker in platform.TEXT_PLATFORM_ERROR_MARKERS):
        raise PlatformChangedError("单元章节获取失败")

    payload = _json(response, "章节列表")
    info = payload.get(platform.FIELD_UNIT_LIST)
    if not isinstance(info, list):
        raise PlatformChangedError("章节列表响应缺少 info")

    chapters: List[Chapter] = []
    for item in info:
        chapters.append(
            Chapter(
                id=str(item.get(platform.FIELD_CHAPTER_ID) or ""),
                location=str(item.get(platform.FIELD_CHAPTER_LOCATION) or ""),
                learntime=str(item.get(platform.FIELD_CHAPTER_LEARNTIME) or ""),
                isvisible=str(item.get(platform.FIELD_CHAPTER_VISIBLE)).lower() != "false",
                iscomplete=str(item.get(platform.FIELD_CHAPTER_COMPLETE) or ""),
                raw=dict(item),
            )
        )
    return chapters
