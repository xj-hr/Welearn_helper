"""CLI 适配层：用旧脚本的交互话术驱动 core。

``main.py`` 与 ``welearn_*.py`` 已切换到本适配层；输出对齐与已知差异见
``docs/defects.md`` 的 D5 记录。
"""

from __future__ import annotations

import asyncio
import contextlib
import getpass
import sys
import time
from typing import Callable, List, Optional

from .auth import WelearnSession
from .config import RangeParam, TaskConfig, TaskMode
from .course import list_chapters, list_courses, list_units, load_meta
from .errors import AuthError, CancelledError, NetworkError, PlatformChangedError, WelearnError
from .events import (
    ChapterEvent,
    LogEvent,
    SummaryEvent,
    LOG_DEBUG,
)
from .http import (
    BUSINESS_TIMEOUT_SECONDS,
    LOGIN_TIMEOUT_SECONDS,
    HttpClient,
    create_session,
)
from .logging import log_line
from .tasks.accuracy import ACCURACY_CHAPTER_INTERVAL, run_accuracy
from .tasks.duration import REQUEST_INTERVAL, run_duration
from .version import APP_VERSION

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_LOGIN = 3
EXIT_PLATFORM = 4
EXIT_CANCELLED = 5


def _log_sink(out: Callable[[str], None], username: str = ""):
    def sink(event) -> None:
        if isinstance(event, LogEvent) and event.level != LOG_DEBUG:
            log_line(event.level, event.source, event.message, username)
            if event.message == "登录成功":
                out("登录成功！")
            else:
                out(event.message)

    return sink


def _login(http: HttpClient, username: str, password: str, out: Callable[[str], None]) -> None:
    WelearnSession(
        HttpClient(http.raw, timeout=LOGIN_TIMEOUT_SECONDS), _log_sink(out, username)
    ).login(username, password)


def _task_http(
    http: HttpClient, username: str, password: str, out: Callable[[str], None]
) -> HttpClient:
    """业务请求客户端：10 秒超时，会话失效时自动重登一次。"""
    raw = getattr(http, "raw", None)
    if raw is None:
        return http
    sink = _log_sink(out, username)

    def reauth():
        log_line("warning", "登录", "登录状态已失效，正在重新登录", username)
        out("登录状态已失效，正在重新登录")
        session = create_session()
        WelearnSession(
            HttpClient(session, timeout=LOGIN_TIMEOUT_SECONDS), sink
        ).login(username, password)
        return session

    return HttpClient(
        raw,
        timeout=BUSINESS_TIMEOUT_SECONDS,
        retry_attempts=2,
        reauth=reauth,
    )


def _parse_range(text: str, low: int, high: int) -> Optional[RangeParam]:
    text = text.strip()
    try:
        if "," in text:
            parts = [int(part) for part in text.split(",")]
            if len(parts) != 2:
                return None
            minimum, maximum = parts
            if minimum > maximum or minimum < low or maximum > high:
                return None
            return RangeParam(
                mode="random", fixed=maximum, minimum=minimum, maximum=maximum
            )
        value = int(text)
        if not low <= value <= high:
            return None
        return RangeParam(mode="fixed", fixed=value, minimum=value, maximum=value)
    except ValueError:
        return None


def _collect_chapters(http, meta, units, unit_index: int, out) -> List:
    """预取章节供 CLI 展示与选择；单个单元失败时跳过。"""
    selected = range(len(units)) if unit_index == 0 else [unit_index - 1]
    items = []
    for index in selected:
        try:
            chapters = list_chapters(http, meta, index)
        except PlatformChangedError:
            out("单元章节获取失败，跳过该单元")
            continue
        for chapter in chapters:
            items.append((units[index], chapter))
    return items


def _ask_chapter_ids(ask, out, items) -> Optional[List[str]]:
    """展示章节清单并要求输入序号；空输入表示全部章节。"""
    if not items:
        return []
    out("章节列表:")
    for position, (unit, chapter) in enumerate(items, start=1):
        state = "已完成" if chapter.is_completed else "未完成"
        if not chapter.isvisible:
            state += " · 未开放"
        out(
            "[%2d] [%s] %s · %s"
            % (position, state, unit.unitname, chapter.location or chapter.id)
        )
    text = ask("请输入要执行的章节序号（留空为全部章节，多个用英文逗号隔开）：")
    text = text.strip()
    if not text:
        return []
    try:
        indexes = [int(part) for part in text.split(",")]
    except ValueError:
        out("章节序号异常")
        return None
    if any(index < 1 or index > len(items) for index in indexes):
        out("章节序号异常")
        return None
    return [items[index - 1][1].id for index in indexes]


def _resolve_course(answer: str, courses) -> Optional[object]:
    """按真实课程 id 优先匹配，其次按序号解析。"""
    text = str(answer).strip()
    if not text:
        return None
    for course in courses:
        if course.id == text:
            return course
    try:
        index = int(text)
    except ValueError:
        return None
    if 1 <= index <= len(courses):
        return courses[index - 1]
    return None


def _expected_seconds(param: RangeParam) -> int:
    """心跳的预计总时长：随机模式取区间下界，避免显示偏大。"""
    base = param.fixed if param.mode == "fixed" else param.minimum
    return base + 4 * REQUEST_INTERVAL


def _error_code(exc: WelearnError) -> int:
    if isinstance(exc, AuthError):
        return EXIT_LOGIN
    if isinstance(exc, NetworkError):
        return EXIT_PLATFORM
    if isinstance(exc, PlatformChangedError):
        return EXIT_PLATFORM
    return EXIT_PLATFORM


def _print_errors(out: Callable[[str], None], summary: SummaryEvent) -> None:
    out("运行结束!!\n错误: %d 个" % summary.failed)
    for index, name in enumerate(summary.errors, start=1):
        out("第%d个错误:%s" % (index, name))
    out(
        "\n\n\n"
        "**********  Created By Avenshy & SSmJaE  **********\n"
        "                Version : %s\n"
        "   基于GPL3.0，完全开源，免费，禁止二次倒卖或商用\n"
        "   https://www.github.com/Avenshy/WELearnToSleeep\n"
        "                仅供学习，勿滥用\n"
        "***************************************************"
        "\n\n\n\n" % APP_VERSION
    )


def _print_accuracy_summary(out: Callable[[str], None], summary: SummaryEvent) -> None:
    out("-" * 51)
    out(
        "\n"
        "    ***************************************************\n"
        "    全部完成!!\n"
        "\n"
        "    总计:\n"
        "    方式1: %d 成功, %d 失败\n"
        "    方式2: %d 成功, %d 失败\n"
        "\n"
        "    https://github.com/Avenshy/WELearnToSleep\n"
        "    本软件遵守GPLv3协议，且免费、开源，禁止售卖!\n"
        "    本软件遵守GPLv3协议，且免费、开源，禁止售卖!\n"
        "    本软件遵守GPLv3协议，且免费、开源，禁止售卖!\n"
        "    **********  Created By Avenshy & SSmJaE  **********"
        % (
            summary.way1_succeeded,
            summary.way1_failed,
            summary.way2_succeeded,
            summary.way2_failed,
        )
    )


async def _heartbeat(expected: int, write: Callable[[str], None]) -> None:
    """每秒心跳行（回车覆盖）；任务结束时由调用方取消。"""
    started = time.monotonic()
    while True:
        write(
            "\r预计学习时长 : %d 已学习时长 : %d"
            % (expected, int(time.monotonic() - started))
        )
        await asyncio.sleep(1)


def run_time_cli(
    ask: Callable[[str], str] = input,
    out: Callable[[str], None] = print,
    http: Optional[HttpClient] = None,
    sleep=asyncio.sleep,
    write: Optional[Callable[[str], None]] = None,
    ask_password: Optional[Callable[[str], str]] = None,
) -> int:
    """旧版「学习时长」交互的 core 适配入口。"""
    http = http or HttpClient(create_session(), retry_attempts=2)
    write = write or sys.stdout.write
    ask_password = ask_password or getpass.getpass
    try:
        username = ask("请输入用户名=>")
        password = ask_password("请输入密码=>")
        _login(http, username, password, out)
        http = _task_http(http, username, password, out)

        while True:
            courses = list_courses(http)
            for index, course in enumerate(courses, start=1):
                out(
                    "[序号:%2d] [id:%s]  完成度 %3d%%  %s"
                    % (index, course.id, course.percent, course.name)
                )

            answer = ask("\n请输入需要刷时长的课程序号或 id（输入 q 退出）: ")
            if answer.strip().lower() in ("q", "quit", "exit"):
                out("已退出")
                return EXIT_OK
            course = _resolve_course(answer, courses)
            if course is None:
                out("课程序号异常")
                return EXIT_CONFIG

            meta = load_meta(http, course.id)
            units = list_units(http, meta)
            out("\n\n")
            out("[id: 0]  按顺序刷全部单元学习时长")
            for unit in units:
                out("[id:%2d]  %s  %s" % (unit.index, unit.unitname, unit.name))
            out("\n\n")

            try:
                unit_index = int(ask("请选择要刷时长的单元id（id为上方[]内的序号，输入0为刷全部单元）： "))
            except ValueError:
                out("单元序号异常")
                return EXIT_CONFIG
            if unit_index < 0 or unit_index > len(units):
                out("单元序号异常")
                return EXIT_CONFIG

            chapter_items = _collect_chapters(http, meta, units, unit_index, out)
            chapter_ids = _ask_chapter_ids(ask, out, chapter_items)
            if chapter_ids is None:
                return EXIT_CONFIG
            skip_completed = False
            if chapter_items:
                answer = ask("是否跳过已完成章节？(y/N): ").strip().lower()
                skip_completed = answer in ("y", "yes", "是")

            out(
                "\n\n"
                "模式1:每个练习增加指定学习时长，请直接输入时间\n"
                "如:希望每个练习增加30秒，则输入 30\n\n"
                "模式2:每个练习增加随机时长，请输入时间上下限并用英文逗号隔开\n"
                "如:希望每个练习增加10～30秒，则输入 10,30\n\n\n"
            )
            duration = _parse_range(ask("请严格按照以上格式输入: "), 1, 86400)
            if duration is None:
                out("格式异常")
                return EXIT_CONFIG

            def printer(event) -> None:
                if isinstance(event, LogEvent):
                    if event.level != LOG_DEBUG:
                        out(event.message)
                elif isinstance(event, ChapterEvent):
                    if event.status == "running":
                        out("章节 : %s" % event.name)
                        if event.detail:
                            out(event.detail)
                    elif event.status == "skipped":
                        out("[跳过] %s %s" % (event.name, event.detail))
                    elif event.status == "failed":
                        out("[失败] %s %s" % (event.name, event.detail))

            config = TaskConfig(
                username=username,
                password=password,
                mode=TaskMode.TIME,
                course_id=course.id,
                course_name=course.name,
                unit_index=unit_index,
                chapter_ids=chapter_ids,
                skip_completed=skip_completed,
                duration=duration,
            )
            expected = _expected_seconds(duration)

            async def _run() -> SummaryEvent:
                beat = asyncio.ensure_future(_heartbeat(expected, write))
                await asyncio.sleep(0)
                try:
                    return await run_duration(
                        http, meta, config, printer, concurrency=0, sleep=sleep
                    )
                finally:
                    beat.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await beat

            summary = asyncio.run(_run())
            if unit_index == 0:
                _print_errors(out, summary)
                return EXIT_OK

            out("\n\n")
            out("本单元结束！错误 : %d个" % summary.failed)
            for index, name in enumerate(summary.errors, start=1):
                out("第%d个错误章节 : %s" % (index, name))
            out("回到选课处！！")
            out("\n\n")
    except CancelledError:
        out("任务已取消")
        return EXIT_CANCELLED
    except WelearnError as exc:
        out("%s: %s" % (exc.code, exc.message))
        return _error_code(exc)


def run_accuracy_cli(
    ask: Callable[[str], str] = input,
    out: Callable[[str], None] = print,
    http: Optional[HttpClient] = None,
    ask_password: Optional[Callable[[str], str]] = None,
) -> int:
    """旧版「正确率」交互的 core 适配入口（单次执行，不回到选课处）。"""
    http = http or HttpClient(create_session(), retry_attempts=2)
    ask_password = ask_password or getpass.getpass
    try:
        username = ask("请输入用户名=>")
        password = ask_password("请输入密码=>")
        _login(http, username, password, out)
        http = _task_http(http, username, password, out)

        courses = list_courses(http)
        out("-" * 51)
        out("查询课程成功!!!")
        out("-" * 51)
        out("我的课程: \n")
        for index, course in enumerate(courses, start=1):
            out(
                "[NO.%2d] [id:%s] 完成度%3d%% %s"
                % (index, course.id, course.percent, course.name)
            )

        answer = ask("\n请输入需要完成的课程序号或 id（上方[]内的数字）: ")
        if answer.strip().lower() in ("q", "quit", "exit"):
            out("已退出")
            return EXIT_OK
        course = _resolve_course(answer, courses)
        if course is None:
            out("课程序号异常")
            return EXIT_CONFIG

        out("-" * 51)
        out("获取单元中...")
        out("-" * 51)
        meta = load_meta(http, course.id)
        units = list_units(http, meta)
        out("[NO. 0]  按顺序完成全部单元课程")
        for unit in units:
            flag = "[已开放]" if unit.visible else "![未开放]!"
            out("[NO.%2d]  %s  %s  %s" % (unit.index, flag, unit.unitname, unit.name))

        try:
            unit_index = int(ask("\n\n请选择需要完成的单元序号（上方[]内的数字，输入0为按顺序刷全部单元）： "))
        except ValueError:
            out("单元序号异常")
            return EXIT_CONFIG
        if unit_index < 0 or unit_index > len(units):
            out("单元序号异常")
            return EXIT_CONFIG

        chapter_items = _collect_chapters(http, meta, units, unit_index, out)
        chapter_ids = _ask_chapter_ids(ask, out, chapter_items)
        if chapter_ids is None:
            return EXIT_CONFIG

        out("-" * 51)
        out(
            "模式1:每个练习指定正确率，请直接输入指定的正确率\n"
            "如:希望每个练习正确率均为100，则输入 100\n\n"
            "模式2:每个练习随机正确率，请输入正确率上下限并用英文逗号隔开\n"
            "如:希望每个练习正确率为70～100，则输入 70,100\n"
        )
        accuracy = _parse_range(ask("请严格按照以上格式输入每个练习的正确率: "), 0, 100)
        if accuracy is None:
            out("格式异常")
            return EXIT_CONFIG

        out("-" * 51)

        def printer(event) -> None:
            if isinstance(event, LogEvent):
                if event.level != LOG_DEBUG:
                    out(event.message)
            elif isinstance(event, ChapterEvent):
                if event.status == "running":
                    out("[即将完成]    %s" % event.name)
                elif event.status == "skipped":
                    out("[!!跳过!!]    %s" % event.name)
                elif event.status == "success" and event.detail == "已完成":
                    out("[ 已完成 ]    %s" % event.name)
                elif event.status == "success":
                    out(">>>>>>>>>>>>>>%s" % event.detail)
                elif event.status == "failed":
                    out(">>>>>>>>>>>>>>%s" % event.detail)

        config = TaskConfig(
            username=username,
            password=password,
            mode=TaskMode.ACCURACY,
            course_id=course.id,
            course_name=course.name,
            unit_index=unit_index,
            chapter_ids=chapter_ids,
            accuracy=accuracy,
        )
        summary = run_accuracy(
            http,
            config,
            printer,
            interval=ACCURACY_CHAPTER_INTERVAL,
            sleep=time.sleep,
        )
        _print_accuracy_summary(out, summary)
        return EXIT_OK
    except CancelledError:
        out("任务已取消")
        return EXIT_CANCELLED
    except WelearnError as exc:
        out("%s: %s" % (exc.code, exc.message))
        return _error_code(exc)
