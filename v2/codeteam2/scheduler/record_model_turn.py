"""record_model_turn: note a finished turn by a model family, machine-wide (SPEC-api-retry-wait §2.1)."""
import fcntl
import json
import os
import tempfile
from pathlib import Path

from .model_turns_path import model_turns_path


def record_model_turn(family, epoch, path=None):
    """Keep the later of `epoch` and the recorded epoch for `family` in the JSON object at `path`
    (model_turns_path() when None). Every team's loop writes this file, so the read and the write happen under an
    exclusive lock on `<path>.lock`, and the write goes through a temp file in the same folder and os.replace."""
    path = Path(path) if path is not None else model_turns_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            turns = json.loads(path.read_text())
        except (OSError, ValueError):
            turns = {}
        if not isinstance(turns, dict):
            turns = {}
        old = turns.get(family)
        turns[family] = max(float(epoch), old) if isinstance(old, (int, float)) else float(epoch)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        with os.fdopen(fd, "w") as stream:
            json.dump(turns, stream)
        os.replace(temporary, path)
