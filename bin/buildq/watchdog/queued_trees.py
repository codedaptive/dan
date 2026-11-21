import json
import os
from pathlib import Path


def queued_trees(q):
    """The work order trees with a queued or running build in the build queue at q."""
    busy = set()
    for f in Path(q).glob("*.json"):
        try:
            j = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if j.get("state") in ("queued", "running") and j.get("worktree"):
            busy.add(os.path.realpath(j["worktree"]))
    return busy
