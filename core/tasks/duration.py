"""学习时长任务：逐章节模拟心跳。

请求参数、顺序与 ``welearn_time.simulate`` 保持一致；差异仅在于：
不使用模块级全局变量，取消与暂停通过 ``CancelToken`` / ``PauseGate`` 控制。
"""

from __future__ import annotations

import asyncio
import json
import random
import threading
import time
from typing import List, Optional

from .. import platform
from ..cancel import CancelToken, PauseGate, sleep_cancellable, wait_at_boundary
from ..config import RangeParam, TaskConfig
from ..course import Chapter, CourseMeta, list_chapters, list_units
from ..errors import (
    AuthError,
    CancelledError,
    ConfigError,
    PlatformChangedError,
    SecurityCheckError,
    WelearnError,
)
from ..events import (
    CHAPTER_CANCELLED,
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
    ProgressEvent,
    SummaryEvent,
    noop_sink,
)
from ..http import HttpClient

AJAX_URL = platform.SCO_AJAX_URL
CHAPTER_REFERER = platform.STUDY_COURSE_REFERER
REQUEST_INTERVAL = 2
KEEPALIVE_SECONDS = 60

_HTTP_LOCK = threading.Lock()


async def _post(http: HttpClient, **kwargs):
    """在独立线程执行同步请求，避免阻塞事件循环；请求保持串行。"""

    def call():
        with _HTTP_LOCK:
            return http.post(AJAX_URL, **kwargs)

    return await asyncio.to_thread(call)


def _ensure_no_security_check(response) -> None:
    text = str(getattr(response, "text", "") or "").lower()
    if any(marker in text for marker in platform.TEXT_SECURITY_CHECK_MARKERS):
        raise SecurityCheckError("平台要求安全验证，任务已停止")


async def simulate_chapter(
    http: HttpClient,
    meta: CourseMeta,
    chapter: Chapter,
    learning_time: int,
    emit: EventSink,
    cancel: CancelToken,
    sleep=asyncio.sleep,
) -> bool:
    """复刻单章节请求序列；成功返回 True，数据不正确返回 False。"""
    name = chapter.location or chapter.id
    emit(
        ChapterEvent(
            name=name,
            status=CHAPTER_RUNNING,
            detail="已学 : %s 将学 : %d" % (chapter.learntime, learning_time),
            chapter_id=chapter.id,
        )
    )
    started = time.monotonic()

    common_data = {"uid": meta.uid, "cid": meta.cid, "scoid": chapter.id}
    headers = {"Referer": CHAPTER_REFERER}

    await sleep_cancellable(cancel, REQUEST_INTERVAL, sleep)
    response = await _post(
        http,
        data={**common_data, "action": platform.ACTION_GET_SCO_INFO},
        headers=headers,
    )
    _ensure_no_security_check(response)

    if platform.TEXT_STUDY_DATA_INVALID in response.text:
        await sleep_cancellable(cancel, REQUEST_INTERVAL, sleep)
        response = await _post(
            http,
            data={**common_data, "action": platform.ACTION_START_SCO},
            headers=headers,
        )
        _ensure_no_security_check(response)
        response = await _post(
            http,
            data={**common_data, "action": platform.ACTION_GET_SCO_INFO},
            headers=headers,
        )
        _ensure_no_security_check(response)
        if platform.TEXT_STUDY_DATA_INVALID in response.text:
            emit(
                ChapterEvent(
                    name=name,
                    status=CHAPTER_FAILED,
                    detail="学习数据不正确",
                    chapter_id=chapter.id,
                )
            )
            return False

    try:
        payload = response.json()
        comment = payload.get(platform.FIELD_SCO_COMMENT, "")
    except Exception as exc:
        raise WelearnError("章节响应不是有效 JSON：%s" % exc) from exc

    if platform.FIELD_SCO_CMI in comment:
        cmi = json.loads(comment)[platform.FIELD_SCO_CMI]
        crate = cmi["score"]["scaled"]
        cstatus = cmi["completion_status"]
        progress = cmi["progress_measure"]
        total_time = cmi["total_time"]
        session_time = cmi["session_time"]
    else:
        crate = ""
        cstatus = "not_attempted"
        progress = "0"
        total_time = "0"
        session_time = "0"

    await sleep_cancellable(cancel, REQUEST_INTERVAL, sleep)
    response = await _post(
        http,
        data={
            **common_data,
            "action": platform.ACTION_KEEP_SCO,
            "session_time": session_time,
            "total_time": total_time,
        },
        headers=headers,
    )
    _ensure_no_security_check(response)

    for current_time in range(1, learning_time + 1):
        await sleep_cancellable(cancel, 1, sleep)
        cancel.raise_if_cancelled()
        if current_time % KEEPALIVE_SECONDS == 0:
            response = await _post(
                http,
                data={
                    **common_data,
                    "action": platform.ACTION_KEEP_SCO,
                    "session_time": session_time,
                    "total_time": total_time,
                },
                headers=headers,
            )
            _ensure_no_security_check(response)

    await sleep_cancellable(cancel, REQUEST_INTERVAL, sleep)
    response = await _post(
        http,
        data={
            **common_data,
            "action": platform.ACTION_SAVE_SCO,
            "crate": crate,
            "cstatus": cstatus,
            "status": "unknown",
            "progress": progress,
            "trycount": "0",
        },
        headers=headers,
    )
    _ensure_no_security_check(response)

    duration_ms = int((time.monotonic() - started) * 1000)
    emit(
        ChapterEvent(
            name=name,
            status=CHAPTER_SUCCESS,
            duration_ms=duration_ms,
            detail="模拟 %d 秒" % learning_time,
            chapter_id=chapter.id,
        )
    )
    return True


async def _pause_boundary(
    pause: PauseGate,
    cancel: CancelToken,
    emit: EventSink,
    sleep=asyncio.sleep,
) -> None:
    cancel.raise_if_cancelled()
    if not pause.paused:
        return
    emit(LifecycleEvent(kind=LIFECYCLE_PAUSING))
    emit(LifecycleEvent(kind=LIFECYCLE_PAUSED))
    await wait_at_boundary(pause, cancel, sleep=sleep)
    emit(LifecycleEvent(kind=LIFECYCLE_RUNNING))


def _pick_learning_time(param: RangeParam, rng: random.Random) -> int:
    if param.mode == "random":
        return rng.randint(param.minimum, param.maximum)
    return param.fixed


def _select_chapters(
    chapters: List[Chapter], config: TaskConfig, emit: EventSink
) -> List[Chapter]:
    """按章节 id 过滤，并按开关跳过已完成章节。"""
    wanted = {str(chapter_id) for chapter_id in config.chapter_ids}
    if wanted:
        missing = wanted - {chapter.id for chapter in chapters}
        if missing:
            raise ConfigError("指定章节不在当前单元")

    selected: List[Chapter] = []
    for chapter in chapters:
        if wanted and chapter.id not in wanted:
            continue
        if not chapter.isvisible:
            emit(
                ChapterEvent(
                    name=chapter.location or chapter.id,
                    status=CHAPTER_SKIPPED,
                    detail="未开放",
                    chapter_id=chapter.id,
                )
            )
            continue
        if config.skip_completed and chapter.is_completed:
            emit(
                ChapterEvent(
                    name=chapter.location or chapter.id,
                    status=CHAPTER_SKIPPED,
                    detail="已完成",
                    chapter_id=chapter.id,
                )
            )
            continue
        selected.append(chapter)
    return selected


async def run_duration(
    http: HttpClient,
    meta: CourseMeta,
    config: TaskConfig,
    emit: Optional[EventSink] = None,
    cancel: Optional[CancelToken] = None,
    pause: Optional[PauseGate] = None,
    *,
    concurrency: int = 0,
    rng: Optional[random.Random] = None,
    sleep=asyncio.sleep,
) -> SummaryEvent:
    """执行时长任务。

    ``concurrency=0`` 表示全部章节同时启动（CLI 原行为）；``1`` 为顺序执行。
    """
    emit = emit or noop_sink
    cancel = cancel or CancelToken()
    pause = pause or PauseGate()
    rng = rng or random.Random()

    emit(LifecycleEvent(kind=LIFECYCLE_STARTED))

    units = list_units(http, meta)
    if config.unit_index == 0:
        selected = list(range(len(units)))
    else:
        if config.unit_index > len(units):
            raise ConfigError("单元序号超出课程范围")
        selected = [config.unit_index - 1]

    chapters: List[Chapter] = []
    for unit_index in selected:
        chapters.extend(list_chapters(http, meta, unit_index))

    chapters = _select_chapters(chapters, config, emit)
    total = len(chapters)
    emit(ProgressEvent(done=0, total=total))
    emit(LifecycleEvent(kind=LIFECYCLE_RUNNING))

    if not chapters:
        summary = SummaryEvent()
        emit(summary)
        emit(LifecycleEvent(kind=LIFECYCLE_COMPLETED))
        return summary

    limit = total if concurrency <= 0 else max(1, concurrency)
    semaphore = asyncio.Semaphore(limit)
    state = {"done": 0, "success": 0, "failed": 0, "errors": []}

    async def worker(chapter: Chapter) -> None:
        async with semaphore:
            name = chapter.location or chapter.id
            await _pause_boundary(pause, cancel, emit, sleep)
            try:
                learning_time = _pick_learning_time(config.duration, rng)
                ok = await simulate_chapter(
                    http, meta, chapter, learning_time, emit, cancel, sleep
                )
            except CancelledError:
                emit(
                    ChapterEvent(
                        name=name,
                        status=CHAPTER_CANCELLED,
                        detail="任务已取消",
                        chapter_id=chapter.id,
                    )
                )
                raise
            except SecurityCheckError as exc:
                emit(
                    ChapterEvent(
                        name=name,
                        status=CHAPTER_FAILED,
                        detail=str(exc),
                        chapter_id=chapter.id,
                    )
                )
                raise
            except (AuthError, PlatformChangedError):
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
                ok = False

            if ok:
                state["success"] += 1
            else:
                state["failed"] += 1
                state["errors"].append(name)
            state["done"] += 1
            emit(ProgressEvent(done=state["done"], total=total))

    tasks = [asyncio.ensure_future(worker(chapter)) for chapter in chapters]
    try:
        await asyncio.gather(*tasks)
    except (CancelledError, asyncio.CancelledError):
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        emit(
            SummaryEvent(
                succeeded=state["success"],
                failed=state["failed"],
                errors=list(state["errors"]),
            )
        )
        emit(LifecycleEvent(kind=LIFECYCLE_CANCELLED))
        raise
    except SecurityCheckError:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        emit(
            SummaryEvent(
                succeeded=state["success"],
                failed=state["failed"],
                errors=list(state["errors"]),
            )
        )
        emit(LifecycleEvent(kind=LIFECYCLE_FAILED))
        raise

    summary = SummaryEvent(
        succeeded=state["success"],
        failed=state["failed"],
        errors=list(state["errors"]),
    )
    emit(summary)
    emit(LifecycleEvent(kind=LIFECYCLE_COMPLETED))
    return summary
