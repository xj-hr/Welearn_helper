"""按账号与任务类型记录本地执行结果（不保存密码）。

记录键为 ``用户名 -> "课程id:单元:任务类型"``，用于：
- 章节列表区分「平台已完成」与「本类型已执行」；
- 「跳过已完成章节」按当前任务类型判定；
- 切换任务类型时恢复该类型的勾选与跳过开关；
- 摘要与队列展示该类型上次执行结果。
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None

try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None

from .settings import _reject_json_constant, backup_corrupt_file, default_config_dir

HISTORY_FILENAME = "history.json"
MAX_RECORDS_PER_ACCOUNT = 200
MAX_IDS_PER_RECORD = 5000

_LOCKS: Dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _path_lock(path: Path) -> threading.RLock:
    key = str(Path(path).resolve())
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock


@contextlib.contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    """跨进程写锁；平台不支持或目录不可写时退化为进程内锁。"""
    descriptor = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = path.with_name(path.name + ".lock")
        descriptor = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o600)
        if fcntl is not None:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        elif msvcrt is not None:  # pragma: no cover - Windows
            if os.fstat(descriptor).st_size == 0:
                os.write(descriptor, b"\0")
            os.lseek(descriptor, 0, os.SEEK_SET)
            msvcrt.locking(descriptor, msvcrt.LK_LOCK, 1)
    except OSError:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
            descriptor = None
    try:
        yield
    finally:
        if descriptor is not None:
            try:
                if fcntl is not None:
                    fcntl.flock(descriptor, fcntl.LOCK_UN)
                elif msvcrt is not None:  # pragma: no cover - Windows
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            try:
                os.close(descriptor)
            except OSError:
                pass


def default_history_path() -> Path:
    return default_config_dir() / HISTORY_FILENAME


def record_key(course_id: str, unit_index: int, mode: str) -> str:
    return "%s:%d:%s" % (str(course_id), int(unit_index), str(mode))


@dataclass
class TaskRecord:
    executed_ids: List[str] = field(default_factory=list)
    selected_ids: List[str] = field(default_factory=list)
    selection_saved: bool = False
    skip_completed: bool = True
    succeeded: int = 0
    failed: int = 0
    updated_at: str = ""
    has_run: bool = False

    def has_result(self) -> bool:
        return self.has_run


@dataclass
class History:
    accounts: Dict[str, Dict[str, TaskRecord]] = field(default_factory=dict)


def _clean_ids(raw: Any) -> List[str]:
    if not isinstance(raw, list):
        return []
    cleaned: List[str] = []
    for item in raw:
        value = str(item).strip()
        if value and value not in cleaned:
            cleaned.append(value)
        if len(cleaned) >= MAX_IDS_PER_RECORD:
            break
    return cleaned


def _record_from_dict(raw: Any) -> Optional[TaskRecord]:
    if not isinstance(raw, dict):
        return None
    try:
        succeeded = max(0, int(raw.get("succeeded") or 0))
        failed = max(0, int(raw.get("failed") or 0))
    except (TypeError, ValueError, OverflowError):
        succeeded, failed = 0, 0
    return TaskRecord(
        executed_ids=_clean_ids(raw.get("executed_ids")),
        selected_ids=_clean_ids(raw.get("selected_ids")),
        selection_saved=bool(raw.get("selection_saved", False)),
        skip_completed=bool(raw.get("skip_completed", True)),
        succeeded=succeeded,
        failed=failed,
        updated_at=str(raw.get("updated_at") or ""),
        has_run=bool(raw.get("has_run", False)),
    )


def _load(path: Path) -> History:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return History()
    except UnicodeDecodeError:
        backup_corrupt_file(path, "执行记录")
        return History()
    try:
        payload = json.loads(text, parse_constant=_reject_json_constant)
    except ValueError:
        backup_corrupt_file(path, "执行记录")
        return History()
    if not isinstance(payload, dict):
        return History()

    history = History()
    accounts = payload.get("accounts")
    if not isinstance(accounts, dict):
        return history
    for username, records in accounts.items():
        name = str(username).strip()
        if not name or not isinstance(records, dict):
            continue
        cleaned: Dict[str, TaskRecord] = {}
        for key, raw in records.items():
            record = _record_from_dict(raw)
            if record is not None:
                cleaned[str(key)] = record
        if cleaned:
            history.accounts[name] = cleaned
    return history


def _save(history: History, path: Path) -> None:
    payload = {
        "version": 1,
        "accounts": {
            username: {
                key: {
                    "executed_ids": record.executed_ids,
                    "selected_ids": record.selected_ids,
                    "selection_saved": record.selection_saved,
                    "skip_completed": record.skip_completed,
                    "succeeded": record.succeeded,
                    "failed": record.failed,
                    "updated_at": record.updated_at,
                    "has_run": record.has_run,
                }
                for key, record in records.items()
            }
            for username, records in history.accounts.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=".history-", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def _now() -> str:
    return datetime.now().isoformat(timespec="microseconds")


class HistoryStore:
    """history.json 的读写入口：按账号隔离，写入失败不影响 UI。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path is not None else default_history_path()
        self.history = _load(self.path)

    def reload(self) -> None:
        """其他进程或执行器写入后重新读取。"""
        with _path_lock(self.path):
            self.history = _load(self.path)

    @contextlib.contextmanager
    def _locked_history(self) -> Iterator[None]:
        """写前重新读取并在进程内/跨进程锁内合并保存，避免旧快照覆盖。"""
        with _path_lock(self.path):
            with _file_lock(self.path):
                self.history = _load(self.path)
                yield

    def get(
        self, username: str, course_id: str, unit_index: int, mode: str
    ) -> Optional[TaskRecord]:
        name = (username or "").strip()
        if not name:
            return None
        records = self.history.accounts.get(name)
        if not records:
            return None
        return records.get(record_key(course_id, unit_index, mode))

    def remember_selection(
        self,
        username: str,
        course_id: str,
        unit_index: int,
        mode: str,
        selected_ids: List[str],
        skip_completed: bool,
    ) -> Optional[TaskRecord]:
        name = (username or "").strip()
        if not name or not str(course_id):
            return None
        with self._locked_history():
            record = self._ensure(name, course_id, unit_index, mode)
            record.selected_ids = _clean_ids(list(selected_ids))
            record.selection_saved = True
            record.skip_completed = bool(skip_completed)
            self._touch(name, record)
            return record

    def remember_result(
        self,
        username: str,
        course_id: str,
        unit_index: int,
        mode: str,
        executed_ids: List[str],
        succeeded: int,
        failed: int,
    ) -> Optional[TaskRecord]:
        name = (username or "").strip()
        if not name or not str(course_id):
            return None
        with self._locked_history():
            record = self._ensure(name, course_id, unit_index, mode)
            merged = list(record.executed_ids)
            for chapter_id in _clean_ids(list(executed_ids)):
                if chapter_id not in merged:
                    merged.append(chapter_id)
            record.executed_ids = merged[:MAX_IDS_PER_RECORD]
            record.succeeded = max(0, int(succeeded))
            record.failed = max(0, int(failed))
            record.has_run = True
            self._touch(name, record)
            return record

    def _ensure(
        self, username: str, course_id: str, unit_index: int, mode: str
    ) -> TaskRecord:
        records = self.history.accounts.setdefault(username, {})
        key = record_key(course_id, unit_index, mode)
        record = records.get(key)
        if record is None:
            record = TaskRecord()
            records[key] = record
        return record

    def _touch(self, username: str, record: TaskRecord) -> None:
        record.updated_at = _now()
        self._prune(username)
        try:
            _save(self.history, self.path)
        except OSError:
            pass

    def _prune(self, username: str) -> None:
        records = self.history.accounts.get(username)
        if not records or len(records) <= MAX_RECORDS_PER_ACCOUNT:
            return
        ordered = sorted(
            records.items(), key=lambda item: item[1].updated_at or "", reverse=True
        )
        self.history.accounts[username] = dict(ordered[:MAX_RECORDS_PER_ACCOUNT])
