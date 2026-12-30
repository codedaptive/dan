"""Read a seat's Codex thread record, `<session dir>/.thread.json`, which the hooks write."""
import json
from pathlib import Path

from dan.ports.files import Files


def thread_record(files: Files, session_dir: Path,
                  recovery: tuple[str, str, str] | None = None) -> dict | None:
    """With `recovery` (team stem, seat key, start id), only the record written by that start is accepted."""
    path = session_dir / ".thread.json"
    if not files.exists(path):
        return None
    record = json.loads(files.read_text(path))
    thread_id = record.get("thread_id") if isinstance(record, dict) else None
    if not isinstance(thread_id, str) or not (thread_id if recovery is None else thread_id.strip()):
        raise ValueError(f"malformed Codex thread record, no thread_id: {path}")
    if recovery is not None and not _from_start(record, recovery):
        raise ValueError(f"Codex thread record is not from this start: {path}")
    return record


def _from_start(record: dict, recovery: tuple[str, str, str]) -> bool:
    """A blank expected entry proves nothing, even against a record that is blank there too. The hooks write no
    team or seat: the seat home it is read from says whose it is, and a record that names another one is refused."""
    team, seat, start_id = recovery
    return (all(value and value.strip() for value in recovery) and record.get("start_id") == start_id
            and record.get("team", team) == team and record.get("seat", seat) == seat)
