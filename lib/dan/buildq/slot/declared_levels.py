import tomllib
from pathlib import Path

from dan.buildq.slot.worktree import build_worktree


def declared_levels(ports):
    top = build_worktree(ports)
    if not top:
        return None
    try:
        levels = tomllib.loads(ports.files.read_text(Path(top) / "jin.toml")).get("levels")
    except Exception:
        return None
    if not isinstance(levels, list) or not all(isinstance(v, str) for v in levels):
        return None
    return levels
