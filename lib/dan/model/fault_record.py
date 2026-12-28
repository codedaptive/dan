from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FaultRecord:
    time: float
    tool: str
    version: str
    reason: str
    folder: str
    minutes_lost: float
    id: str | None = field(default=None, compare=False, repr=False)
