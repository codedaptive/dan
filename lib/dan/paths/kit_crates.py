"""The crate and package folders tracked beneath a kit."""

from collections.abc import Iterable
from itertools import pairwise
from pathlib import PurePosixPath

from dan.paths.code_package_folder import PACKAGE_MARKERS


def _excluded(below: tuple[str, ...]) -> bool:
    return "vendor" in below or ("Tests", "Fixtures") in pairwise(below)


def kit_crates(kit: str, tracked: Iterable[str]) -> list[str]:
    """Folders strictly beneath the kit that hold a tracked manifest, parents first."""
    root = PurePosixPath(kit.strip("/")).parts
    depth = len(root)
    folders = {path.parent.parts for path in map(PurePosixPath, tracked) if path.name in PACKAGE_MARKERS}
    return ["/".join(parts) for parts in sorted(folders)
            if len(parts) > depth and parts[:depth] == root and not _excluded(parts[depth:])]
