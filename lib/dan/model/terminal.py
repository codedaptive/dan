from __future__ import annotations

from dataclasses import dataclass

from dan.model.terminal_status import TerminalStatus


@dataclass(frozen=True)
class Terminal:
    address: str
    name: str | None
    cwd: str
    argv: tuple[str, ...]
    labels: dict[str, str]
    state: str
    status: TerminalStatus | None = None
    turn: int = 0
    exit_code: int | None = None
    reason: str | None = None
    pid: int | None = None
