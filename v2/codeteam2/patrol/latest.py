"""latest: the last patrol's findings."""
import json
from pathlib import Path


def latest(path):
    """(epoch, lines) of the last patrol, or (None, [])."""
    try:
        d = json.loads(Path(path).read_text())
        return d.get("at"), d.get("lines", [])
    except (OSError, ValueError):
        return None, []
