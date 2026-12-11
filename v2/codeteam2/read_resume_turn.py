"""read_resume_turn: read the machine-wide agent-check resume turn record (SPEC-agent-check-2026-12-02 §1.3)."""
import json
from pathlib import Path

from .resume_turn_path import resume_turn_path


def read_resume_turn(path=None) -> dict:
    """The record at `path` (resume_turn_path() when None); {} when it is missing, unreadable or not an object."""
    try:
        record = json.loads(Path(path if path is not None else resume_turn_path()).read_text())
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}
