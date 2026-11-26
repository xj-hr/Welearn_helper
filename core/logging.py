"""可选文件日志：落盘到用户目录，写入前脱敏。

密码不经过本模块；调用方只传日志文案与用户名。
默认不创建日志；入口显式调用 ``setup_file_logging`` 后才写入。
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

LOGGER_NAME = "welearn"
MAX_TEXT_LENGTH = 500

_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "success": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


def default_log_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if os.name == "nt" and appdata:
        return Path(appdata) / "WelearnHelper" / "logs"
    state_home = os.environ.get("XDG_STATE_HOME")
    if state_home:
        return Path(state_home) / "WelearnHelper" / "logs"
    return Path.home() / ".local" / "state" / "WelearnHelper" / "logs"


def setup_file_logging(
    log_dir: Optional[Path] = None, level: int = logging.INFO
) -> Path:
    """启用当日文件日志并返回路径；重复调用复用同一 handler。"""
    directory = Path(log_dir) if log_dir else default_log_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (datetime.now().strftime("%Y%m%d") + ".log")

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename) == path:
            return path

    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return path


def mask_username(username: str) -> str:
    name = (username or "").strip()
    if not name:
        return "未配置"
    if len(name) <= 3:
        return "***"
    return name[0] + "***" + name[-1]


def mask_text(text: str, username: str = "") -> str:
    value = str(text)
    name = (username or "").strip()
    if name:
        value = value.replace(name, mask_username(name))
    return value[:MAX_TEXT_LENGTH]


def log_line(level: str, source: str, message: str, username: str = "") -> None:
    """写入一条脱敏日志；未启用文件日志时为空操作。"""
    logger = logging.getLogger(LOGGER_NAME)
    if not logger.handlers:
        return
    logger.log(
        _LEVELS.get(level, logging.INFO),
        "%s %s",
        source,
        mask_text(message, username),
    )
