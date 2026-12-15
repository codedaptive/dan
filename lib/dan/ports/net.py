"""HTTP response bytes. Timeout is the limit on each socket wait, in seconds."""
from __future__ import annotations

from typing import Protocol


class Net(Protocol):
    def _request(self, method, url, body, timeout, headers) -> bytes: ...

    def post(self, url: str, body: bytes, *, timeout: float, headers: dict[str, str] | None = None) -> bytes:
        return self._request("POST", url, body, timeout, headers)

    def get(self, url: str, *, timeout: float, headers: dict[str, str] | None = None) -> bytes:
        return self._request("GET", url, None, timeout, headers)
