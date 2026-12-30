"""The conversation the hooks recorded for one start: `.session.json` for Claude, `.thread.json` for Codex."""
import json
from pathlib import Path

from dan.ports.files import Files
from dan.team.team_recovery_records import is_text
from dan.team.team_thread_record import thread_record


def recovery_session(files: Files, seat_home: Path, *, harness: str | None, team: str, seat: str, start_id: str,
                     source: str | None = None) -> tuple[str, str | None] | None:
    """(conversation id, transcript path) from the record in `seat_home` written by exactly this start, else None.

    A missing, unreadable, malformed or foreign record is None, as is a path that is not absolute; the transcript
    is never opened. The path is None when the record names none. `source` narrows a Claude record to that one
    SessionStart source; a Codex record's source is ignored."""
    reader = _READERS.get(harness)
    if reader is None or not all(map(is_text, (team, seat, start_id))):
        return None
    try:
        found = reader(files, seat_home, (team, seat, start_id), source)
    except (OSError, ValueError):
        return None
    if not (found and is_text(found[0])):
        return None
    path = found[1]
    if path is not None and not (isinstance(path, str) and Path(path).is_absolute()):
        return None
    return found


def _claude(files: Files, home: Path, identity: tuple[str, str, str], source: str | None) -> tuple | None:
    record = json.loads(files.read_text(home / ".session.json"))
    team, seat, start_id = identity
    if not (isinstance(record, dict) and record.get("start_id") == start_id
            and record.get("source") in ("startup", "resume", "compact", "clear") and source in (None, record["source"])
            and record.get("team", team) == team and record.get("seat", seat) == seat):
        return None
    return record.get("session_id"), record.get("transcript_path")


def _codex(files: Files, home: Path, identity: tuple[str, str, str], source: str | None) -> tuple | None:
    record = thread_record(files, home, recovery=identity)
    return (record["thread_id"], record.get("rollout")) if record else None


_READERS = {"claude": _claude, "codex": _codex}
