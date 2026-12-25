from __future__ import annotations

from collections.abc import Iterable

from dan.model.seat_run import SeatRun
from dan.ports.seat_record import SeatRecord


class FakeSeatRecord(SeatRecord):
    def __init__(self, runs: Iterable[SeatRun] = ()) -> None:
        self._runs = tuple(runs)

    def live_address(self, seat: str) -> str | None:
        for run in reversed(self._runs):
            if run.seat == seat:
                return run.address if run.ended_at is None else None
        return None
