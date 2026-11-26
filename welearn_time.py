"""兼容入口：学习时长（core 薄壳）。

原实现归档于 ``legacy/welearn_time.py``，仅供 sidecar 回退使用。
CLI 入口切换后，请求与任务调度均由 ``core`` 完成。
"""

from __future__ import annotations

from core.cli import run_time_cli

# 保留模块级输入入口，便于测试或上层替换
ask = input


def welearn_time_run() -> int:
    code = run_time_cli(ask=ask)
    ask("Press any key to exit...")
    return code
