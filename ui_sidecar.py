"""CLI 自动化脚本与 GUI 之间的适配进程。

启动：``python -u ui_sidecar.py``
协议：stdin / stdout 每行一个 JSON，字段见 docs/ui-architecture.md 第 7 节。

职责边界：
- 复用 ``welearn_time`` / ``welearn_accuracy`` 的登录、课程获取与请求逻辑；
- 把脚本原有 ``print`` 转译为 ``log`` 事件，不在 stdout 混入非 JSON 内容；
- 调度 ``simulate`` 或代答脚本的 ``ask``，输出结构化事件；
- 捕获 ``SystemExit`` 并映射为文档约定的退出码。

一个进程只执行一个任务；任务结束或 stdin 关闭即退出。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import random
import sys
import threading
import time
import traceback
from datetime import datetime

import tls_client

from legacy import welearn_accuracy, welearn_time
from core.auth import WelearnSession
from core.errors import AuthError, WelearnError
from core.events import LogEvent
from core.http import DEFAULT_TIMEOUT_SECONDS, HttpClient
from ui.app.core.contract import mask_username
from ui.app.core.output_parser import AccuracyParser, LineAssembler

EXIT_OK = 0
EXIT_UNEXPECTED = 1
EXIT_CONFIG = 2
EXIT_LOGIN = 3
EXIT_PLATFORM = 4
EXIT_CANCELLED = 5

_STDOUT = sys.stdout
_OUT_LOCK = threading.Lock()
_COMMANDS: "queue.Queue[dict]" = queue.Queue()

_session = None
_session_guard = None
_login_user = ""
_courses: list[dict] = []


class _TimeoutSession:
    """为 legacy 脚本的 session 注入默认请求超时。"""

    def __init__(self, session, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        self._session = session
        self._timeout = timeout

    def __getattr__(self, name):
        return getattr(self._session, name)

    def get(self, url, **kwargs):
        kwargs.pop("timeout", None)
        kwargs.setdefault("timeout_seconds", int(self._timeout))
        return self._session.get(url, **kwargs)

    def post(self, url, **kwargs):
        kwargs.pop("timeout", None)
        kwargs.setdefault("timeout_seconds", int(self._timeout))
        return self._session.post(url, **kwargs)


class _StoppableSession(_TimeoutSession):
    """在每次请求前检查停止标记，供无协作检查点的正确率流程使用。"""

    def _check(self) -> None:
        if CONTROL.stop:
            raise _TaskStopped()
        if CONTROL.pause:
            _emit("state", state="paused")
            _log("已在章节边界暂停", "任务", "warning")
            while CONTROL.pause and not CONTROL.stop:
                time.sleep(0.2)
            if CONTROL.stop:
                raise _TaskStopped()
            _emit("state", state="running")
            _log("继续运行", "任务")

    def get(self, url, **kwargs):
        self._check()
        return super().get(url, **kwargs)

    def post(self, url, **kwargs):
        self._check()
        return super().post(url, **kwargs)


class _Control:
    def __init__(self) -> None:
        self.active = False
        self.mode = ""
        self.stop = False
        self.pause = False
        self.stalled = False
        self.last_event = time.monotonic()


CONTROL = _Control()


class _TaskFinished(Exception):
    """代答脚本 ask 时用于跳出脚本自身的二次选课循环。"""


class _TaskStopped(Exception):
    """正确率流程在请求边界检测到停止请求。"""


def _emit(kind: str, **fields) -> None:
    payload = {
        "v": 1,
        "ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "type": kind,
    }
    payload.update(fields)
    line = json.dumps(payload, ensure_ascii=False)
    with _OUT_LOCK:
        _STDOUT.write(line + "\n")
        _STDOUT.flush()
    CONTROL.last_event = time.monotonic()
    if kind != "error":
        CONTROL.stalled = False


def _log(message: str, source: str = "脚本", level: str | None = None) -> None:
    text = message.rstrip()
    if not text.strip():
        return
    if level is None:
        if "错误" in text or "失败" in text or "异常" in text:
            level = "warning"
        elif "成功" in text:
            level = "success"
        else:
            level = "info"
    _emit("log", level=level, source=source, message=text)


class _ScriptStream:
    """接管脚本 stdout：逐行转日志，可选地解析为章节事件。"""

    def __init__(self, source: str, parser: AccuracyParser | None = None) -> None:
        self.source = source
        self.assembler = LineAssembler()
        self.parser = parser

    def write(self, text: str) -> int:
        for line in self.assembler.feed(text):
            _log(line, self.source)
            if self.parser is None:
                continue
            chapters = self.parser.feed(line)
            if not chapters:
                continue
            for chapter in chapters:
                _emit("chapter", **chapter)
            _emit("progress", scope="chapter", done=self.parser.done, total=0)
        return len(text)

    def flush(self) -> None:
        return None


def _exit(code: int) -> None:
    with _OUT_LOCK:
        _STDOUT.flush()
    raise SystemExit(code)


def _as_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_range(raw, low: int, high: int) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    mode = "random" if raw.get("mode") == "random" else "fixed"
    fixed = min(max(_as_int(raw.get("fixed"), high), low), high)
    minimum = min(max(_as_int(raw.get("min"), low), low), high)
    maximum = min(max(_as_int(raw.get("max"), high), low), high)
    if minimum > maximum:
        minimum, maximum = maximum, minimum
    return {"mode": mode, "fixed": fixed, "min": minimum, "max": maximum}


def _validate_config(raw) -> dict | None:
    if not isinstance(raw, dict):
        _emit("error", code="CONFIG_INVALID", message="缺少任务配置", retryable=False)
        return None

    username = str(raw.get("username") or "").strip()
    password = str(raw.get("password") or "")
    mode = raw.get("mode")
    course_id = str(raw.get("course_id") or "").strip()
    unit_index = _as_int(raw.get("unit_index"), -1)

    message = ""
    if not username or not password:
        message = "用户名或密码为空"
    elif mode not in ("accuracy", "time"):
        message = "未知任务类型"
    elif not course_id:
        message = "未选择课程"
    elif unit_index < 0:
        message = "单元序号非法"
    if message:
        _emit("error", code="CONFIG_INVALID", message=message, retryable=False)
        return None

    chapter_ids = raw.get("chapter_ids")
    if not isinstance(chapter_ids, list):
        chapter_ids = []

    return {
        "username": username,
        "password": password,
        "mode": mode,
        "course_id": course_id,
        "unit_index": unit_index,
        "chapter_ids": [str(item) for item in chapter_ids if str(item)],
        "skip_completed": bool(raw.get("skip_completed")),
        "accuracy": _normalize_range(raw.get("accuracy"), 0, 100),
        "duration": _normalize_range(raw.get("duration"), 1, 86400),
    }


def _ensure_login(username: str, password: str, force: bool = False) -> None:
    global _session, _session_guard, _login_user

    if _session is not None and _login_user == username and not force:
        return

    if _session is not None:
        # 换账号必须重建会话，避免沿用旧 Cookie
        welearn_time.session = tls_client.Session(client_identifier="chrome_120", debug=False)

    _emit("log", level="info", source="登录", message=f"正在登录账号 {mask_username(username)}")

    def emit_core_event(event) -> None:
        if isinstance(event, LogEvent):
            _emit("log", level=event.level, source=event.source, message=event.message)

    try:
        core_session = WelearnSession(
            HttpClient(welearn_time.session, timeout=DEFAULT_TIMEOUT_SECONDS),
            emit_core_event,
        )
        core_session.login(username, password)
    except AuthError as exc:
        _emit("error", code="LOGIN_FAILED", message=exc.message, retryable=False)
        _exit(EXIT_LOGIN)
    except WelearnError as exc:
        _emit("error", code=exc.code, message=exc.message, retryable=exc.retryable)
        _exit(EXIT_PLATFORM)

    _session = core_session.raw
    _session_guard = _TimeoutSession(_session)
    welearn_time.session = _session_guard
    _login_user = username
    welearn_accuracy.session = _session_guard


def _load_courses() -> list[dict]:
    global _courses

    response = _session_guard.get(
        "https://welearn.sflep.com/ajax/authCourse.aspx?action=gmc",
        headers={"Referer": "https://welearn.sflep.com/2019/student/index.aspx"},
    )
    clist = response.json().get("clist", [])
    _courses = [
        {
            "id": str(course.get("cid")),
            "name": str(course.get("name") or ""),
            "percent": _as_int(course.get("per"), 0),
        }
        for course in clist
    ]
    _emit("courses", items=_courses)
    return _courses


def _load_courses_with_relogin(username: str, password: str) -> list[dict]:
    """课程列表失败时按会话失效处理，强制重登后重试一次。"""
    try:
        return _load_courses()
    except Exception:
        _log("登录状态可能已失效，正在重新登录", "登录", "warning")
        _ensure_login(username, password, force=True)
        return _load_courses()


def _course_index(course_id: str) -> int:
    for index, course in enumerate(_courses, start=1):
        if course["id"] == course_id:
            return index
    return -1


def _load_units(course_id: str, index: int) -> list[dict]:
    previous_ask = welearn_time.ask
    welearn_time.ask = lambda prompt: str(index) if "课程" in str(prompt) else ""
    try:
        with contextlib.redirect_stdout(_ScriptStream("课程")):
            welearn_time.get_target_course_info()
    finally:
        welearn_time.ask = previous_ask

    return [
        {
            "index": position,
            "unitname": str(unit.get("unitname") or ""),
            "name": str(unit.get("name") or ""),
            "visible": str(unit.get("visible")).lower() == "true",
        }
        for position, unit in enumerate(welearn_time.courseInfo, start=1)
    ]


def _handle_prepare(command: dict) -> None:
    username = str(command.get("username") or "").strip()
    password = str(command.get("password") or "")
    if not username or not password:
        _emit("error", code="CONFIG_INVALID", message="请先填写用户名与密码", retryable=False)
        return
    _ensure_login(username, password)
    _load_courses_with_relogin(username, password)


def _handle_units(command: dict) -> None:
    course_id = str(command.get("course_id") or "").strip()
    if _session is None:
        _emit("error", code="CONFIG_INVALID", message="尚未登录，请先刷新课程", retryable=False)
        return
    index = _course_index(course_id)
    if index < 0:
        _emit("error", code="CONFIG_INVALID", message="课程不在当前列表中，请刷新课程", retryable=False)
        return
    _emit("units", items=_load_units(course_id, index))


class _AccuracyAnswers:
    """按提示文本代答 welearn_accuracy.py 的 ask。"""

    def __init__(self, config: dict, course_index: int) -> None:
        self.config = config
        self.course_index = course_index
        self._course_asked = False

    def __call__(self, prompt: str) -> str:
        text = str(prompt)
        if "用户名" in text:
            return self.config["username"]
        if "密码" in text:
            return self.config["password"]
        if "正确率" in text:
            return self._accuracy_text()
        if "单元序号" in text:
            return str(self.config["unit_index"])
        if "课程序号" in text:
            if self._course_asked:
                raise _TaskFinished()
            self._course_asked = True
            return str(self.course_index)
        return ""

    def _accuracy_text(self) -> str:
        accuracy = self.config["accuracy"]
        if accuracy["mode"] == "random":
            return f"{accuracy['min']},{accuracy['max']}"
        return str(accuracy["fixed"])


def _pick_duration(param: dict) -> int:
    if param["mode"] == "random":
        return random.randint(param["min"], param["max"])
    return param["fixed"]


def _emit_summary(
    succeeded: int,
    failed: int,
    errors: list[str],
    way1_succeeded: int = 0,
    way1_failed: int = 0,
    way2_succeeded: int = 0,
    way2_failed: int = 0,
) -> None:
    _emit(
        "summary",
        succeeded=succeeded,
        failed=failed,
        errors=list(errors),
        way1_succeeded=way1_succeeded,
        way1_failed=way1_failed,
        way2_succeeded=way2_succeeded,
        way2_failed=way2_failed,
    )


async def _wait_boundary() -> bool:
    """章节边界：处理停止与暂停。返回 False 表示应终止任务。"""
    if CONTROL.stop:
        return False

    if CONTROL.pause:
        _emit("state", state="paused")
        _log("已在章节边界暂停", "任务", "warning")
        while CONTROL.pause and not CONTROL.stop:
            await asyncio.sleep(0.2)
        if CONTROL.stop:
            return False
        _emit("state", state="running")
        _log("继续运行", "任务")

    return True


async def _chapter_heartbeat(name: str) -> None:
    """章节模拟期间定期上报心跳，避免看门狗把正常静默判为网络中断。"""
    while True:
        await asyncio.sleep(15)
        _emit("heartbeat", scope="chapter", name=name)


async def _simulate_chapters(config: dict, chapters: list[dict]) -> int:
    total = len(chapters)
    _emit("progress", scope="chapter", done=0, total=total)
    _emit("state", state="running")

    succeeded = 0
    failed = 0
    errors: list[str] = []

    for index, chapter in enumerate(chapters, start=1):
        if not await _wait_boundary():
            _emit_summary(succeeded, failed, errors)
            _emit("state", state="cancelled")
            return EXIT_CANCELLED

        name = str(chapter.get("location") or chapter.get("id") or f"章节 {index}")
        _emit("chapter", name=name, status="running")
        learning_time = _pick_duration(config["duration"])
        started = time.monotonic()
        heartbeat = asyncio.create_task(_chapter_heartbeat(name))
        try:
            with contextlib.redirect_stdout(_ScriptStream("时长")):
                await welearn_time.simulate(learning_time, chapter)
        except welearn_time.TaskCancelled:
            _emit("chapter", name=name, status="cancelled", detail="任务已停止")
            _emit_summary(succeeded, failed, errors)
            _emit("state", state="cancelled")
            return EXIT_CANCELLED
        except Exception as exc:  # 单章节异常不中断整个任务
            _log(f"{name} 请求异常：{exc}", "章节", "error")
            _emit("chapter", name=name, status="failed", detail=str(exc))
            failed += 1
            errors.append(name)
            _emit("progress", scope="chapter", done=index, total=total)
            continue
        finally:
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat

        duration_ms = int((time.monotonic() - started) * 1000)
        if name in welearn_time.errors:
            _emit("chapter", name=name, status="failed", duration_ms=duration_ms)
            failed += 1
            errors.append(name)
        else:
            _emit("chapter", name=name, status="success", duration_ms=duration_ms)
            succeeded += 1
        _emit("progress", scope="chapter", done=index, total=total)

    _emit_summary(succeeded, failed, errors)
    _emit("state", state="completed")
    return EXIT_OK


def _run_time(config: dict) -> int:
    index = _course_index(config["course_id"])
    if index < 0:
        _emit("error", code="CONFIG_INVALID", message="课程不在当前列表中，请刷新课程", retryable=False)
        return EXIT_CONFIG

    previous_ask = welearn_time.ask
    welearn_time.ask = lambda prompt: str(index) if "课程" in str(prompt) else ""
    try:
        with contextlib.redirect_stdout(_ScriptStream("课程")):
            welearn_time.get_target_course_info()
    except Exception as exc:
        _emit("error", code="NETWORK_ERROR", message=f"获取课程信息失败：{exc}", retryable=True)
        return EXIT_PLATFORM
    finally:
        welearn_time.ask = previous_ask

    units = list(welearn_time.courseInfo)
    if config["unit_index"] == 0:
        selected = list(range(len(units)))
    else:
        if config["unit_index"] > len(units):
            _emit("error", code="CONFIG_INVALID", message="单元序号超出课程范围", retryable=False)
            return EXIT_CONFIG
        selected = [config["unit_index"] - 1]

    cid = welearn_time.cid
    uid = welearn_time.uid
    classid = welearn_time.classid

    chapters: list[dict] = []
    for unit in selected:
        try:
            response = welearn_time.session.get(
                "https://welearn.sflep.com/ajax/StudyStat.aspx",
                params={
                    "action": "scoLeaves",
                    "cid": cid,
                    "uid": uid,
                    "unitidx": str(unit),
                    "classid": classid,
                },
                headers={
                    "Referer": "https://welearn.sflep.com/2019/student/course_info.aspx?cid=" + cid
                },
            )
            chapters.extend(response.json().get("info", []))
        except Exception as exc:
            _emit("error", code="NETWORK_ERROR", message=f"获取章节失败：{exc}", retryable=True)
            return EXIT_PLATFORM

    wanted = set(config.get("chapter_ids") or [])
    if wanted:
        chapters = [
            chapter for chapter in chapters if str(chapter.get("id")) in wanted
        ]
    if config.get("skip_completed"):
        chapters = [
            chapter
            for chapter in chapters
            if "未" in str(chapter.get("iscomplete") or "")
        ]

    if not chapters:
        _emit_summary(0, 0, [])
        _emit("state", state="completed")
        return EXIT_OK

    welearn_time.errors.clear()
    welearn_time.should_cancel = lambda: CONTROL.stop
    try:
        return asyncio.run(_simulate_chapters(config, chapters))
    finally:
        welearn_time.should_cancel = _never_cancel


def _never_cancel() -> bool:
    return False


def _run_accuracy(config: dict) -> int:
    index = _course_index(config["course_id"])
    if index < 0:
        _emit("error", code="CONFIG_INVALID", message="课程不在当前列表中，请刷新课程", retryable=False)
        return EXIT_CONFIG

    if config.get("chapter_ids"):
        _log(
            "回退模式不支持章节级选择，将处理全部未完成章节",
            "正确率",
            "warning",
        )

    parser = AccuracyParser()
    stream = _ScriptStream("正确率", parser)
    stopper = _StoppableSession(_session_guard)
    welearn_accuracy.session = stopper
    welearn_accuracy.login = lambda user, password: stopper  # 复用已登录会话
    welearn_accuracy.ask = _AccuracyAnswers(config, index)

    _emit("state", state="running")
    _emit("progress", scope="chapter", done=0, total=0)
    try:
        with contextlib.redirect_stdout(stream):
            welearn_accuracy.welearn_accuracy_run()
    except _TaskFinished:
        pass
    except _TaskStopped:
        _emit_summary(
            parser.succeeded, parser.failed, parser.errors,
            parser.way1_succeeded, parser.way1_failed,
            parser.way2_succeeded, parser.way2_failed,
        )
        _emit("state", state="cancelled")
        return EXIT_CANCELLED
    except SystemExit:
        _emit(
            "error",
            code="PLATFORM_CHANGED",
            message="脚本提前退出，可能是课程列表或登录状态异常",
            retryable=False,
        )
        _emit_summary(
            parser.succeeded, parser.failed, parser.errors,
            parser.way1_succeeded, parser.way1_failed,
            parser.way2_succeeded, parser.way2_failed,
        )
        _emit("state", state="failed")
        return EXIT_PLATFORM
    except Exception as exc:
        if CONTROL.stop:
            _emit_summary(
                parser.succeeded, parser.failed, parser.errors,
                parser.way1_succeeded, parser.way1_failed,
                parser.way2_succeeded, parser.way2_failed,
            )
            _emit("state", state="cancelled")
            return EXIT_CANCELLED
        _emit("error", code="PLATFORM_CHANGED", message=f"脚本异常：{exc}", retryable=False)
        traceback.print_exc()
        _emit_summary(
            parser.succeeded, parser.failed, parser.errors,
            parser.way1_succeeded, parser.way1_failed,
            parser.way2_succeeded, parser.way2_failed,
        )
        _emit("state", state="failed")
        return EXIT_PLATFORM

    _emit_summary(
        parser.succeeded, parser.failed, parser.errors,
        parser.way1_succeeded, parser.way1_failed,
        parser.way2_succeeded, parser.way2_failed,
    )
    _emit("state", state="completed")
    return EXIT_OK


def _handle_start(command: dict) -> None:
    config = _validate_config(command.get("config"))
    if config is None:
        _exit(EXIT_CONFIG)

    CONTROL.active = True
    CONTROL.mode = config["mode"]
    CONTROL.stop = False
    CONTROL.pause = False
    _emit("state", state="starting")

    try:
        _ensure_login(config["username"], config["password"])
        if not _courses or _course_index(config["course_id"]) < 0:
            # 新进程或课程已变化时补拉一次列表
            try:
                _load_courses_with_relogin(config["username"], config["password"])
            except Exception as exc:
                _emit("error", code="NETWORK_ERROR", message=f"获取课程列表失败：{exc}", retryable=True)
                _emit("state", state="failed")
                _exit(EXIT_PLATFORM)
        code = _run_time(config) if config["mode"] == "time" else _run_accuracy(config)
    except SystemExit:
        raise
    except Exception as exc:
        _emit("error", code="UNEXPECTED", message=str(exc), retryable=False)
        traceback.print_exc()
        _emit("state", state="failed")
        code = EXIT_UNEXPECTED
    finally:
        CONTROL.active = False

    _exit(code)


def _handle_control(name: str) -> None:
    if not CONTROL.active:
        return

    if name == "pause":
        if CONTROL.pause:
            return
        CONTROL.pause = True
        _emit("state", state="pausing")
        _log("已请求暂停，将在章节边界生效", "任务", "warning")
    elif name == "resume":
        if CONTROL.pause:
            CONTROL.pause = False
            _log("已请求继续运行", "任务")
    elif name == "stop":
        if CONTROL.stop:
            return
        CONTROL.stop = True
        CONTROL.pause = False
        _emit("state", state="stopping")
        _log("收到停止请求", "任务", "warning")


def _read_stdin() -> None:
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            command = json.loads(text)
        except json.JSONDecodeError:
            _log("无法解析 stdin 命令", "适配层", "warning")
            continue
        if not isinstance(command, dict):
            continue
        name = str(command.get("cmd") or "")
        if name in ("pause", "resume", "stop"):
            _handle_control(name)
        else:
            _COMMANDS.put(command)
    _COMMANDS.put({})


def _watchdog_once(now=None) -> None:
    current = time.monotonic() if now is None else now
    if not CONTROL.active or CONTROL.stalled:
        return
    if CONTROL.pause:
        CONTROL.last_event = current
        return
    if current - CONTROL.last_event > 30:
        CONTROL.stalled = True
        CONTROL.stop = True
        _emit(
            "error",
            code="NETWORK_ERROR",
            message="超过 30 秒未收到自动化脚本事件，已请求停止",
            retryable=True,
        )


def _watchdog() -> None:
    while True:
        time.sleep(5)
        _watchdog_once()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        sys.stdin.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    threading.Thread(target=_read_stdin, name="stdin-reader", daemon=True).start()
    threading.Thread(target=_watchdog, name="watchdog", daemon=True).start()

    while True:
        command = _COMMANDS.get()
        name = str(command.get("cmd") or "")
        if not name:
            return EXIT_OK
        try:
            if name == "prepare":
                _handle_prepare(command)
            elif name == "units":
                _handle_units(command)
            elif name == "start":
                _handle_start(command)
            else:
                _log(f"未知命令：{name}", "适配层", "warning")
        except SystemExit:
            raise
        except Exception as exc:
            _emit("error", code="NETWORK_ERROR", message=str(exc), retryable=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(EXIT_CANCELLED)
