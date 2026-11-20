"""Append one change review to the worktree's guard file (bin/zone-tool's codeteam-test-guards.json).

The file also holds zone-tool's run budgets and grants, so a file that is not a JSON object is
left as it is rather than replaced by one holding only the reviews.
"""
import json
import os
import tempfile
from pathlib import Path


def append_review(path: Path, entry: dict) -> list | None:
    """The reviews list after appending entry, written atomically; None, with nothing written,
    when the file exists but is not a JSON object or its "reviews" is not a list."""
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        data = {}
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.setdefault("reviews", []), list):
        return None
    data["reviews"].append(entry)
    # The tmp file sits in the same folder so os.replace is an atomic rename, as _guards_save's is.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(data, indent=1) + "\n")
        os.replace(tmp, path)
    except OSError:
        os.unlink(tmp)
        raise
    return data["reviews"]
