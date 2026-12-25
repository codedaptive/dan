"""The crate and package folders tracked beneath a kit."""

from collections.abc import Iterable
from itertools import pairwise
from pathlib import PurePosixPath

_MANIFESTS = ("Cargo.toml", "Package.swift", "pyproject.toml")


def _excluded(below: tuple[str, ...]) -> bool:
    return "vendor" in below or ("Tests", "Fixtures") in pairwise(below)


def kit_crates(kit: str, tracked: Iterable[str]) -> list[str]:
    """Folders strictly beneath the kit that hold a tracked manifest, parents first."""
    root = PurePosixPath(kit.strip("/")).parts
    depth = len(root)
    folders = {path.parent.parts for path in map(PurePosixPath, tracked) if path.name in _MANIFESTS}
    return ["/".join(parts) for parts in sorted(folders)
            if len(parts) > depth and parts[:depth] == root and not _excluded(parts[depth:])]
