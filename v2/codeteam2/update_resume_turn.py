"""update_resume_turn: a locked read-modify-write of the machine-wide resume turn
(SPEC-agent-check-2026-12-02 §1.3)."""
import fcntl
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from .read_resume_turn import read_resume_turn
from .resume_turn_path import resume_turn_path


def update_resume_turn(change: Callable[[dict], dict | None], path=None) -> dict | None:
    """Call `change` with the record at `path` (resume_turn_path() when None; {} when unreadable or not an object)
    and write what it returns; None writes nothing. Returns what `change` returned. Every team's loop shares the
    file, so the read and the write happen under an exclusive lock on `<path>.lock`, and the write goes through a
    temp file in the same folder and os.replace."""
    path = Path(path) if path is not None else resume_turn_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        new = change(read_resume_turn(path))
        if new is None:
            return None
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(new, stream)
        except BaseException:
            os.unlink(temporary)
            raise
        os.replace(temporary, path)
        return new
