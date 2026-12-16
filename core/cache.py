"""课程列表本地缓存。

仅在刷新失败时用于展示上次成功加载的课程；缓存课程不可直接启动任务。
按账号哈希分文件存储，不保存密码或会话信息。
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .settings import _reject_json_constant, default_config_dir

CACHE_VERSION = 1
MAX_AGE_DAYS = 7


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _account_key(username: str) -> str:
    return hashlib.sha256((username or "").strip().encode("utf-8")).hexdigest()[:16]


class CourseCache:
    def __init__(self, directory: Optional[Path] = None) -> None:
        self.directory = (
            Path(directory) if directory is not None else default_config_dir() / "cache"
        )

    def _path(self, username: str) -> Path:
        return self.directory / ("courses-%s.json" % _account_key(username))

    def save(self, username: str, courses: List[Dict[str, Any]]) -> None:
        name = (username or "").strip()
        if not name:
            return
        payload = {
            "version": CACHE_VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "courses": [
                {
                    "id": str(item.get("id") or ""),
                    "name": str(item.get("name") or ""),
                    "percent": _to_int(item.get("percent"), 0),
                }
                for item in courses
                if isinstance(item, dict)
            ],
        }
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            descriptor, temp_name = tempfile.mkstemp(
                dir=str(self.directory), prefix=".courses-", suffix=".tmp"
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, ensure_ascii=False, indent=2)
                os.replace(temp_name, self._path(name))
            except Exception:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
                raise
        except OSError:
            pass

    def load(
        self, username: str, max_age_days: int = MAX_AGE_DAYS
    ) -> Optional[Tuple[List[Dict[str, Any]], str]]:
        name = (username or "").strip()
        if not name:
            return None
        try:
            payload = json.loads(
                self._path(name).read_text(encoding="utf-8"),
                parse_constant=_reject_json_constant,
            )
        except (OSError, ValueError):
            return None
        if not isinstance(payload, dict) or payload.get("version") != CACHE_VERSION:
            return None

        saved_at = str(payload.get("saved_at") or "")
        try:
            saved = datetime.fromisoformat(saved_at)
        except ValueError:
            return None
        if datetime.now() - saved > timedelta(days=max_age_days):
            return None

        courses = payload.get("courses")
        if not isinstance(courses, list):
            return None
        cleaned: List[Dict[str, Any]] = []
        for item in courses:
            if not isinstance(item, dict):
                continue
            course_id = str(item.get("id") or "").strip()
            if not course_id:
                continue
            cleaned.append(
                {
                    "id": course_id,
                    "name": str(item.get("name") or ""),
                    "percent": _to_int(item.get("percent"), 0),
                }
            )
        if not cleaned:
            return None
        return cleaned, saved_at
