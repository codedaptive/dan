import posixpath
from collections.abc import Iterable
from pathlib import Path

from dan.ports.landing import LandingPorts


def changed_crates(ports: LandingPorts, tree: str | Path, files: Iterable[str], base: str | None) -> list[str] | None:
    """The tree-relative crate folders the changed Cargo.toml and Cargo.lock files reach against base, in order, once
    each, as the landing's unscoped reach answers them. None when any file's reach cannot be told: every root."""
    crates = {}
    for path in files:
        if posixpath.basename(path) not in ("Cargo.toml", "Cargo.lock"):
            continue
        folders, _cause = ports.reach_answer(tree, path, base, (), lambda folder: {folder})
        if folders is None:
            return None
        crates.update(dict.fromkeys(sorted(folders)))
    return list(crates)
