"""异常体系：core 只抛异常，退出码由入口层映射。"""

from __future__ import annotations

from typing import Optional


class WelearnError(Exception):
    """所有业务异常的基类。"""

    code = "WELEARN_ERROR"
    retryable = False

    def __init__(self, message: str = "", retryable: Optional[bool] = None) -> None:
        super().__init__(message)
        self.message = message
        if retryable is not None:
            self.retryable = retryable


class ConfigError(WelearnError):
    """配置缺失或非法。对应 sidecar 退出码 2。"""

    code = "CONFIG_INVALID"


class AuthError(WelearnError):
    """账号或密码错误。对应 sidecar 退出码 3。"""

    code = "LOGIN_FAILED"


class NetworkError(WelearnError):
    """请求异常或超时。对应 sidecar 退出码 4。"""

    code = "NETWORK_ERROR"
    retryable = True


class PlatformChangedError(WelearnError):
    """平台响应结构或业务状态异常。对应 sidecar 退出码 4。"""

    code = "PLATFORM_CHANGED"


class SecurityCheckError(PlatformChangedError):
    """平台要求验证码或安全验证，任务应停止。"""

    code = "SECURITY_CHECK"


class CancelledError(WelearnError):
    """任务被取消。对应 sidecar 退出码 5。"""

    code = "CANCELLED"
