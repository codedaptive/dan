from __future__ import annotations

from dan.model.live_address_of import live_address_of
from dan.model.seat_run import SeatRun


def recorded_address(rec: dict) -> str | None:
    if "address" not in rec:
        return None
    return live_address_of([SeatRun(
        address=rec["address"], seat="", started_at=rec["started_at"],
        previous_address=rec["previous_address"], reason=rec["reason"], parent=rec["parent"],
        ended_at=rec["ended_at"], exit_code=rec["exit_code"])])
