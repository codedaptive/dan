"""The package that holds a folder of the worktree (package_of)."""
from pathlib import Path


def package_of(root: Path, d: str, *, ports) -> Path | None:
    """Return the nearest folder at or above DIR holding Package.swift or Cargo.toml, or None if there is
    none inside the worktree or it is the worktree itself. If DIR lies in a direct child of that folder
    (including the worktree root as parent) with a git-tracked pyproject.toml, return that child instead."""
    rroot = ports.files.resolve(root)
    p = ports.files.resolve(root / d)
    child = None
    while not (ports.files.exists(p / "Package.swift") or ports.files.exists(p / "Cargo.toml")):
        if p == rroot or rroot not in p.parents:
            return None
        p, child = p.parent, p
    if (child is not None and ports.files.exists(child / "pyproject.toml")
            and ports.git.files(str(rroot), paths=((child / "pyproject.toml").relative_to(rroot).as_posix(),))):
        return child
    return None if p == rroot else p
