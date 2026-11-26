"""取消与暂停令牌。

取消可由任意线程触发，执行侧在每个检查点调用 ``raise_if_cancelled``；
暂停只在章节边界检查，避免打断正在进行的请求。
"""

from __future__ import annotations

import asyncio
import threading
import time

from .errors import CancelledError


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise CancelledError("任务已取消")


class PauseGate:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._paused = False

    def request_pause(self) -> None:
        with self._lock:
            self._paused = True

    def request_resume(self) -> None:
        with self._lock:
            self._paused = False

    @property
    def paused(self) -> bool:
        with self._lock:
            return self._paused


async def wait_at_boundary(
    pause: PauseGate,
    cancel: CancelToken,
    sleep=asyncio.sleep,
    interval: float = 0.2,
) -> None:
    """章节边界等待：暂停中轮询，取消时抛出 CancelledError。"""
    while pause.paused:
        cancel.raise_if_cancelled()
        await sleep(interval)


async def sleep_cancellable(
    cancel: CancelToken,
    seconds: float,
    sleep=asyncio.sleep,
    interval: float = 0.2,
) -> None:
    """分段等待，取消后最多 interval 秒内抛出 CancelledError。"""
    remaining = float(seconds)
    while remaining > 0:
        cancel.raise_if_cancelled()
        step = min(interval, remaining)
        await sleep(step)
        remaining -= step
    cancel.raise_if_cancelled()


def wait_at_boundary_blocking(
    pause: PauseGate,
    cancel: CancelToken,
    interval: float = 0.2,
) -> None:
    """同步版本的章节边界等待，供非 asyncio 任务使用。"""
    while pause.paused:
        cancel.raise_if_cancelled()
        time.sleep(interval)
