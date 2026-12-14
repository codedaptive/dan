"""clear_incremental: the one-off clear of the incremental folders in Rust teams' jj-integration and request trees
(spec section 2 of SPEC-cargo-incremental); they are cache only.

It runs once, by hand, after the spec's change is published (`python3 -m buildq.watchdog.clear_incremental` from a
checkout's bin/). It is not part of the watchdog's pass. A tree with a build queued or running is left whole.
"""
import os
import shutil
import sys
from pathlib import Path

from buildq.repo_root import ROOT

# Run with -m from bin/, share/ is not on the path; prefer this checkout's share over one in the working directory.
sys.path.insert(0, str(ROOT / "share"))
sys.path.insert(0, str(ROOT / "lib"))
from dan.manifest import reader
from buildq.watchdog.queued_trees import queued_trees
from buildq.watchdog.runs_from import runs_from

# The manifest's [env] entry that puts a team's Rust builds in <worktree>/cargo-target: the mark of a Rust team.
RUST_ENV = "CODETEAM_CARGO_TARGET"


def _real_dirs(folder):
    """The real folders (not symlinks) in folder, sorted; none when folder is not a real folder."""
    if not folder.is_dir() or folder.is_symlink():
        return []
    return sorted(p for p in folder.iterdir() if p.is_dir() and not p.is_symlink())


def _rust_root(m):
    """The worktree root of m's team when m reads as a Rust team's manifest, else None."""
    try:
        cfg = reader.loads(m.read_text())
    except (OSError, ValueError):
        return None
    if cfg.get("env", {}).get(RUST_ENV) != "1":
        return None
    return Path(os.path.expanduser(reader.landing_root(cfg, m.stem)))


def _trees(root):
    """root's integration tree and every request tree under root/wo, real folders only, sorted."""
    integration = root / "jj-integration"
    found = [integration] if integration.is_dir() and not integration.is_symlink() else []
    return sorted(found + [t for zone in _real_dirs(root / "wo") for t in _real_dirs(zone)])


def _incremental(tree):
    """Every real incremental folder under tree/cargo-target, at <profile>/incremental and
    <triple>/<profile>/incremental. The second level is read under every first-level folder, not only triples, so a
    folder named incremental at that depth under a profile is removed too; the clear does not check who wrote it."""
    profiles = _real_dirs(tree / "cargo-target")
    profiles += [p for triple in profiles for p in _real_dirs(triple)]
    return sorted(f for p in profiles if (f := p / "incremental").is_dir() and not f.is_symlink())


def _size(folder):
    """The lstat bytes of every file under folder, never following a symlink."""
    return sum((Path(d) / f).lstat().st_size for d, _, files in os.walk(folder) for f in files)


def clear_incremental(manifest_paths, q, runs_from=runs_from, out=sys.stdout) -> int:
    """Remove the incremental folders of every idle tree of each Rust team in manifest_paths, printing a line per
    folder freed and per tree or team skipped, then the total; returns the bytes freed. A tree is busy when the build
    queue at q, or the queue of the checkout the team's runners run from (runs_from), has a build queued or running in
    it. A team whose last queue folder is missing is skipped whole."""
    total = 0
    for m in manifest_paths:
        root = _rust_root(Path(m))
        if root is None:
            continue
        elsewhere = runs_from(Path(m).stem)
        queues = [Path(q)] + ([Path(elsewhere[0]) / "run" / "queue"] if elsewhere else [])
        if not queues[-1].is_dir():
            # With that queue unread, a tree with a build queued there cannot be told from an idle one.
            print(f"skipped {root}: no build queue at {queues[-1]}", file=out)
            continue
        for tree in _trees(root):
            if os.path.realpath(tree) in set().union(*(queued_trees(x) for x in queues)):
                print(f"skipped {tree}: a build is queued or running", file=out)
                continue
            for folder in _incremental(tree):
                size = _size(folder)
                shutil.rmtree(folder)
                total += size
                print(f"freed {size} {folder}", file=out)
    print(f"freed {total} bytes in total", file=out)
    return total


if __name__ == "__main__":
    from buildq.queue_dir import queue_dir
    from buildq.watchdog.manifests import manifests
    clear_incremental(manifests(), queue_dir())
