from __future__ import annotations

from collections.abc import Iterator
from typing import Protocol

from dan.model.terminal_event import TerminalEvent


class EventStream(Protocol):
    ended: bool

    def take(self, timeout: float = 0.0) -> list[TerminalEvent]: ...
    def close(self) -> None: ...
    def __iter__(self) -> Iterator[TerminalEvent]: ...
    def __next__(self) -> TerminalEvent: ...
