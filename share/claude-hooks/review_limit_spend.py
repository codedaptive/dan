"""Spend one of a unit's review grants in the worktree's guard file (SPEC-tatertot-stage4 §4.2).

The PreToolUse hook calls it when it lets a counted review past the three-try limit on a grant
given by `zone-tool grant <worktree> review <unit>`: spent["review <unit>"] goes up by one and the
log records the spend, as zone-tool logs its grants. The file is read fresh
(review_limit_read_guards.py) just before it is replaced, and the spend is written only if that
read still shows an unused grant (grants above spent).
"""
import json
import os
import tempfile
from pathlib import Path

from review_limit_read_guards import read_guards


def spend_grant(path: Path, unit: str, time: str) -> bool:
    """True once the spend is written atomically; False, with nothing written, when the file is
    not usable, a count is not a number, or the unit has no unused grant."""
    data = read_guards(path)
    if data is None or not isinstance(data["grants"], dict):
        return False
    key = "review " + " ".join(unit.split())
    try:
        grants, spent = int(data["grants"].get(key, 0)), int(data["spent"].get(key, 0))
    except (TypeError, ValueError):
        return False
    if grants <= spent:
        return False
    data["spent"][key] = spent + 1
    data["log"].append({"time": time, "key": key, "spent": True})
    # The tmp file sits in the same folder so os.replace is an atomic rename, as _guards_save's is.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(data, indent=1) + "\n")
        os.replace(tmp, path)
    except OSError:
        os.unlink(tmp)
        raise
    return True
