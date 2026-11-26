"""read_state: a JSON object file, or None."""
import json
from pathlib import Path


def read_state(path):
    """A JSON object file (state.json, a landing record), or None."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None
