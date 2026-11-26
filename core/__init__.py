"""Welearn 自动化核心包。

本包不依赖 Qt，供 CLI 与 GUI 共用；请求参数与顺序需与
``welearn_time.py`` / ``welearn_accuracy.py`` 保持一致。
"""

from __future__ import annotations

__all__ = ["config", "errors", "events", "cancel", "http", "auth", "course", "tasks"]
