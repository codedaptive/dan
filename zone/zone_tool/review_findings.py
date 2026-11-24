"""Every review finding recorded in a worktree's test guards' state file."""
import subprocess

from zone_tool._guards_load_strict import _guards_load_strict

_FIELDS = ("where", "severity", "owner", "text", "wo", "kind", "reason")


def _list(v) -> list:
    return v if isinstance(v, list) else []


def review_findings(folder) -> list[dict]:
    """Every finding of every recorded review row, in file order.

    Each is {"where", "severity", "owner", "text", "wo", "kind", "reason"}; land's removal hold is to pick those of
    kind "security". [] when the folder is gone or no git repository is found at it, and when it has no guard file
    or no reviews; a folder inside a worktree reads that worktree's guard file. A guard file that cannot be read or
    parsed raises rather than reading as no findings.
    """
    try:
        g = _guards_load_strict(folder)
    except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
        return []
    return [
        {k: f.get(k) for k in _FIELDS}
        for row in _list(g.get("reviews")) if isinstance(row, dict)
        for f in _list(row.get("findings")) if isinstance(f, dict)
    ]
