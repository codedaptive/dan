"""Records of a seat's recovery: launch history rows, and the deliveries a state record queues rows for."""
from datetime import datetime, timedelta, timezone
from pathlib import Path


def is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_record(record: object) -> None:
    """Raise ValueError unless `record` is one launch history row: a start, resume, clear, delivery or compact row.
    Start, resume and compact rows may carry the `delivery_id` their delivery was tagged with; a delivery row always
    does, with the conversation and transcript it was sent into."""
    if isinstance(record, dict) and _is_bound(record):
        return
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


def row_identity(record: dict) -> tuple[str, str, str, str | None, str | None]:
    """What a history holds at most one row of."""
    if record["kind"] == "clear":
        return record["team"], record["seat"], record["start_id"], "clear", record["conversation_id"]
    if record["kind"] == "delivery":
        return record["team"], record["seat"], record["start_id"], "delivery", record["delivery_id"]
    token = record.get("delivery_id") if record["kind"] == "compact" else None
    return record["team"], record["seat"], record["start_id"], token, None if token else record.get("delivered_at")


def seat_launches(rows: list[dict], team: str, seat: str) -> list[dict]:
    """The seat's start and resume rows, oldest first."""
    return [row for row in rows if row["kind"] in ("start", "resume") and (row["team"], row["seat"]) == (team, seat)]


def start_bindings(rows: list[dict], team: str, seat: str, start_id: str) -> list[dict]:
    """The launch row of the seat's current start, then its clear rows, oldest first; empty when `start_id` is not
    the current start."""
    launches = seat_launches(rows, team, seat)
    if not launches or launches[-1]["start_id"] != start_id:
        return []
    wanted = (team, seat, start_id)
    return [launches[-1], *(row for row in rows if row["kind"] == "clear" and row_identity(row)[:3] == wanted)]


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


def queue_delivery(rec: dict, *, team: str, seat: str, seat_home: Path, delivery_id: str, delivered_at: float,
                   conversation_id: str, transcript_path: str) -> None:
    """Queue the row tying the accepted `delivery_id` to the conversation and transcript it was sent into."""
    record = {"team": team, "seat": seat, "start_id": rec["start_id"], "kind": "delivery", "delivery_id": delivery_id,
              "delivered_at": datetime.fromtimestamp(delivered_at, timezone.utc).isoformat(),
              "conversation_id": conversation_id, "transcript_path": transcript_path}
    rec["launch_backlog"] = [*rec.get("launch_backlog", ()), {"seat_home": str(seat_home), "record": record}]


def _is_bound(record: dict) -> bool:
    """Whether `record` is a well-formed row that names its own transcript: a clear or a delivery row."""
    if record.get("kind") == "clear":
        moment, extra = "observed_at", ()
    elif record.get("kind") == "delivery":
        moment, extra = "delivered_at", ("delivery_id",)
    else:
        return False
    texts = ("team", "seat", "start_id", "conversation_id", "transcript_path", moment, *extra)
    return (record.keys() == {"kind", *texts} and all(is_text(record[field]) for field in texts)
            and Path(record["transcript_path"]).is_absolute() and _utc(record[moment]))


def _utc(value: str) -> bool:
    try:
        return datetime.fromisoformat(value).utcoffset() == timedelta(0)
    except ValueError:
        return False
