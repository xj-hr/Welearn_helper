"""登录：单次会话，失败以异常表达。

P0 稳定性策略：
- 请求显式超时（由 HttpClient 提供）；
- 网络错误有界重试，指数退避 + 抖动；
- 服务端返回 ``code == -1`` 时退避重试，而不是紧循环；
- 账号或密码错误（``code == 1``）不重试。
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Optional
from urllib.parse import urljoin

from . import platform
from .errors import AuthError, NetworkError, PlatformChangedError
from .events import (
    LOG_DEBUG,
    LOG_INFO,
    LOG_SUCCESS,
    LOG_WARNING,
    EventSink,
    LogEvent,
    noop_sink,
)
from .http import (
    LOGIN_URL,
    PRELOGIN_URL,
    REDIRECT_STATUS,
    RETRYABLE_STATUS_CODES,
    HttpClient,
    generate_cipher_text,
)

CLOCK_SKEW_LIMIT_SECONDS = 300


@dataclass(frozen=True)
class LoginPolicy:
    attempts: int = 3
    base_delay: float = 2.0
    max_delay: float = 10.0
    jitter_ratio: float = 0.3
    code_retry_limit: int = 5
    code_base_delay: float = 1.0
    code_max_delay: float = 4.0

    def retry_delay(self, attempt: int, rng: random.Random) -> float:
        raw = min(self.max_delay, self.base_delay * (2 ** (attempt - 1)))
        return _apply_jitter(raw, self.jitter_ratio, rng)

    def code_delay(self, attempt: int, rng: random.Random) -> float:
        raw = min(self.code_max_delay, self.code_base_delay * (2 ** (attempt - 1)))
        return _apply_jitter(raw, self.jitter_ratio, rng)


def _apply_jitter(value: float, ratio: float, rng: random.Random) -> float:
    if ratio <= 0:
        return max(0.0, value)
    return max(0.0, value * (1.0 + rng.uniform(-ratio, ratio)))


class WelearnSession:
    def __init__(
        self,
        http: HttpClient,
        emit: Optional[EventSink] = None,
        policy: Optional[LoginPolicy] = None,
        *,
        sleep=time.sleep,
        rng: Optional[random.Random] = None,
    ) -> None:
        self._http = http
        self._emit = emit or noop_sink
        self._policy = policy or LoginPolicy()
        self._sleep = sleep
        self._rng = rng or random.Random()
        self._clock_skew_seconds = 0

    @property
    def raw(self) -> Any:
        return self._http.raw

    @property
    def policy(self) -> LoginPolicy:
        return self._policy

    def login(self, username: str, password: str) -> None:
        """登录；网络错误按策略重试，认证错误立即抛出。"""
        last_error: Optional[NetworkError] = None
        for attempt in range(1, self._policy.attempts + 1):
            try:
                self._login_once(username, password)
                return
            except NetworkError as exc:
                last_error = exc
                if not exc.retryable or attempt >= self._policy.attempts:
                    break
                delay = self._policy.retry_delay(attempt, self._rng)
                self._log(
                    LOG_WARNING,
                    "网络异常，%.1f 秒后重试（%d/%d）：%s"
                    % (delay, attempt, self._policy.attempts, exc.message),
                )
                self._sleep(delay)
        if last_error is not None:
            raise last_error

    def _login_once(self, username: str, password: str) -> None:
        """复刻脚本登录流程：prelogin → SSO 登录 → 跟随重定向。"""
        code_retries = 0
        while True:
            response = self._http.get(PRELOGIN_URL)
            status = getattr(response, "status_code", 200)
            if status in RETRYABLE_STATUS_CODES:
                raise NetworkError(
                    "预登录接口暂时不可用（HTTP %s）" % status,
                    retryable=True,
                )
            self._clock_skew_seconds = self._server_clock_skew(response)
            if abs(self._clock_skew_seconds) >= CLOCK_SKEW_LIMIT_SECONDS:
                self._log(
                    LOG_WARNING,
                    "系统时间与服务器相差 %d 分钟，可能影响登录"
                    % (abs(self._clock_skew_seconds) // 60),
                )
            location = response.headers.get("Location")
            if not location:
                raise PlatformChangedError("预登录未返回跳转地址")

            params = {}
            query = location.split("?", 1)[1] if "?" in location else location
            for part in query.split("&"):
                key, _, value = part.partition("=")
                if value:
                    params.setdefault(key, value)
            code_challenge = params.get("code_challenge", "")
            state = params.get("state", "")
            if not code_challenge or not state:
                if platform.LOGIN_CALLBACK_MARKER in location.lower():
                    # 上一轮登录已在服务端建立会话（常见于回调跳转超时后重试），
                    # 此时 prelogin 直接跳回 loginret，不再下发授权参数。
                    self._log(LOG_SUCCESS, "登录成功（会话已存在）")
                    return
                raise PlatformChangedError("预登录跳转参数缺失")

            rturl = (
                platform.AUTHORIZE_CALLBACK_PATH + "?client_id=welearn_web"
                "&redirect_uri=" + platform.AUTHORIZE_REDIRECT_URI +
                "&response_type=code&scope=openid%20profile%20email%20phone%20address"
                "&code_challenge=" + code_challenge + "&code_challenge_method=S256"
                "&state=" + state + "&x-client-SKU=ID_NET472&x-client-ver=6.32.1.0"
            )

            self._log(LOG_INFO, "登录中...")
            while True:
                encoded, timestamp = generate_cipher_text(password)
                form_data = {
                    "rturl": rturl,
                    "account": username,
                    "pwd": str(encoded),
                    "ts": str(timestamp),
                }
                response = self._http.post(LOGIN_URL, data=form_data)
                status = getattr(response, "status_code", 200)
                if status in RETRYABLE_STATUS_CODES:
                    raise NetworkError(
                        "登录接口暂时不可用（HTTP %s）" % status,
                        retryable=True,
                    )

                try:
                    payload = response.json()
                except Exception as exc:
                    raise PlatformChangedError("登录响应不是有效 JSON") from exc
                if not isinstance(payload, dict):
                    raise PlatformChangedError("登录响应结构变化")

                code = payload.get("code", -1)
                if code == -1:
                    extra_check = payload.get("extraCheck")
                    message = str(payload.get("msg") or "").strip()
                    if extra_check is not None:
                        raise PlatformChangedError("登录需要额外验证，请稍后重试")
                    if message:
                        raise PlatformChangedError("登录接口返回：%s" % message)
                    code_retries += 1
                    if code_retries > self._policy.code_retry_limit:
                        raise NetworkError(
                            "登录接口连续返回 code=-1，已停止重试"
                            + self._clock_skew_hint(),
                            retryable=False,
                        )
                    delay = self._policy.code_delay(code_retries, self._rng)
                    self._log(
                        LOG_WARNING,
                        "登录接口返回 -1，%.1f 秒后重试（%d/%d）"
                        % (delay, code_retries, self._policy.code_retry_limit),
                    )
                    self._sleep(delay)
                    continue
                if code == 1:
                    raise AuthError("账号或密码错误")

                data = payload.get("data")
                if data is None:
                    raise PlatformChangedError("登录响应缺少跳转地址")
                data = str(data)
                if data.startswith("http://") or data.startswith("https://"):
                    next_url = data
                else:
                    next_url = platform.SSO_CALLBACK_PREFIX + data

                while True:
                    follow = self._http.get(next_url)
                    if follow.status_code in REDIRECT_STATUS:
                        target = follow.headers.get("Location")
                        if not target:
                            break
                        self._debug("Redirecting to: %s (status: %s)" % (target, follow.status_code))
                        next_url = urljoin(next_url, target)
                    else:
                        break

                if code == 0:
                    self._log(LOG_SUCCESS, "登录成功")
                    return

                self._debug(".")

    @staticmethod
    def _server_clock_skew(response: Any) -> int:
        """返回本机时间减服务器 Date 头的秒数；无法解析时返回 0。"""
        headers = getattr(response, "headers", None) or {}
        raw = headers.get("Date") or headers.get("date")
        if not raw:
            return 0
        try:
            server = parsedate_to_datetime(str(raw))
        except (TypeError, ValueError, OverflowError):
            return 0
        if server is None:
            return 0
        if server.tzinfo is None:
            server = server.replace(tzinfo=timezone.utc)
        return int((datetime.now(timezone.utc) - server).total_seconds())

    def _clock_skew_hint(self) -> str:
        if abs(self._clock_skew_seconds) < CLOCK_SKEW_LIMIT_SECONDS:
            return ""
        minutes = abs(self._clock_skew_seconds) // 60
        direction = "快" if self._clock_skew_seconds > 0 else "慢"
        return "；本机时间比服务器%s %d 分钟，请校准后重试" % (direction, minutes)

    def _log(self, level: str, message: str) -> None:
        self._emit(LogEvent(level=level, source="登录", message=message))

    def _debug(self, message: str) -> None:
        self._emit(LogEvent(level=LOG_DEBUG, source="登录", message=message))
