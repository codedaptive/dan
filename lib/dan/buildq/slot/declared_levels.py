from pathlib import Path

from dan.buildq.slot.worktree import build_worktree
from dan.model.jin_levels import jin_levels


def declared_levels(ports):
    top = build_worktree(ports)
    if not top:
        return None
    try:
        text = ports.files.read_text(Path(top) / "jin.toml")
    except Exception:
        return None
    return jin_levels(text)
