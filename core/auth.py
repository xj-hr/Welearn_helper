"""登录：单次会话，失败以异常表达。"""

from __future__ import annotations

from typing import Any, Optional

from .errors import AuthError, PlatformChangedError
from .events import EventSink, LOG_DEBUG, LOG_INFO, LOG_SUCCESS, LogEvent, noop_sink
from .http import LOGIN_URL, PRELOGIN_URL, REDIRECT_STATUS, HttpClient, generate_cipher_text


class WelearnSession:
    def __init__(self, http: HttpClient, emit: Optional[EventSink] = None) -> None:
        self._http = http
        self._emit = emit or noop_sink

    @property
    def raw(self) -> Any:
        return self._http.raw

    def login(self, username: str, password: str) -> None:
        """复刻脚本登录流程：prelogin → SSO 登录 → 跟随重定向。"""
        while True:
            response = self._http.get(PRELOGIN_URL)
            location = response.headers.get("Location")
            if not location:
                raise PlatformChangedError("预登录未返回跳转地址")

            parts = location.split("&")
            try:
                code_challenge = parts[4].split("=")[1]
                state = parts[6].split("=")[1]
            except IndexError as exc:
                raise PlatformChangedError("预登录跳转参数格式变化") from exc

            rturl = (
                "/connect/authorize/callback?client_id=welearn_web"
                "&redirect_uri=https%3A%2F%2Fwelearn.sflep.com%2Fsignin-sflep"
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

                try:
                    payload = response.json()
                except Exception as exc:
                    raise PlatformChangedError("登录响应不是有效 JSON") from exc
                if not isinstance(payload, dict):
                    raise PlatformChangedError("登录响应结构变化")

                code = payload.get("code", -1)
                if code == -1:
                    continue
                if code == 1:
                    raise AuthError("账号或密码错误")

                data = payload.get("data")
                if data is None:
                    raise PlatformChangedError("登录响应缺少跳转地址")
                next_url = "https://sso.sflep.com/idsvr" + str(data)

                while True:
                    follow = self._http.get(next_url)
                    if follow.status_code in REDIRECT_STATUS:
                        target = follow.headers.get("Location")
                        if not target:
                            break
                        self._debug("Redirecting to: %s (status: %s)" % (target, follow.status_code))
                        next_url = target
                    else:
                        break

                if code == 0:
                    self._log(LOG_SUCCESS, "登录成功")
                    return

                self._debug(".")

    def _log(self, level: str, message: str) -> None:
        self._emit(LogEvent(level=level, source="登录", message=message))

    def _debug(self, message: str) -> None:
        self._emit(LogEvent(level=LOG_DEBUG, source="登录", message=message))
