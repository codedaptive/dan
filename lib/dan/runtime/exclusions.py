"""Keep rebuildable build output out of Time Machine (Bob, Q-58, 2026-11-12).

Time Machine runs from Bob's hourly launchd job, and its local snapshot pins every block a backed-up file held until the
backup to the external disk ends, so build output that is backed up and then deleted still fills the disk. Measured on
moot: land/itest, land/landing-tree and DerivedData in work order trees were backed up; cargo-target was not (zone-tool's
warm clone excludes it).

A sticky exclusion (CSBackupSetItemExcluded with excludeByPath false, what `tmutil addexclusion` without -p does) marks
the folder itself and goes with it when the folder is deleted. So a folder is marked once it exists. The landing tool's
own trees are marked whole when they are made (land/itest, land/validate). A work tree's build output is marked when the
tree is cut, for what its warm clone brought, and by codeteam's hourly sweep (`exclude_team`) for what its builds made
since. Nothing here pre-creates a folder: an empty build folder would make the idle sweep run zone-clean and mark the tree
cleaned before anything was built, and zone-clean deletes the folders anyway. The build queue never marks anything
(zone/docs/TESTING.md: nothing on the queue path calls tmutil), so nothing here runs on it.

Measured 2026-11-12: `tmutil addexclusion` took 11 s per folder, even for one already marked (33 s for three), so a
team's ~230 folders would take 42 min; CoreServices' CSBackupSetItemExcluded wrote the same mark
(com.apple.metadata:com_apple_backup_excludeItem, "com.apple.backupd") on two folders in 67 ms, and `tmutil isexcluded`
reports them excluded. So the API marks, and tmutil is the fallback where the API cannot be loaded.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from dan.model.errors import ProcessError
from dan.ports.session import BackupPorts

# Build output at a tree's root: codeteam's tools build into DerivedData (swift-test-xcode, xcodebuild
# -derivedDataPath) and cargo-target (codeteam-slot's CARGO_TARGET_DIR); .codegraph is the CodeGraph index, rebuilt
# from the tree.
ROOT_DIRS = ("DerivedData", "cargo-target", "target", ".build", "node_modules", ".codegraph")
# Build output beside each tracked package manifest.
BESIDE = {"Package.swift": ".build", "Cargo.toml": "target", "package.json": "node_modules"}
# Trees the landing tool makes for itself under <root>/land: marked whole. landing-tree is v5.1's, still on disk.
LAND_TREES = ("itest", "landing-tree", "validate")
BATCH = 400          # paths per tmutil call, well inside the argument limit


def build_dirs(ports: BackupPorts, tree: Path) -> list[Path]:
    """The build output folders that exist in a work tree: ROOT_DIRS at its root, and .build, target and node_modules
    beside each Package.swift, Cargo.toml and package.json git tracks there."""
    tree = Path(tree)
    found = {tree / d for d in ROOT_DIRS}
    try:
        r = ports.proc.capture(['git', '-C', str(tree), 'ls-files', '-z', '--', *(f':(glob)**/{m}' for m in BESIDE)])
        names = r.stdout.split("\0") if r.returncode == 0 else []
    except OSError:
        names = []
    for name in filter(None, names):
        p = Path(name)
        found.add(tree / p.parent / BESIDE[p.name])
    return sorted(p for p in found if ports.files.is_dir(p) and not ports.files.is_link(p))


def exclude(ports: BackupPorts, paths: Iterable[Path]) -> int:
    """Mark each folder (sticky; `mark`, then `tmutil addexclusion` for any the API refused, a batch per call); returns
    how many were given. Best effort: Time Machine's answer never stops the caller. Nothing to do on other systems."""
    paths = [str(p) for p in paths]
    if not paths or ports.backup.system() != "Darwin":
        return 0
    left = ports.backup.mark(paths)
    for i in range(0, len(left), BATCH):
        try:
            ports.proc.run(["tmutil", "addexclusion", *left[i:i + BATCH]], stdin=None)
        except ProcessError:
            return len(paths) - len(left) + i
    return len(paths)


def team_paths(ports: BackupPorts, root: Path, repo: Path) -> list[Path]:
    """What a team keeps out of Time Machine: its land trees whole, and the build output of every other worktree of
    the repo under its root (work order, lane and lead trees). A worktree outside the root is another team's."""
    root = ports.files.resolve(Path(root))
    land = root / "land"
    paths = [land / d for d in LAND_TREES if ports.files.is_dir(land / d)]
    try:
        r = ports.proc.capture(['git', '-C', str(repo), 'worktree', 'list', '--porcelain'])
        lines = r.stdout.splitlines() if r.returncode == 0 else []
    except OSError:
        lines = []
    for line in lines:
        if not line.startswith("worktree "):
            continue
        tree = Path(line[len("worktree "):])
        try:
            rp = ports.files.resolve(tree)
        except OSError:
            continue
        if not str(rp).startswith(str(root) + "/") or str(rp).startswith(str(land) + "/") or not ports.files.is_dir(rp):
            continue
        paths.extend(build_dirs(ports, tree))
    return paths


def tm_exclude_team(ports: BackupPorts, t) -> None:
    """The hourly sweep marks output created after worktrees were cut."""
    exclude(ports, team_paths(ports, t.root, t.repo))
