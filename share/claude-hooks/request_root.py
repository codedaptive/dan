"""request_root: the v5.5 request folder (`<team>/wo/<lane>/<name>`) a folder equals or is below.

The zone guard's generated-write rule and its refusal of a lead's own jj absorb both judge a path by its request
folder. Pure stdlib.
"""
import os
from pathlib import Path


def request_root(folder: str, team_root: str, lane: str) -> Path | None:
    """The request folder `folder` (a realpath) equals or is below, or None outside `<team>/wo/<lane>/`."""
    base = Path(os.path.realpath(team_root)) / "wo" / lane
    try:
        rel = Path(folder).relative_to(base)
    except ValueError:
        return None
    return base / rel.parts[0] if rel.parts else None
