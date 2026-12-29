from collections.abc import Iterator
from datetime import datetime
from typing import Literal

from dan.transcripts.tail import parse_lines


def turn_completed(transcript: bytes, *, since: datetime) -> Literal["completed", "aborted", "none"]:
    if since.utcoffset() is None:
        raise ValueError("since must be timezone-aware")
    events = _events(transcript)
    for payload, timestamp in events:
        if payload.get("type") == "task_started" and _at_or_after(timestamp, since):
            return _outcome(payload.get("turn_id"), events)
    return "none"


def _events(transcript: bytes) -> Iterator[tuple[dict, object]]:
    for record in parse_lines(transcript):
        payload = record.get("payload")
        if record.get("type") == "event_msg" and isinstance(payload, dict):
            yield payload, record.get("timestamp")


def _outcome(turn_id: object, events: Iterator[tuple[dict, object]]) -> Literal["completed", "aborted", "none"]:
    for payload, _ in events:
        match payload.get("type"):
            case "task_started":
                break
            case "task_complete" | "turn_aborted" as kind if turn_id is None or payload.get("turn_id") in (None, turn_id):
                return "completed" if kind == "task_complete" else "aborted"
    return "none"


def _at_or_after(timestamp: object, since: datetime) -> bool:
    if not isinstance(timestamp, str):
        return False
    try:
        at = datetime.fromisoformat(timestamp)
    except ValueError:
        return False
    return at.utcoffset() is not None and at >= since
