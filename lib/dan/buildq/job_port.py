"""The build queue's port for a job: which jobs in one worktree must take turns."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

_LANE_PORT = "lane tests"  # One port for every lane key; no folder port (one word, no spaces), "*" or "slot <name>" equals it.


def job_port(j: dict, *, files, cache) -> str:
    """Return the port the build queue compares: two running jobs in one worktree with the same port take turns, so
    they never share a build database, a target folder or a test folder (bar the known collision below); "*" holds
    the whole tree and matches every port.

    A zone-test-one job (key "one <DIR> ...") uses rust for DIR containing "/rust", otherwise the nearest
    Cargo.toml or Package.swift up to the worktree root selects rust or swift. With CODETEAM_SWIFT_BUILD_ROOT=package,
    Package.swift selects "swift <root>" relative to the worktree ("swift ." at its root); a DIR outside the tree
    or a lookup error falls back to swift. A missing worktree or DIR gives swift; a folder without a package uses
    normalized DIR, so "v2", "./v2" and "v2/" are one port.
    A repo job (key "repo <DIR> test-group=<g> ...") runs DIR's top-level scripts and, unless only= narrows it,
    pytest over all of DIR, subfolders included; it gets the port a zone-test-one job on that DIR gets. A lane job
    (key "lane ...") runs its lane's own test command, which may touch anything, so every lane key gets _LANE_PORT
    and lane jobs take turns with each other. That lets land's Stage 2 lane and repo steps run side by side in one
    tree. A slot job (key "slot <name>") is its key. Any other job is "*".

    Known collision: a lane job does not hold the whole tree, so a one or repo job of the same tree on another port
    can run beside it, even where the lane's command reads that folder or builds into shared state. What bounds it:
    per zone, land queues that zone's lane key or its one-keys, never both (dan.landing.landing.checks);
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
    words = key.split()
    d = words[1] if len(words) > 1 else ""
    if "/rust" in d:
        return "rust"
    wt = j.get("worktree")
    env = j.get("env")
    if isinstance(env, Mapping) and env.get("CODETEAM_SWIFT_BUILD_ROOT") == "package":
        try:
            return _scoped_port(wt, d, files, cache)
        except (OSError, ValueError, RuntimeError):
            return "swift"
    if not wt:
        return "swift"
    return _package_port(wt, os.path.normpath(d), files, cache)


def _scoped_port(wt, d, files, cache) -> str:
    if not wt or not d:
        return "swift"
    relative = files.resolve(Path(wt) / d).relative_to(files.resolve(wt))
    return _package_port(wt, os.path.normpath(d), files, cache, relative=relative)


def _package_port(wt, d, files, cache, *, relative: Path | None = None) -> str:
    """Cache the nearest manifest kind and root, not the job's choice of port."""
    folder = d if relative is None else str(relative)
    if (wt, folder) not in cache:
        root = Path(wt)
        p = root / folder
        if not files.exists(p):
            return "swift"
        package = _nearest_package(root, p, files.exists)
        if package is None:
            return d
        cache[wt, folder] = package
    kind, package_root = cache[wt, folder]
    if relative is not None and kind == "swift":
        return f"swift {package_root.relative_to(wt)}"
    return kind


def _nearest_package(root, p, exists):
    while True:
        for manifest, kind in (("Cargo.toml", "rust"), ("Package.swift", "swift")):
            if exists(p / manifest):
                return kind, p
        if p == root or root not in p.parents:
            return None
        p = p.parent
