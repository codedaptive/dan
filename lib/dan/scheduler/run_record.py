from __future__ import annotations

from .recorded_address import recorded_address


def record_start(rec: dict, address: str, started_at: float, reason: str, previous_address: str | None) -> None:
    live = recorded_address(rec)
    if live is not None:
        raise ValueError(f"cannot record a start at {address}: the seat's run at {live} has not ended")
    rec.update(address=address, started_at=started_at, previous_address=previous_address, reason=reason,
               parent="", ended_at=None, exit_code=None, deliveries=[], delivered_count=None,
               redelivered_count=None)


def record_end(rec: dict, ended_at: float, exit_code: int | None) -> None:
    deliveries = rec.pop("deliveries", None) or []
    rec.update(ended_at=ended_at, exit_code=exit_code, delivered_count=len(deliveries),
               redelivered_count=sum(entry["attempt"] - 1 for entry in deliveries))
