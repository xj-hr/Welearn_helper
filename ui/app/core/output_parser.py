"""脚本输出解析：把不带结构的 print 文本翻译为结构化事件。

sidecar 逐行捕获脚本 stdout；本模块负责行重组（兼容 ``\\r`` 回写、
``\\r\\n`` 与末尾不完整行）以及 ``welearn_accuracy.py`` 章节输出的解析。
不依赖 Qt，可在 sidecar 进程与 UI 进程中复用。
"""

from __future__ import annotations

_NEWLINES = "\r\n"


def _find_newline(text: str, start: int) -> int:
    for index in range(start, len(text)):
        if text[index] in _NEWLINES:
            return index
    return -1


class LineAssembler:
    """把任意分片的文本切分为完整行。

    脚本中的进度输出使用 ``\\r`` 回写同一行，这里把 ``\\r`` 也视为行结束，
    避免整段进度文本被当作一行缓存。
    """

    def __init__(self, limit: int = 8192) -> None:
        self._buffer = ""
        self._limit = limit

    def feed(self, text: str) -> list[str]:
        self._buffer += text
        lines: list[str] = []
        start = 0
        while True:
            index = _find_newline(self._buffer, start)
            if index < 0:
                break
            lines.append(self._buffer[start:index])
            if (
                self._buffer[index] == "\r"
                and index + 1 < len(self._buffer)
                and self._buffer[index + 1] == "\n"
            ):
                start = index + 2
            else:
                start = index + 1
        self._buffer = self._buffer[start:]
        if len(self._buffer) > self._limit:
            lines.append(self._buffer)
            self._buffer = ""
        return lines

    def flush(self) -> str:
        rest, self._buffer = self._buffer, ""
        return rest


_PENDING = "[即将完成]"
_ALREADY = "[ 已完成 ]"
_SKIPPED = "[!!跳过!!]"


class AccuracyParser:
    """解析 ``welearn_accuracy.py`` 的章节输出。

    脚本对每个章节先打印 ``[即将完成] 名称``，随后打印一行包含
    ``正确率`` 与 ``方式1`` 的结果；已完成与未开放的章节各有一行标记。
    """

    def __init__(self) -> None:
        self.current = ""
        self.succeeded = 0
        self.failed = 0
        self.skipped = 0
        self.errors: list[str] = []
        self.way1_succeeded = 0
        self.way1_failed = 0
        self.way2_succeeded = 0
        self.way2_failed = 0

    @property
    def done(self) -> int:
        return self.succeeded + self.failed + self.skipped

    def feed(self, line: str) -> list[dict]:
        text = line.strip()
        if not text:
            return []

        if text.startswith(_PENDING):
            self.current = text[len(_PENDING):].strip()
            return [{"name": self.current, "status": "running"}]

        if text.startswith(_ALREADY):
            name = text[len(_ALREADY):].strip()
            self.succeeded += 1
            return [{"name": name, "status": "success", "detail": "已完成"}]

        if text.startswith(_SKIPPED):
            name = text[len(_SKIPPED):].strip()
            self.skipped += 1
            return [{"name": name, "status": "skipped", "detail": "未开放"}]

        if "正确率" in text and "方式1:" in text:
            name = self.current or "未知章节"
            detail = text.split("正确率", 1)[-1].strip()
            way1_ok = "方式1:成功" in text
            way2_ok = "方式2:成功" in text
            if way1_ok:
                self.way1_succeeded += 1
            else:
                self.way1_failed += 1
            if way2_ok:
                self.way2_succeeded += 1
            else:
                self.way2_failed += 1
            if way1_ok and way2_ok:
                self.succeeded += 1
                return [{"name": name, "status": "success", "detail": detail}]
            self.failed += 1
            self.errors.append(name)
            return [{"name": name, "status": "failed", "detail": detail}]

        return []
