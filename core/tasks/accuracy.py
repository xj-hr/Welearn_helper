"""正确率任务：按单元提交章节完成状态与分数。

请求顺序与 ``welearn_accuracy.welearn_accuracy_run`` 一致：
``startsco160928`` → ``setscoinfo`` → ``savescoinfo160928``。
与脚本的差异仅在于：不使用全局状态与 ``input()``/``exit()``，
取消通过 ``CancelToken`` 控制，事件通过回调上报。
"""

from __future__ import annotations

import random
import time
from typing import Optional, Tuple

from .. import platform
from ..cancel import CancelToken, PauseGate, wait_at_boundary_blocking
from ..config import RangeParam, TaskConfig
from ..course import Chapter, CourseMeta, list_chapters, list_courses, list_units, load_meta
from ..errors import (
    AuthError,
    CancelledError,
    ConfigError,
    PlatformChangedError,
    SecurityCheckError,
)
from ..events import (
    CHAPTER_FAILED,
    CHAPTER_RUNNING,
    CHAPTER_SKIPPED,
    CHAPTER_SUCCESS,
    LIFECYCLE_CANCELLED,
    LIFECYCLE_COMPLETED,
    LIFECYCLE_FAILED,
    LIFECYCLE_PAUSED,
    LIFECYCLE_PAUSING,
    LIFECYCLE_RUNNING,
    LIFECYCLE_STARTED,
    ChapterEvent,
    EventSink,
    LifecycleEvent,
    LogEvent,
    ProgressEvent,
    SummaryEvent,
    LOG_WARNING,
    noop_sink,
)
from ..http import HttpClient

AJAX_URL = platform.SCO_AJAX_URL
ACCURACY_CHAPTER_INTERVAL = 1.0


def _pick_accuracy(param: RangeParam, rng: random.Random) -> str:
    if param.mode == "random":
        return str(rng.randint(param.minimum, param.maximum))
    return str(param.fixed)


def _ensure_no_security_check(response) -> None:
    text = str(getattr(response, "text", "") or "").lower()
    if any(marker in text for marker in platform.TEXT_SECURITY_CHECK_MARKERS):
        raise SecurityCheckError("平台要求安全验证，任务已停止")


def _pause_boundary(
    pause: PauseGate, cancel: CancelToken, emit: EventSink
) -> None:
    cancel.raise_if_cancelled()
    if not pause.paused:
        return
    emit(LifecycleEvent(kind=LIFECYCLE_PAUSING))
    emit(LifecycleEvent(kind=LIFECYCLE_PAUSED))
    wait_at_boundary_blocking(pause, cancel)
    emit(LifecycleEvent(kind=LIFECYCLE_RUNNING))


def _submission_body(crate: str) -> str:
    return (
        '{"cmi":{"completion_status":"completed","interactions":[],"launch_data":"",'
        '"progress_measure":"1","score":{"scaled":"' + crate + '","raw":"100"},'
        '"session_time":"0","success_status":"unknown","total_time":"0","mode":"normal"},'
        '"adl":{"data":[]},"cci":{"data":[],"service":{"dictionary":{"headword":"",'
        '"short_cuts":""},"new_words":[],"notes":[],"writing_marking":[],"record":'
        '{"files":[]},"play":{"offline_media_id":"9999"}},"retry_count":"0",'
        '"submit_time":""}}[INTERACTIONINFO]'
    )


def _submit_chapter(
    http: HttpClient,
    meta: CourseMeta,
    chapter: Chapter,
    crate: str,
    emit: EventSink,
    cancel: CancelToken,
) -> Tuple[bool, bool]:
    scoid = chapter.id
    headers = {
        "Referer": platform.STUDY_COURSE_REFERER
        + "?cid=%s&classid=%s&sco=%s" % (meta.cid, meta.classid, scoid)
    }

    cancel.raise_if_cancelled()
    response = http.post(
        AJAX_URL,
        data={
            "action": platform.ACTION_START_SCO,
            "cid": meta.cid,
            "scoid": scoid,
            "uid": meta.uid,
        },
        headers=headers,
    )
    _ensure_no_security_check(response)

    cancel.raise_if_cancelled()
    response = http.post(
        AJAX_URL,
        data={
            "action": platform.ACTION_SET_SCO_INFO,
            "cid": meta.cid,
            "scoid": scoid,
            "uid": meta.uid,
            "data": _submission_body(crate),
            "isend": "False",
        },
        headers=headers,
    )
    _ensure_no_security_check(response)
    way1_ok = platform.TEXT_RET_OK in response.text

    cancel.raise_if_cancelled()
    response = http.post(
        AJAX_URL,
        data={
            "action": platform.ACTION_SAVE_SCO,
            "cid": meta.cid,
            "scoid": scoid,
            "uid": meta.uid,
            "progress": "100",
            "crate": crate,
            "status": "unknown",
            "cstatus": "completed",
            "trycount": "0",
        },
        headers=headers,
    )
    _ensure_no_security_check(response)
    way2_ok = platform.TEXT_RET_OK in response.text

    status = CHAPTER_SUCCESS if (way1_ok and way2_ok) else CHAPTER_FAILED
    emit(
        ChapterEvent(
            name=chapter.location or chapter.id,
            status=status,
            detail="正确率:%3s%%  方式1:%s!!!  方式2:%s!!!"
            % (crate, "成功" if way1_ok else "失败", "成功" if way2_ok else "失败"),
            chapter_id=chapter.id,
        )
    )
    return way1_ok, way2_ok


def run_accuracy(
    http: HttpClient,
    config: TaskConfig,
    emit: Optional[EventSink] = None,
    cancel: Optional[CancelToken] = None,
    *,
    pause: Optional[PauseGate] = None,
    rng: Optional[random.Random] = None,
    interval: float = 0.0,
    sleep=time.sleep,
) -> SummaryEvent:
    """执行正确率任务。

    ``config.unit_index == 0`` 表示遍历全部单元；``pause`` 在章节边界生效，
    章节提交之间按 ``interval`` 秒节流。
    """
    emit = emit or noop_sink
    cancel = cancel or CancelToken()
    pause = pause or PauseGate()
    rng = rng or random.Random()

    emit(LifecycleEvent(kind=LIFECYCLE_STARTED))

    courses = list_courses(http)
    if not courses:
        raise PlatformChangedError("课程列表为空")

    if not any(course.id == config.course_id for course in courses):
        raise ConfigError("课程不在当前列表中")

    meta = load_meta(http, config.course_id)
    units = list_units(http, meta)
    if config.unit_index == 0:
        selected = list(range(len(units)))
    else:
        if config.unit_index > len(units):
            raise ConfigError("单元序号超出课程范围")
        selected = [config.unit_index - 1]

    emit(ProgressEvent(done=0, total=0))
    emit(LifecycleEvent(kind=LIFECYCLE_RUNNING))

    wanted = {str(chapter_id) for chapter_id in config.chapter_ids}
    matched = set()
    state = {
        "done": 0,
        "success": 0,
        "failed": 0,
        "errors": [],
        "way1_succeeded": 0,
        "way1_failed": 0,
        "way2_succeeded": 0,
        "way2_failed": 0,
    }

    def advance() -> None:
        state["done"] += 1
        emit(ProgressEvent(done=state["done"], total=0))

    try:
        for unit_index in selected:
            try:
                chapters = list_chapters(http, meta, unit_index)
            except PlatformChangedError as exc:
                if "单元章节获取失败" in exc.message:
                    emit(
                        LogEvent(
                            level=LOG_WARNING,
                            source="正确率",
                            message="单元章节获取失败，跳过该单元",
                        )
                    )
                    continue
                raise

            for chapter in chapters:
                cancel.raise_if_cancelled()
                if wanted and chapter.id not in wanted:
                    continue
                matched.add(chapter.id)
                name = chapter.location or chapter.id
                _pause_boundary(pause, cancel, emit)

                if not chapter.isvisible:
                    emit(
                        ChapterEvent(
                            name=name,
                            status=CHAPTER_SKIPPED,
                            detail="未开放",
                            chapter_id=chapter.id,
                            executed=False,
                        )
                    )
                    advance()
                    continue

                if chapter.is_completed:
                    emit(
                        ChapterEvent(
                            name=name,
                            status=CHAPTER_SUCCESS,
                            detail="已完成",
                            chapter_id=chapter.id,
                            executed=False,
                        )
                    )
                    advance()
                    continue

                emit(
                    ChapterEvent(
                        name=name, status=CHAPTER_RUNNING, chapter_id=chapter.id
                    )
                )
                crate = _pick_accuracy(config.accuracy, rng)
                try:
                    way1_ok, way2_ok = _submit_chapter(http, meta, chapter, crate, emit, cancel)
                except (
                    AuthError,
                    CancelledError,
                    PlatformChangedError,
                    SecurityCheckError,
                ):
                    raise
                except Exception as exc:
                    emit(
                        ChapterEvent(
                            name=name,
                            status=CHAPTER_FAILED,
                            detail=str(exc),
                            chapter_id=chapter.id,
                        )
                    )
                    way1_ok, way2_ok = False, False

                if way1_ok:
                    state["way1_succeeded"] += 1
                else:
                    state["way1_failed"] += 1
                if way2_ok:
                    state["way2_succeeded"] += 1
                else:
                    state["way2_failed"] += 1

                if way1_ok and way2_ok:
                    state["success"] += 1
                else:
                    state["failed"] += 1
                    state["errors"].append(name)
                advance()
                if interval > 0:
                    sleep(interval)
                    cancel.raise_if_cancelled()
    except CancelledError:
        emit(
            SummaryEvent(
                succeeded=state["success"],
                failed=state["failed"],
                errors=list(state["errors"]),
                way1_succeeded=state["way1_succeeded"],
                way1_failed=state["way1_failed"],
                way2_succeeded=state["way2_succeeded"],
                way2_failed=state["way2_failed"],
            )
        )
        emit(LifecycleEvent(kind=LIFECYCLE_CANCELLED))
        raise
    except SecurityCheckError:
        emit(
            SummaryEvent(
                succeeded=state["success"],
                failed=state["failed"],
                errors=list(state["errors"]),
                way1_succeeded=state["way1_succeeded"],
                way1_failed=state["way1_failed"],
                way2_succeeded=state["way2_succeeded"],
                way2_failed=state["way2_failed"],
            )
        )
        emit(LifecycleEvent(kind=LIFECYCLE_FAILED))
        raise

    if wanted and not matched:
        emit(
            LogEvent(
                level=LOG_WARNING,
                source="正确率",
                message="指定章节均未找到，未执行任何章节",
            )
        )

    summary = SummaryEvent(
        succeeded=state["success"],
        failed=state["failed"],
        errors=list(state["errors"]),
        way1_succeeded=state["way1_succeeded"],
        way1_failed=state["way1_failed"],
        way2_succeeded=state["way2_succeeded"],
        way2_failed=state["way2_failed"],
    )
    emit(summary)
    emit(LifecycleEvent(kind=LIFECYCLE_COMPLETED))
    return summary
