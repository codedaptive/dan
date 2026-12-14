"""The test guards' state of a worktree, read from its git dir; a guard file that cannot be read raises."""
import json
from pathlib import Path

from dan.zone.guard_file import GUARD_FILE


def _guards_load_strict(root, *, ports) -> dict:
    """The guard file's state, or the empty state when the file does not exist.

    An unreadable file raises its OSError, and invalid UTF-8 or JSON, or JSON that is not an object, raises
    ValueError naming the path: review findings must never read as absent, nor be overwritten, because the file
    holding them is damaged.
    """
    p = Path(ports.git.git_dir(str(root))) / GUARD_FILE
    try:
        data = ports.files.read_bytes(p)
    except OSError as error:
        if error.errno != 2:
            raise
        return {"checks": {}, "whole": {}, "grants": {}, "log": []}
    try:
        g = json.loads(data.decode("utf-8"))
    except ValueError as e:     # UnicodeDecodeError is a ValueError
        raise ValueError(f"{p}: not valid UTF-8 or JSON ({e})") from e
    if not isinstance(g, dict):
        raise ValueError(f"{p}: not a JSON object")
    return g
