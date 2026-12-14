"""record: save a patrol's findings and say which are new."""
import json
from pathlib import Path

from .latest import latest


def record(files, clock, path, lines, now=None):
    """Save the current findings; return the ones not seen in the last patrol."""
    path = Path(path)
    prev = set(latest(files, path)[1])
    files.write_text(path, json.dumps({"at": now or clock.now(), "lines": lines}, indent=1))
    return [x for x in lines if x not in prev]
