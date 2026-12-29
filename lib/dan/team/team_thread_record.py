"""Read a seat's Codex thread record, `<session dir>/.thread.json`, which the hooks write."""
import json
from pathlib import Path

from dan.ports.files import Files


def thread_record(files: Files, session_dir: Path) -> dict | None:
    path = session_dir / ".thread.json"
    if not files.exists(path):
        return None
    record = json.loads(files.read_text(path))
    thread_id = record.get("thread_id") if isinstance(record, dict) else None
    if not isinstance(thread_id, str) or not thread_id:
        raise ValueError(f"malformed Codex thread record, no thread_id: {path}")
    return record
