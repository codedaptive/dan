"""The nearest package or project root that holds a folder of the worktree (read_scope_root)."""
from pathlib import Path

_MARKERS = ("Package.swift", "Cargo.toml", "pyproject.toml")


def read_scope_root(root: Path, d: str, *, ports) -> Path | None:
    """The nearest folder at or above DIR that holds a Package.swift, Cargo.toml or pyproject.toml, or None when
    there is none inside the worktree or it is the worktree itself."""
    rroot = ports.files.resolve(root)
    p = ports.files.resolve(root / d)
    while not any(ports.files.exists(p / m) for m in _MARKERS):
        if p == rroot or rroot not in p.parents:
            return None
        p = p.parent
    return None if p == rroot else p
