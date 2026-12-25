from __future__ import annotations

from collections.abc import Sequence

from dan.model.seat_run import SeatRun


def live_address_of(runs: Sequence[SeatRun]) -> str | None:
    if not runs or runs[-1].ended_at is not None:
        return None
    return runs[-1].address
