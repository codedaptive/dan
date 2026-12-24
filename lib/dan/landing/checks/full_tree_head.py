from pathlib import Path

from dan.landing.folders.changes import uncommitted
from dan.ports.landing import LandingPorts


def full_tree_head(ports: LandingPorts, rec: object, top: Path, head: str | RuntimeError) -> str | None:
    """head when top is the sparse request folder of rec with a readable HEAD, so the check runs in a full tree at it;
    else None. Raises RuntimeError naming the paths when that folder holds unsaved work."""
    if not (isinstance(rec, dict) and rec.get("tree") == str(top)) or isinstance(head, RuntimeError):
        return None
    if ports.git_history.sparse_paths(str(top)) == (".",):
        return None
    if dirty := uncommitted(ports, {"tree": str(top), "paths": rec.get("paths")}, except_records=True):
        raise RuntimeError(f"uncommitted changes in {top}; commit them (ccwuji save) first: {', '.join(dirty.splitlines())}")
    return head
