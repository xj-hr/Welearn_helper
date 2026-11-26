"""测试替身：录制请求、伪造响应与事件收集。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class FakeResponse:
    def __init__(
        self,
        text: str = "",
        payload: Optional[Any] = None,
        status_code: int = 200,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.text = text
        self.status_code = status_code
        self.headers = headers or {}
        self._payload = payload

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("响应不是 JSON")
        return self._payload


class RecordingHttp:
    """按顺序返回预设响应，并记录每次请求参数。"""

    def __init__(self, responses: List[Any]) -> None:
        self.responses = list(responses)
        self.calls: List[Dict[str, Any]] = []

    def _handle(self, method: str, url: str, kwargs: Dict[str, Any]) -> Any:
        call = {"method": method, "url": url}
        call.update(kwargs)
        self.calls.append(call)
        if not self.responses:
            raise AssertionError("收到未预期的请求：%s %s" % (method, url))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def get(self, url: str, **kwargs: Any) -> Any:
        return self._handle("GET", url, kwargs)

    def post(self, url: str, **kwargs: Any) -> Any:
        return self._handle("POST", url, kwargs)


class EventCollector:
    def __init__(self) -> None:
        self.events: List[Any] = []

    def __call__(self, event: Any) -> None:
        self.events.append(event)
