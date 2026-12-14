"""When a seat of a model family last finished a turn, machine-wide."""
import json


def model_turn_at(files, family, path):
    try:
        turns = json.loads(files.read_text(path))
    except (OSError, ValueError):
        return None
    return turns.get(family) if isinstance(turns, dict) else None
