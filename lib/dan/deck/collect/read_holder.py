"""read_holder: who holds a lock file, from the holder record in it."""
import json
from pathlib import Path


def read_holder(ports, path, alive_pids):
    """The S-15 holder record of a warm lock. held: one JSON object with an int pid in alive_pids;
    free: it parses and that pid is gone; ?: empty, another shape (the old format), unreadable, or alive_pids
    unknown (None). The file is only read: never opened for writing, never flocked."""
    try:
        rec = json.loads(ports.files.read_text(Path(path)))
    except (OSError, ValueError):
        return {"state": "?"}
    pid = rec.get("pid") if isinstance(rec, dict) else None
    if not isinstance(pid, int) or isinstance(pid, bool) or alive_pids is None:
        return {"state": "?"}
    if pid not in alive_pids:
        return {"state": "free"}
    return {"state": "held", **{k: rec.get(k) for k in ("pid", "team", "session", "worktree", "tool", "since")}}
