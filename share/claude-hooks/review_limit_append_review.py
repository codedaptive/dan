"""Append one change review to the worktree's guard file (bin/zone-tool's codeteam-test-guards.json).

The file is read fresh (review_limit_read_guards.py) just before it is replaced, and gains any
guard key it lacks. A file read_guards will not have written (not a JSON object, or ill-typed
reviews, spent or log) is left as it is, since it also holds zone-tool's run budgets and grants.
"""
import json
import os
import tempfile
from pathlib import Path

from review_limit_read_guards import read_guards


def append_review(path: Path, entry: dict) -> list | None:
    """The reviews list after appending entry, written atomically; None, with nothing written,
    when the file must be left as it is."""
    data = read_guards(path)
    if data is None:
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
