"""Keep rebuildable build output out of Time Machine (Bob, Q-58, 2026-11-12).

Time Machine runs from Bob's hourly launchd job, and its local snapshot pins every block a backed-up file held until the
backup to the external disk ends, so build output that is backed up and then deleted still fills the disk. Measured on
moot: land/itest, land/landing-tree and DerivedData in work order trees were backed up; cargo-target was not (zone-tool's
warm clone excludes it).

`tmutil addexclusion` without -p is sticky: it marks the folder itself and goes with it when the folder is deleted. So a
folder is marked once it exists. The landing tool's own trees are marked whole when they are made (land/itest,
land/validate). A work tree's build output is marked when the tree is cut, for what its warm clone brought, and by
codeteam's hourly sweep (`exclude_team`) for what its builds made since. Nothing here pre-creates a folder: an empty
build folder would make the idle sweep run zone-clean and mark the tree cleaned before anything was built, and zone-clean
deletes the folders anyway. The build queue never calls tmutil (zone/docs/TESTING.md), so nothing here runs on it.
"""
from __future__ import annotations

import platform
import subprocess
from pathlib import Path
from typing import Iterable

# Build output at a tree's root: codeteam's tools build into DerivedData (swift-test-xcode, xcodebuild
# -derivedDataPath) and cargo-target (codeteam-slot's CARGO_TARGET_DIR); .codegraph is the CodeGraph index, rebuilt
# from the tree.
ROOT_DIRS = ("DerivedData", "cargo-target", "target", ".build", "node_modules", ".codegraph")
# Build output beside each tracked package manifest.
BESIDE = {"Package.swift": ".build", "Cargo.toml": "target", "package.json": "node_modules"}
# Trees the landing tool makes for itself under <root>/land: marked whole. landing-tree is v5.1's, still on disk.
LAND_TREES = ("itest", "landing-tree", "validate")
BATCH = 400          # paths per tmutil call, well inside the argument limit


def build_dirs(tree: Path) -> list[Path]:
    """The build output folders that exist in a work tree: ROOT_DIRS at its root, and .build, target and node_modules
    beside each Package.swift, Cargo.toml and package.json git tracks there."""
    tree = Path(tree)
    found = {tree / d for d in ROOT_DIRS}
    try:
        r = subprocess.run(["git", "-C", str(tree), "ls-files", "-z", "--", *(f":(glob)**/{m}" for m in BESIDE)],
                           capture_output=True, text=True, timeout=60)
        names = r.stdout.split("\0") if r.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        names = []
    for name in filter(None, names):
        p = Path(name)
        found.add(tree / p.parent / BESIDE[p.name])
    return sorted(p for p in found if p.is_dir() and not p.is_symlink())


def exclude(paths: Iterable[Path]) -> int:
    """Mark each folder with `tmutil addexclusion` (sticky), a batch per call; returns how many were given. Best
    effort: Time Machine's answer never stops the caller. Nothing to do on other systems."""
    paths = [str(p) for p in paths]
    if not paths or platform.system() != "Darwin":
        return 0
    for i in range(0, len(paths), BATCH):
        try:
            subprocess.run(["tmutil", "addexclusion", *paths[i:i + BATCH]], capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return 0
    return len(paths)


def team_paths(root: Path, repo: Path) -> list[Path]:
    """What a team keeps out of Time Machine: its land trees whole, and the build output of every other worktree of
    the repo under its root (work order, lane and lead trees). A worktree outside the root is another team's."""
    root = Path(root).resolve()
    land = root / "land"
    paths = [land / d for d in LAND_TREES if (land / d).is_dir()]
    try:
        r = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True, text=True,
                           timeout=60)
        lines = r.stdout.splitlines() if r.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        lines = []
    for line in lines:
        if not line.startswith("worktree "):
            continue
        tree = Path(line[len("worktree "):])
        try:
            rp = tree.resolve()
        except OSError:
            continue
        if not str(rp).startswith(str(root) + "/") or str(rp).startswith(str(land) + "/") or not rp.is_dir():
            continue
        paths.extend(build_dirs(tree))
    return paths


def exclude_team(root: Path, repo: Path) -> int:
    """Mark every land tree and every work tree's build output of the team at root; returns how many were given."""
    return exclude(team_paths(root, repo))
