"""HTTP 基础设施：会话工厂、登录加密与统一异常包装。"""

from __future__ import annotations

import base64
import time
from typing import Any, Optional, Tuple

import tls_client

from .errors import NetworkError

PRELOGIN_URL = (
    "https://welearn.sflep.com/user/prelogin.aspx"
    "?loginret=http://welearn.sflep.com/user/loginredirect.aspx"
)
LOGIN_URL = "https://sso.sflep.com/idsvr/account/login"
REDIRECT_STATUS = (301, 302, 303, 307, 308)
DEFAULT_TIMEOUT_SECONDS = 15.0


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


class HttpClient:
    """薄封装：统一超时、有界重试，并将请求异常转换为 NetworkError。"""

    def __init__(
        self,
        session: Any,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        retry_attempts: int = 0,
        retry_delay: float = 0.5,
    ) -> None:
        self._session = session
        self._timeout = timeout
        self._retry_attempts = max(0, int(retry_attempts))
        self._retry_delay = max(0.0, float(retry_delay))

    @property
    def raw(self) -> Any:
        return self._session

    @property
    def timeout(self) -> float:
        return self._timeout

    def _request(self, method: str, url: str, kwargs: Any) -> Any:
        kwargs.setdefault("timeout", self._timeout)
        attempts = self._retry_attempts + 1
        last_error: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                return getattr(self._session, method)(url, **kwargs)
            except Exception as exc:
                last_error = exc
                if attempt + 1 >= attempts:
                    break
                if self._retry_delay:
                    time.sleep(self._retry_delay)
        raise NetworkError(
            "%s %s 失败：%s" % (method.upper(), url, last_error)
        ) from last_error

    def get(self, url: str, **kwargs: Any) -> Any:
        return self._request("get", url, kwargs)

    def post(self, url: str, **kwargs: Any) -> Any:
        return self._request("post", url, kwargs)
