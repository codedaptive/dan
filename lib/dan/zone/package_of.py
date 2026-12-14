"""The package that holds a folder of the worktree (package_of)."""
from pathlib import Path


def package_of(root: Path, d: str, *, ports) -> Path | None:
    """The folder at or above DIR that holds a Package.swift or Cargo.toml, or None when there is none inside the
    worktree or it is the worktree itself."""
    rroot = ports.files.resolve(root)
    p = ports.files.resolve(root / d)
    while not (ports.files.exists(p / "Package.swift") or ports.files.exists(p / "Cargo.toml")):
        if p == rroot or rroot not in p.parents:
            return None
        p = p.parent
    return None if p == rroot else p
