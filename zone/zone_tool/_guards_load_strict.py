"""The test guards' state of a worktree, read from its git dir; a guard file that cannot be read raises."""
import json

from zone_tool._guards_load import GUARD_FILE
from zone_tool.git_dir import git_dir


def _guards_load_strict(root) -> dict:
    """The guard file's state, or the empty state when the file does not exist.

    An unreadable file raises its OSError, and invalid UTF-8 or JSON, or JSON that is not an object, raises
    ValueError naming the path: review findings must never read as absent, nor be overwritten, because the file
    holding them is damaged.
    """
    p = git_dir(root) / GUARD_FILE
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return {"checks": {}, "whole": {}, "grants": {}, "log": []}
    try:
        g = json.loads(data.decode("utf-8"))
    except ValueError as e:     # UnicodeDecodeError is a ValueError
        raise ValueError(f"{p}: not valid UTF-8 or JSON ({e})") from e
    if not isinstance(g, dict):
        raise ValueError(f"{p}: not a JSON object")
    return g
