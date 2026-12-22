"""latest: the last patrol's findings."""
import json
from pathlib import Path


def latest(files, path):
    """(epoch, lines) of the last patrol, or (None, [])."""
    try:
        d = json.loads(files.read_text(Path(path)))
        if not isinstance(d, dict):
            return None, []
        return d.get("at"), d.get("lines", [])
    except (OSError, ValueError):
        return None, []
