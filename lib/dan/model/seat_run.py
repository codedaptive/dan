from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SeatRun:
    address: str
    seat: str
    started_at: float
    previous_address: str | None
    reason: str
    parent: str = ""
    ended_at: float | None = None
    exit_code: int | None = None
