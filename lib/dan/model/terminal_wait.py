from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TerminalWait:
    terminal: str
    ended: bool
    reason: str
    status: str | None = None
    turn: int = 0
    exit_code: int | None = None
