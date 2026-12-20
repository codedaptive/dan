from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TerminalSent:
    turn: int
    status: str | None = None
    started: bool | None = None
