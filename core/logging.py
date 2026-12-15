"""可选文件日志：落盘到用户目录，写入前脱敏。

密码不经过本模块；调用方只传日志文案与用户名。
默认不创建日志；入口显式调用 ``setup_file_logging`` 后才写入。
"""

from __future__ import annotations

import logging
import os
import tempfile
import traceback
from datetime import datetime
from pathlib import Path
from typing import List, Optional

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


def _log_dir_candidates() -> List[Path]:
    candidates = [default_log_dir()]
    local = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and local:
        candidates.append(Path(local) / "WelearnHelper" / "logs")
    candidates.append(Path(tempfile.gettempdir()) / "WelearnHelper" / "logs")

    unique: List[Path] = []
    seen = set()
    for item in candidates:
        key = str(item)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _setup_in(directory: Path, level: int) -> Path:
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


def setup_file_logging(
    log_dir: Optional[Path] = None, level: int = logging.INFO
) -> Path:
    """启用当日文件日志并返回路径；重复调用复用同一 handler。

    未指定目录时按用户目录、LOCALAPPDATA、临时目录顺序尝试。
    """
    candidates = [Path(log_dir)] if log_dir is not None else _log_dir_candidates()
    last_error: Optional[OSError] = None
    for directory in candidates:
        try:
            return _setup_in(directory, level)
        except OSError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    raise OSError("无法创建日志目录")


def setup_file_logging_safe(
    log_dir: Optional[Path] = None, level: int = logging.INFO
) -> Optional[Path]:
    """启用文件日志；全部候选目录不可写时返回 None，不阻断启动。"""
    try:
        return setup_file_logging(log_dir, level)
    except OSError:
        return None


def get_log_path() -> Optional[Path]:
    """返回当前文件日志路径；未启用时返回 None。"""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler):
            return Path(handler.baseFilename)
    return None


def log_exception(source: str, exc_info) -> None:
    """写入未捕获异常栈；未启用文件日志时为空操作。"""
    logger = logging.getLogger(LOGGER_NAME)
    if not logger.handlers:
        return
    detail = "".join(traceback.format_exception(*exc_info))
    logger.error("%s %s", source, detail[:4000])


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
