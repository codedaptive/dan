from __future__ import annotations

from dataclasses import dataclass

from dan.model.terminal_status import TerminalStatus


@dataclass(frozen=True)
class TerminalEvent:
    seq: int
    type: str
    terminal: str | None = None
    status: TerminalStatus | None = None
    turn: int | None = None
    state: str | None = None
    exit_code: int | None = None
    reason: str | None = None
    labels: dict[str, str] | None = None
