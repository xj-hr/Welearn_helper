"""HTTP 基础设施：会话工厂、登录加密与统一异常包装。"""

from __future__ import annotations

import base64
import inspect
import time
from typing import Any, Callable, Optional, Tuple

import tls_client

from .errors import NetworkError, PlatformChangedError
from .platform import PRELOGIN_URL, LOGIN_URL, SSO_HOST

REDIRECT_STATUS = (301, 302, 303, 307, 308)
RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)
LOGIN_TIMEOUT_SECONDS = 15.0
BUSINESS_TIMEOUT_SECONDS = 10.0
DEFAULT_TIMEOUT_SECONDS = LOGIN_TIMEOUT_SECONDS

LOGIN_PAGE_MARKER = "idsvr/account/login"


def create_session() -> tls_client.Session:
    return tls_client.Session(client_identifier="chrome_120", debug=False)


def to_hex_byte_array(byte_array: bytes) -> str:
    return "".join(["{:02x}".format(byte) for byte in byte_array])


def generate_cipher_text(password: str) -> Tuple[str, int]:
    """与脚本完全一致的登录密码加密（时间戳 + base64）。"""
    t0 = int(round(time.time() * 1000))
    payload = password.encode("utf-8")
    value = (t0 >> 16) & 0xFF
    for byte in payload:
        value ^= byte
    remainder = value % 100
    t1 = int(t0 / 100) * 100 + remainder
    hex_text = to_hex_byte_array(payload)
    raw = "{}*{}".format(t1, hex_text).encode("utf-8")
    encoded = base64.b64encode(raw).decode("utf-8")
    return encoded, t1


def _detect_timeout_keyword(session: Any) -> str:
    """tls_client 1.0.1 只接受 timeout_seconds，2.0.0 两者都接受。"""
    execute = getattr(session, "execute_request", None)
    if execute is not None:
        try:
            parameters = inspect.signature(execute).parameters
        except (TypeError, ValueError):
            parameters = {}
        if "timeout_seconds" in parameters:
            return "timeout_seconds"
        if "timeout" in parameters:
            return "timeout"
    return "timeout"


def _looks_like_login(response: Any) -> bool:
    """判断响应是否被平台重定向到登录页（会话失效的保守特征）。"""
    status = getattr(response, "status_code", 0)
    headers = getattr(response, "headers", None) or {}
    location = str(headers.get("Location") or "").lower()
    if status in REDIRECT_STATUS and (
        "login" in location or SSO_HOST in location
    ):
        return True
    text = getattr(response, "text", "") or ""
    return LOGIN_PAGE_MARKER in text.lower()


class HttpClient:
    """薄封装：统一超时、有界重试，并将请求异常转换为 NetworkError。

    ``reauth`` 用于会话失效恢复：检测到登录页响应时调用一次，返回新会话后
    重试原请求；重登次数由 ``reauth_limit`` 限制，避免循环登录。
    """

    def __init__(
        self,
        session: Any,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        retry_attempts: int = 0,
        retry_delay: float = 0.5,
        reauth: Optional[Callable[[], Any]] = None,
        reauth_limit: int = 1,
        retry_statuses: Tuple[int, ...] = RETRYABLE_STATUS_CODES,
    ) -> None:
        self._session = session
        self._timeout = timeout
        self._retry_attempts = max(0, int(retry_attempts))
        self._retry_delay = max(0.0, float(retry_delay))
        self._reauth = reauth
        self._reauth_limit = max(0, int(reauth_limit))
        self._retry_statuses = tuple(int(code) for code in retry_statuses)
        self._timeout_keyword = _detect_timeout_keyword(session)

    @property
    def raw(self) -> Any:
        return self._session

    @property
    def timeout(self) -> float:
        return self._timeout

    @property
    def reauth_remaining(self) -> int:
        return self._reauth_limit

    @property
    def retry_attempts(self) -> int:
        return self._retry_attempts

    @property
    def retry_delay(self) -> float:
        return self._retry_delay

    def _send(self, method: str, url: str, kwargs: Any) -> Any:
        attempts = self._retry_attempts + 1
        last_error: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                response = getattr(self._session, method)(url, **kwargs)
            except Exception as exc:
                last_error = exc
                if attempt + 1 >= attempts:
                    break
                if self._retry_delay:
                    time.sleep(self._retry_delay)
                continue
            status = getattr(response, "status_code", 0)
            if (
                method == "get"
                and status in self._retry_statuses
            ):
                if attempt + 1 >= attempts:
                    if attempts > 1:
                        raise NetworkError(
                            "%s %s 失败：HTTP %s" % (method.upper(), url, status)
                        )
                    return response
                if self._retry_delay:
                    time.sleep(self._retry_delay)
                continue
            return response
        raise NetworkError(
            "%s %s 失败：%s" % (method.upper(), url, last_error)
        ) from last_error

    def get_json(
        self,
        url: str,
        action: str,
        diagnose: Callable[[Any], str],
        precheck: Optional[Callable[[Any], None]] = None,
        **kwargs: Any,
    ) -> Tuple[Any, dict]:
        """GET 幂等请求的 JSON 解析重试；解析失败按重试次数重发。"""
        attempts = max(1, self._retry_attempts + 1)
        last_error: Optional[Exception] = None
        last_response: Any = None
        for attempt in range(attempts):
            response = self.get(url, **kwargs)
            last_response = response
            if precheck is not None:
                precheck(response)
            try:
                payload = response.json()
            except Exception as exc:
                last_error = exc
                if attempt + 1 >= attempts:
                    break
                if self._retry_delay:
                    time.sleep(self._retry_delay)
                continue
            if not isinstance(payload, dict):
                raise PlatformChangedError(
                    "%s 响应结构变化（%s）" % (action, diagnose(response))
                )
            return response, payload
        raise PlatformChangedError(
            "%s 响应不是有效 JSON（%s）"
            % (action, diagnose(last_response))
        ) from last_error

    def _apply_timeout(self, kwargs: Any) -> None:
        if self._timeout_keyword == "timeout_seconds":
            kwargs.pop("timeout", None)
            kwargs.setdefault("timeout_seconds", int(self._timeout))
        else:
            kwargs.pop("timeout_seconds", None)
            kwargs.setdefault("timeout", self._timeout)

    def _request(self, method: str, url: str, kwargs: Any) -> Any:
        self._apply_timeout(kwargs)
        while True:
            response = self._send(method, url, kwargs)
            if (
                self._reauth is None
                or self._reauth_limit <= 0
                or not _looks_like_login(response)
            ):
                return response
            self._reauth_limit -= 1
            session = self._reauth()
            if session is not None:
                self._session = session
                self._timeout_keyword = _detect_timeout_keyword(session)
                self._apply_timeout(kwargs)

    def get(self, url: str, **kwargs: Any) -> Any:
        return self._request("get", url, kwargs)

    def post(self, url: str, **kwargs: Any) -> Any:
        return self._request("post", url, kwargs)
