"""Every review finding recorded in a worktree's test guards' state file."""
import subprocess

from zone_tool._guards_load import _guards_load

_FIELDS = ("where", "severity", "owner", "text", "wo", "kind", "reason")


def review_findings(folder) -> list[dict]:
    """Every finding of every recorded review row, in file order.

    Each is {"where", "severity", "owner", "text", "wo", "kind", "reason"}; land's removal hold picks those of
    kind "security". [] when the folder is gone or not a git worktree, so the hold never crashes on a folder,
    and when it has no guard file or no reviews.
    """
    try:
        rows = _guards_load(folder).get("reviews", [])
    except (subprocess.CalledProcessError, OSError):
        return []
    return [
        {k: f.get(k) for k in _FIELDS}
        for row in rows if isinstance(row, dict)
        for f in row.get("findings", []) if isinstance(f, dict)
    ]
