"""Records of a seat's recovery: launch history rows, and the compaction delivery a state record queues for one."""
from datetime import datetime, timedelta, timezone
from pathlib import Path


def is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_record(record: object) -> None:
    """Raise ValueError unless `record` is one launch history row: a start, resume or compact row. Each may carry
    the `delivery_id` its delivery was tagged with."""
    compact = isinstance(record, dict) and record.get("kind") == "compact"
    moment = "delivered_at" if compact else "started_at"
    fields = {"team", "seat", "start_id", "kind", moment} | (set() if compact else {"conversation_id"})
    if not (isinstance(record, dict) and record.keys() - {"delivery_id"} == fields
            and record["kind"] in ("start", "resume", "compact")
            and all(is_text(record[field])
                    for field in {"team", "seat", "start_id", moment} | record.keys() & {"delivery_id"})
            and _utc(record[moment])
            and (compact or record["conversation_id"] is None or is_text(record["conversation_id"]))):
        raise ValueError("malformed launch record")


def queue_compaction(rec: dict, *, team: str, seat: str, seat_home: Path, mid: int, delivery_id: str,
                     delivered_at: float) -> None:
    """Mark the accepted recovery line `mid` on `rec` and queue its compact row behind `rec`'s unwritten launches.
    Nothing for a start without a start id."""
    if not (start_id := rec.get("start_id")):
        return
    moment = datetime.fromtimestamp(delivered_at, timezone.utc).isoformat()
    rec["recovery_compaction"] = {"mid": mid, "start_id": start_id, "delivery_id": delivery_id,
                                  "delivered_at": moment}
    record = {"team": team, "seat": seat, "start_id": start_id, "kind": "compact", "delivery_id": delivery_id,
              "delivered_at": moment}
    rec["launch_backlog"] = [*rec.get("launch_backlog", ()), {"seat_home": str(seat_home), "record": record}]


def _utc(value: str) -> bool:
    try:
        return datetime.fromisoformat(value).utcoffset() == timedelta(0)
    except ValueError:
        return False
