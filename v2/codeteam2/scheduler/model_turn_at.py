"""model_turn_at: when a seat of a model family last finished a turn, machine-wide (SPEC-api-retry-wait §2.1)."""
import json
from pathlib import Path

from .model_turns_path import model_turns_path


def model_turn_at(family, path=None):
    """The recorded epoch for `family` at `path` (model_turns_path() when None), or None for a missing file, bad JSON
    or no entry."""
    try:
        turns = json.loads(Path(path if path is not None else model_turns_path()).read_text())
    except (OSError, ValueError):
        return None
    return turns.get(family) if isinstance(turns, dict) else None
