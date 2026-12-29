from collections.abc import Iterator
from datetime import datetime
from typing import Literal

from dan.model.records import TranscriptRecord
from dan.model.turn_evidence import TurnEvidence
from dan.transcripts.record_text import record_text
from dan.transcripts.state import LOCAL_COMMAND, turn_end
from dan.transcripts.tail import decoded

INTERRUPT = "[Request interrupted by user"
SYSTEM_NOTICE = "[SYSTEM NOTIFICATION - NOT USER INPUT]"


def turn_evidence(transcript: bytes, *, since: datetime) -> TurnEvidence:
    if since.utcoffset() is None:
        raise ValueError("since must be timezone-aware")
    records = (record for record in decoded(transcript.splitlines()) if isinstance(record, dict))
    for record in records:
        event = _codex_event(record)
        codex = event.get("type") == "task_started"
        if not codex and _claude_event(record) != "start":
            continue
        started_at = _at_or_after(record.get("timestamp"), since)
        if started_at:
            return TurnEvidence(
                _codex_outcome(event.get("turn_id"), records) if codex else _claude_outcome(records), started_at)
    return TurnEvidence("none", None)


def _codex_event(record: dict) -> dict:
    payload = record.get("payload")
    return payload if record.get("type") == "event_msg" and isinstance(payload, dict) else {}


def _codex_outcome(turn_id: object, records: Iterator[dict]) -> Literal["completed", "aborted", "none"]:
    for record in records:
        event = _codex_event(record)
        match event.get("type"):
            case "task_started":
                break
            case "task_complete" | "turn_aborted" as kind if turn_id is None or event.get("turn_id") in (None, turn_id):
                return "completed" if kind == "task_complete" else "aborted"
    return "none"


def _claude_event(record: TranscriptRecord) -> Literal["start", "completed", "aborted"] | None:
    if record.get("isSidechain"):
        return None
    if turn_end(record):
        return "completed"
    match record.get("type"):
        case "assistant" if record.get("isApiErrorMessage") is True:
            return "completed"
        case "user":
            text = record_text(record)
            if text.startswith(INTERRUPT):
                return "aborted"
            if _opens_turn(record, text.lstrip()):
                return "start"
    return None


def _opens_turn(record: TranscriptRecord, text: str) -> bool:
    return (bool(text) and not text.startswith(LOCAL_COMMAND)
            and not text.removeprefix(SYSTEM_NOTICE).lstrip().startswith("<task-notification>")
            and not record.get("isMeta") and record.get("isCompactSummary") is not True)


def _claude_outcome(records: Iterator[TranscriptRecord]) -> Literal["completed", "aborted", "none"]:
    for record in records:
        match _claude_event(record):
            case "start":
                break
            case "completed" | "aborted" as status:
                return status
    return "none"


def _at_or_after(timestamp: object, since: datetime) -> datetime | None:
    if not isinstance(timestamp, str):
        return None
    try:
        at = datetime.fromisoformat(timestamp)
    except ValueError:
        return None
    return at if at.utcoffset() is not None and at >= since else None
