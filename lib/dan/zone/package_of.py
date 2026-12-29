"""The package that holds a folder of the worktree (package_of)."""
from pathlib import Path

from dan.zone.ports import TrackedFiles


def package_of(root: Path, d: str, *, ports, tracked: TrackedFiles,
               manifests: tuple[str, ...] = ("Package.swift", "Cargo.toml"), at_root: bool = False) -> Path | None:
    """Return the nearest folder at or above DIR holding one of manifests, or None if there is none inside the
    worktree, or if it is the worktree itself and at_root is false. If DIR lies in a direct child of that folder
    (including the worktree root as parent) with a git-tracked pyproject.toml, return that child instead."""
    rroot = ports.files.resolve(root)
    p = ports.files.resolve(root / d)
    child = None
    while not any(ports.files.exists(p / name) for name in manifests):
        if p == rroot or rroot not in p.parents:
            return None
        p, child = p.parent, p
    if (child is not None and ports.files.exists(child / "pyproject.toml")
            and tracked.files(str(rroot), paths=((child / "pyproject.toml").relative_to(rroot).as_posix(),))):
        return child
    return None if p == rroot and not at_root else p
