"""兼容入口：完成度与正确率（core 薄壳）。

原实现归档于 ``legacy/welearn_accuracy.py``，仅供 sidecar 回退使用。
"""

from __future__ import annotations

from core.cli import run_accuracy_cli

# 保留模块级输入入口，便于测试或上层替换
ask = input


def welearn_accuracy_run() -> int:
    code = run_accuracy_cli(ask=ask)
    ask("Press any key to exit...")
    return code
