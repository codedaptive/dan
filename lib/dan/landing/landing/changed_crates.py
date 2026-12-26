import posixpath
from collections.abc import Iterable
from pathlib import Path

from dan.integration.crate_folders import crate_folders
from dan.ports.landing import LandingPorts


def changed_crates(ports: LandingPorts, tree: str | Path, files: Iterable[str], base: str | None) -> list[str] | None:
    """The tree-relative crate folders the changed Cargo.toml and Cargo.lock files name, in order, once each. A file
    missing at the base or at HEAD names none. None when any other file cannot be placed: every root is reached."""
    crates = {}
    for path in files:
        if posixpath.basename(path) not in ("Cargo.toml", "Cargo.lock"):
            continue
        folders, cause = crate_folders(tree, path, base, ports=ports)
        if folders is not None:
            crates.update(dict.fromkeys(folders))
        elif cause not in ("missing-at-base", "missing-at-head"):
            return None
    return list(crates)
