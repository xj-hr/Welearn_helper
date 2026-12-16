"""本地非敏感配置：账号用户名、上次选择与参数。

密码永不写入本文件；调用方只保存用户名与任务参数。
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import RangeParam
from .logging import log_line

APP_DIR_NAME = "WelearnHelper"
SETTINGS_FILENAME = "settings.json"
MAX_USERNAMES = 10


def _reject_json_constant(value: str) -> None:
    """拒绝 NaN/Infinity 等非标准 JSON 数值，按损坏文件处理。"""
    raise ValueError("非法 JSON 数值：%s" % value)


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


def backup_corrupt_file(path: Path, source: str) -> Optional[Path]:
    """将损坏的 JSON 文件改名保留；成功返回备份路径。"""
    if not path.exists():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = path.with_name(path.name + ".corrupt-" + stamp + ".bak")
    try:
        os.replace(str(path), str(target))
    except OSError:
        return None
    log_line("warning", source, "文件损坏，已备份到 %s" % target)
    return target


def _config_dir_candidates() -> List[Path]:
    candidates = [default_config_dir()]
    local = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and local:
        candidates.append(Path(local) / APP_DIR_NAME)
    candidates.append(Path(tempfile.gettempdir()) / APP_DIR_NAME)

    unique: List[Path] = []
    seen = set()
    for item in candidates:
        key = str(item)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _is_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=str(directory), prefix=".write-", delete=True
        ):
            pass
        return True
    except OSError:
        return False


def resolve_config_dir() -> Path:
    """返回第一个可写的配置目录；全部不可写时返回默认路径。"""
    for candidate in _config_dir_candidates():
        if _is_writable(candidate):
            return candidate
    return default_config_dir()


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
        except (TypeError, ValueError, OverflowError):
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
    except (TypeError, ValueError, OverflowError):
        settings.last_unit_index = 0

    settings.accuracy = _range_from_dict(raw.get("accuracy"), settings.accuracy)
    settings.duration = _range_from_dict(raw.get("duration"), settings.duration)
    return settings


def load_settings(path: Optional[Path] = None) -> AppSettings:
    target = Path(path) if path is not None else default_settings_path()
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return AppSettings()
    except UnicodeDecodeError:
        backup_corrupt_file(target, "配置")
        return AppSettings()
    try:
        raw = json.loads(text, parse_constant=_reject_json_constant)
    except ValueError:
        backup_corrupt_file(target, "配置")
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
