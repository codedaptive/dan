"""HTTP response bytes. Timeout is the limit on each socket wait, in seconds."""
from typing import Protocol


class Net(Protocol):
    def post(self, url: str, body: bytes, *, timeout: float, headers: dict[str, str] | None = None) -> bytes: ...
    def get(self, url: str, *, timeout: float, headers: dict[str, str] | None = None) -> bytes: ...
