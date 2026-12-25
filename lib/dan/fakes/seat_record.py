from __future__ import annotations

from collections.abc import Iterable

from dan.model.live_address_of import live_address_of
from dan.model.seat_run import SeatRun
from dan.ports.seat_record import SeatRecord


class FakeSeatRecord(SeatRecord):
    def __init__(self, runs: Iterable[SeatRun] = ()) -> None:
        self._runs = tuple(runs)

    def live_address(self, seat: str) -> str | None:
        return live_address_of([run for run in self._runs if run.seat == seat])
