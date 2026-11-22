"""The build queue's port for a job: which jobs in one worktree must take turns."""

from __future__ import annotations

import os
from pathlib import Path

_PORTS: dict = {}  # Cache only Cargo.toml/Package.swift walk results; recheck misses as folders and packages can appear.


def job_port(j: dict) -> str:
    """Return the port the build queue compares: two running jobs in one worktree with the same port take turns, so
    they never share a build database, a target folder or a test folder; "*" holds the whole tree and matches every port.

    A zone-test-one job (key "one <DIR> ..."): a DIR containing "/rust" is rust; DIR is then normalized, so "v2",
    "./v2" and "v2/" are one port; a missing worktree or DIR is swift; else walk up to the worktree root for
    Cargo.toml or Package.swift and return rust or swift for the first found, or DIR itself when there is none.
    A slot job (key "slot <name>") is its key. Any other job is "*".
    """
    key = j.get("key") or ""
    if key.startswith("slot "):
        return key
    if not key.startswith("one "):
        return "*"
    d = key.split()[1] if len(key.split()) > 1 else ""
    if "/rust" in d:
        return "rust"
    d = os.path.normpath(d)
    wt = j.get("worktree")
    if not wt:
        return "swift"
    return _PORTS.get((wt, d)) or _package_port(wt, d)


def _package_port(wt: str, d: str) -> str:
    """The port of the first package at or above DIR inside the worktree, cached when found; swift when DIR is
    missing; DIR when it is in no package."""
    root = Path(wt)
    p = root / d
    if not p.exists():
        return "swift"
    while True:
        for manifest, port in (("Cargo.toml", "rust"), ("Package.swift", "swift")):
            if (p / manifest).exists():
                _PORTS[(wt, d)] = port
                return port
        if p == root or root not in p.parents:
            return d
        p = p.parent
