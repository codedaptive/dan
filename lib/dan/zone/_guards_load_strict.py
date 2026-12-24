"""The test guards' state of a worktree, read from its git dir; a guard file that cannot be read raises."""
import errno
import json

from dan.zone.guard_paths import guard_paths


def _guards_load_strict(root, *, ports) -> dict:
    p = guard_paths(root, ports=ports)
    try:
        data = ports.files.read_bytes(p)
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
        return {"checks": {}, "whole": {}, "grants": {}, "log": []}
    try:
        g = json.loads(data.decode("utf-8"))
    except ValueError as e:
        raise ValueError(f"{p}: not valid UTF-8 or JSON ({e})") from e
    if not isinstance(g, dict):
        raise ValueError(f"{p}: not a JSON object")
    return g
