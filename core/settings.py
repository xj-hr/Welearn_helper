"""本地非敏感配置：账号用户名、上次选择与参数。

密码永不写入本文件；调用方只保存用户名与任务参数。
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import RangeParam

APP_DIR_NAME = "WelearnHelper"
SETTINGS_FILENAME = "settings.json"
MAX_USERNAMES = 10


def default_config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if os.name == "nt" and appdata:
        return Path(appdata) / APP_DIR_NAME
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config:
        return Path(xdg_config) / APP_DIR_NAME
    return Path.home() / ".config" / APP_DIR_NAME


def default_settings_path() -> Path:
    return default_config_dir() / SETTINGS_FILENAME


@dataclass
class AppSettings:
    usernames: List[str] = field(default_factory=list)
    last_username: str = ""
    last_mode: str = "accuracy"
    last_course_id: str = ""
    last_unit_index: int = 0
    accuracy: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=100, minimum=70, maximum=100)
    )
    duration: RangeParam = field(
        default_factory=lambda: RangeParam(mode="fixed", fixed=30, minimum=10, maximum=30)
    )

    def remember_username(self, username: str) -> None:
        name = (username or "").strip()
        if not name:
            return
        self.usernames = [item for item in self.usernames if item != name]
        self.usernames.insert(0, name)
        del self.usernames[MAX_USERNAMES:]
        self.last_username = name


def _range_to_dict(param: RangeParam) -> Dict[str, Any]:
    return {
        "mode": param.mode,
        "fixed": param.fixed,
        "min": param.minimum,
        "max": param.maximum,
    }


def _range_from_dict(raw: Any, default: RangeParam) -> RangeParam:
    if not isinstance(raw, dict):
        return default

    def to_int(key: str, fallback: int) -> int:
        try:
            return int(raw.get(key, fallback))
        except (TypeError, ValueError):
            return fallback

    return RangeParam(
        mode="random" if raw.get("mode") == "random" else "fixed",
        fixed=to_int("fixed", default.fixed),
        minimum=to_int("min", default.minimum),
        maximum=to_int("max", default.maximum),
    )


def _from_dict(raw: Any) -> AppSettings:
    settings = AppSettings()
    if not isinstance(raw, dict):
        return settings

    usernames = raw.get("usernames")
    if isinstance(usernames, list):
        cleaned: List[str] = []
        for item in usernames:
            name = str(item).strip()
            if name and name not in cleaned:
                cleaned.append(name)
        settings.usernames = cleaned[:MAX_USERNAMES]

    settings.last_username = str(raw.get("last_username") or "").strip()
    if settings.last_username and settings.last_username not in settings.usernames:
        settings.usernames.insert(0, settings.last_username)
        del settings.usernames[MAX_USERNAMES:]

    mode = raw.get("last_mode")
    if mode in ("accuracy", "time"):
        settings.last_mode = mode

    settings.last_course_id = str(raw.get("last_course_id") or "").strip()
    try:
        settings.last_unit_index = max(0, int(raw.get("last_unit_index") or 0))
    except (TypeError, ValueError):
        settings.last_unit_index = 0

    settings.accuracy = _range_from_dict(raw.get("accuracy"), settings.accuracy)
    settings.duration = _range_from_dict(raw.get("duration"), settings.duration)
    return settings


def load_settings(path: Optional[Path] = None) -> AppSettings:
    target = Path(path) if path is not None else default_settings_path()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return AppSettings()
    return _from_dict(raw)


def save_settings(settings: AppSettings, path: Optional[Path] = None) -> Path:
    target = Path(path) if path is not None else default_settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "usernames": list(settings.usernames),
        "last_username": settings.last_username,
        "last_mode": settings.last_mode,
        "last_course_id": settings.last_course_id,
        "last_unit_index": settings.last_unit_index,
        "accuracy": _range_to_dict(settings.accuracy),
        "duration": _range_to_dict(settings.duration),
    }

    descriptor, temp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=".settings-", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        os.replace(temp_name, target)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return target
