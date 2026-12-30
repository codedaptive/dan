from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from dan.model.records import TranscriptRecord
from dan.model.turn_evidence import TurnEvidence
from dan.transcripts.record_text import blocks, blocks_text, record_text
from dan.transcripts.state import LOCAL_COMMAND, turn_end
from dan.transcripts.tail import decoded

INTERRUPT = "[Request interrupted by user"
SYSTEM_NOTICE = "[SYSTEM NOTIFICATION - NOT USER INPUT]"
SEAT_RESUME = "<command-message>seat-resume</command-message>"


@dataclass
class _Turn:
    timestamp: object
    codex: bool
    turn_id: object
    opening_text: str | None
    awaiting_opening: bool
    status: Literal["completed", "aborted", "none"] = "none"
    api_error: bool = False
    after_command: bool = False


def turn_evidence(
    transcript: bytes, *, since: datetime | None = None, delivery_id: str | None = None,
) -> TurnEvidence:
    if (since is None) == (delivery_id is None):
        raise ValueError("exactly one of since and delivery_id is required")
    if since is not None and since.utcoffset() is None:
        raise ValueError("since must be timezone-aware")
    turns = _turns(record for record in decoded(transcript.splitlines()) if isinstance(record, dict))
    return _delivered(turns, delivery_id) if since is None else _first_since(turns, since)


def _first_since(turns: Iterator[_Turn], since: datetime) -> TurnEvidence:
    for turn in turns:
        started_at = _aware(turn.timestamp)
        if started_at and started_at >= since:
            return TurnEvidence(turn.status, started_at, turn.api_error)
    return TurnEvidence("none", None)


def _delivered(turns: Iterator[_Turn], delivery_id: str) -> TurnEvidence:
    matches = (turn for turn in turns if _carries(turn, f"[delivery {delivery_id}]"))
    first = next(matches, None)
    if first is None or next(matches, None) is not None:
        return TurnEvidence("none", None)
    return TurnEvidence(first.status, _aware(first.timestamp), first.api_error)


def _carries(turn: _Turn, marker: str) -> bool:
    text = (turn.opening_text or "").rstrip()
    if turn.codex or not text.lstrip().startswith(SEAT_RESUME):
        return text.endswith(marker)
    args, closed, _ = text.partition("<command-args>")[2].partition("</command-args>")
    return bool(closed) and args.endswith(marker)


def _turns(records: Iterator[dict]) -> Iterator[_Turn]:
    turn = None
    for record in records:
        event, text = _codex_event(record), _prompt_text(record)
        claude = _claude_event(record, text)
        codex = event.get("type") == "task_started"
        if codex or claude == "start":
            if turn:
                yield turn
            turn = _Turn(record.get("timestamp"), codex, event.get("turn_id"),
                         opening_text=None if codex else text, awaiting_opening=codex)
        elif turn and _advance(turn, record, event, claude):
            yield turn
            turn = None
    if turn:
        yield turn


def _advance(turn: _Turn, record: dict, event: dict, claude: str | None) -> bool:
    _read_opening(turn, record)
    if not turn.codex and not record.get("isSidechain"):
        _read_api_error(turn, record)
    ended = _codex_terminal(turn.turn_id, event) if turn.codex else claude
    if ended and turn.status == "none":
        turn.status = ended
    return ended is not None


def _read_api_error(turn: _Turn, record: dict) -> None:
    match record.get("type"):
        case "user":
            turn.after_command = _command_envelope(record)
        case "system" if record.get("subtype") == "local_command":
            turn.after_command = True
        case "assistant" if record.get("isApiErrorMessage") is True:
            turn.api_error, turn.status = True, "completed"
        case "assistant" if not _command_output(record, turn.after_command):
            turn.api_error = turn.after_command = False


def _command_output(record: dict, after_command: bool) -> bool:
    if _command_envelope(record):
        return True
    match record.get("message"):
        case {"model": "<synthetic>"}:
            return after_command
    return False


def _command_envelope(record: dict) -> bool:
    return record_text(record).lstrip().startswith(LOCAL_COMMAND)


def _read_opening(turn: _Turn, record: dict) -> None:
    if not turn.awaiting_opening or record.get("type") != "response_item":
        return
    match record.get("payload"):
        case {"type": "message", "role": "developer"}:
            return
        case {"type": "message", "role": "user", "content": list(content)}:
            turn.opening_text = "".join(
                part["text"] for part in content
                if isinstance(part, dict) and part.get("type") == "input_text" and isinstance(part.get("text"), str))
    turn.awaiting_opening = False


def _codex_event(record: dict) -> dict:
    payload = record.get("payload")
    return payload if record.get("type") == "event_msg" and isinstance(payload, dict) else {}


def _codex_terminal(turn_id: object, event: dict) -> Literal["completed", "aborted"] | None:
    match event.get("type"):
        case "task_complete" | "turn_aborted" as kind if turn_id is None or event.get("turn_id") in (None, turn_id):
            return "completed" if kind == "task_complete" else "aborted"
    return None


def _prompt_text(record: TranscriptRecord) -> str:
    parts = [blocks_text([block]) for block in blocks(record, "text")] or [record_text(record)]
    return "\n".join(part for part in parts if not _synthetic(part))


def _synthetic(text: str) -> bool:
    text = text.lstrip()
    return (text.startswith(LOCAL_COMMAND)
            or text.rstrip() == SYSTEM_NOTICE
            or text.removeprefix(SYSTEM_NOTICE).lstrip().startswith("<task-notification>"))


def _claude_event(record: TranscriptRecord, text: str) -> Literal["start", "completed", "aborted"] | None:
    if record.get("isSidechain"):
        return None
    if turn_end(record):
        return "completed"
    if record.get("type") == "user":
        if text.startswith(INTERRUPT):
            return "aborted"
        if text.strip() and not record.get("isMeta") and record.get("isCompactSummary") is not True:
            return "start"
    return None


def _aware(timestamp: object) -> datetime | None:
    if not isinstance(timestamp, str):
        return None
    try:
        at = datetime.fromisoformat(timestamp)
    except ValueError:
        return None
    return at if at.utcoffset() is not None else None
