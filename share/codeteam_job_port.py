"""The build queue's port for a job: which jobs in one worktree must take turns."""

from __future__ import annotations

import os
from pathlib import Path

_PORTS: dict = {}  # Cache only Cargo.toml/Package.swift walk results; recheck misses as folders and packages can appear.
_LANE_PORT = "lane tests"  # One port for every lane key; no folder port (one word, no spaces), "*" or "slot <name>" equals it.


def job_port(j: dict, *, files=None) -> str:
    """Return the port the build queue compares: two running jobs in one worktree with the same port take turns, so
    they never share a build database, a target folder or a test folder (bar the known collision below); "*" holds
    the whole tree and matches every port.

    A zone-test-one job (key "one <DIR> ..."): a DIR containing "/rust" is rust; DIR is then normalized, so "v2",
    "./v2" and "v2/" are one port; a missing worktree or DIR is swift; else walk up to the worktree root for
    Cargo.toml or Package.swift and return rust or swift for the first found, or DIR itself when there is none.
    A repo job (key "repo <DIR> test-group=<g> ...") runs DIR's top-level scripts and, unless only= narrows it,
    pytest over all of DIR, subfolders included; it gets the port a zone-test-one job on that DIR gets. A lane job
    (key "lane ...") runs its lane's own test command, which may touch anything, so every lane key gets _LANE_PORT
    and lane jobs take turns with each other. That lets land's Stage 2 lane and repo steps run side by side in one
    tree. A slot job (key "slot <name>") is its key. Any other job is "*".

    Known collision: a lane job does not hold the whole tree, so a one or repo job of the same tree on another port
    can run beside it, even where the lane's command reads that folder or builds into shared state. What bounds it:
    per zone, land queues that zone's lane key or its one-keys, never both (bin/land_v55/core/landing/zone_tests.py);
    the repo jobs it queues beside a lane key run the team's tests/unit and tests/integration folders
    (repo_test_steps), and that overlap is what this port is for. Across zones a lane key of one zone can run beside
    another zone's one-keys in one tree on another port; Orc #14061 accepted that overlap.
    """
    key = j.get("key") or ""
    if key.startswith("slot "):
        return key
    if key.startswith("lane "):
        return _LANE_PORT
    if not key.startswith(("one ", "repo ")):
        return "*"
    d = key.split()[1] if len(key.split()) > 1 else ""
    if "/rust" in d:
        return "rust"
    d = os.path.normpath(d)
    wt = j.get("worktree")
    if not wt:
        return "swift"
    return _PORTS.get((wt, d)) or _package_port(wt, d, files)


def _package_port(wt: str, d: str, files=None) -> str:
    """The port of the first package at or above DIR inside the worktree, cached when found; swift when DIR is
    missing; DIR when it is in no package."""
    root = Path(wt)
    p = root / d
    exists = files.exists if files else Path.exists
    if not exists(p):
        return "swift"
    while True:
        for manifest, port in (("Cargo.toml", "rust"), ("Package.swift", "swift")):
            if exists(p / manifest):
                _PORTS[(wt, d)] = port
                return port
        if p == root or root not in p.parents:
            return d
        p = p.parent
