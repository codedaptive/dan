from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TerminalStatus:
    state: str
    kind: str | None = None
    app: str = ""
    progress: int | None = None
    title: str = ""
    msg: str = ""
