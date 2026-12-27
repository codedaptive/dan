from __future__ import annotations


def record_end(rec: dict, ended_at: float, exit_code: int | None, end_reason: str | None = None) -> None:
    deliveries = rec.pop("deliveries", None) or []
    rec.update(ended_at=ended_at, exit_code=exit_code, end_reason=end_reason, delivered_count=len(deliveries),
               redelivered_count=sum(entry["attempt"] - 1 for entry in deliveries))
