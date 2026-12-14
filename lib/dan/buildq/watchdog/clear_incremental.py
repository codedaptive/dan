"""clear_incremental: the one-off clear of the incremental folders in Rust teams' jj-integration and request trees
(spec section 2 of SPEC-cargo-incremental); they are cache only.

It runs once, by hand, after the spec's change is published (`python3 -m buildq.watchdog.clear_incremental` from a
checkout's bin/). It is not part of the watchdog's pass. A tree with a build queued or running is left whole.
"""
import sys
from functools import partial
from pathlib import Path

from dan.buildq.folders import real_folder
from dan.buildq.watchdog.queued_trees import queued_trees
from dan.buildq.watchdog.runs_from import runs_from as lookup_runner
from dan.manifest import reader

# The manifest's [env] entry that puts a team's Rust builds in <worktree>/cargo-target: the mark of a Rust team.
RUST_ENV = "CODETEAM_CARGO_TARGET"


def _real_dirs(ports, folder):
    """The real folders (not symlinks) in folder, sorted; none when folder is not a real folder."""
    if not real_folder(ports.files, folder):
        return []
    return sorted(p for p in ports.files.glob(folder, "*") if real_folder(ports.files, p))


def _rust_root(ports, m):
    """The worktree root of m's team when m reads as a Rust team's manifest, else None."""
    try:
        cfg = ports.files.read_manifest(m)
    except (OSError, ValueError):
        return None
    if cfg.get("env", {}).get(RUST_ENV) != "1":
        return None
    return Path(ports.expand(reader.landing_root(cfg, m.stem)))


def _trees(ports, root):
    """root's integration tree and every request tree under root/wo, real folders only, sorted."""
    integration = root / "jj-integration"
    found = [integration] if real_folder(ports.files, integration) else []
    return sorted(found + [t for zone in _real_dirs(ports, root / "wo") for t in _real_dirs(ports, zone)])


def _incremental(ports, tree):
    """Every real incremental folder under tree/cargo-target, at <profile>/incremental and
    <triple>/<profile>/incremental. The second level is read under every first-level folder, not only triples, so a
    folder named incremental at that depth under a profile is removed too; the clear does not check who wrote it."""
    profiles = _real_dirs(ports, tree / "cargo-target")
    profiles += [p for triple in profiles for p in _real_dirs(ports, triple)]
    return sorted(f for p in profiles if real_folder(ports.files, f := p / "incremental"))


def _size(ports, folder):
    """The lstat bytes of every file under folder, never following a symlink."""
    return sum(ports.files.info(p, follow=False).size for p in ports.files.walk_files(folder))


def clear_incremental(ports, manifest_paths, q, runs_from=None, out=sys.stdout) -> int:
    """Remove the incremental folders of every idle tree of each Rust team in manifest_paths, printing a line per
    folder freed and per tree or team skipped, then the total; returns the bytes freed. A tree is busy when the build
    queue at q, or the queue of the checkout the team's runners run from (runs_from), has a build queued or running in
    it. A team whose last queue folder is missing is skipped whole."""
    lookup = runs_from or partial(lookup_runner, ports)
    total = 0
    for m in manifest_paths:
        root = _rust_root(ports, Path(m))
        if root is None:
            continue
        elsewhere = lookup(Path(m).stem)
        queues = [Path(q)] + ([Path(elsewhere[0]) / "run" / "queue"] if elsewhere else [])
        if not ports.files.exists(queues[-1]) or not ports.files.info(queues[-1]).is_dir:
            # With that queue unread, a tree with a build queued there cannot be told from an idle one.
            print(f"skipped {root}: no build queue at {queues[-1]}", file=out)
            continue
        for tree in _trees(ports, root):
            if str(ports.files.resolve(tree)) in set().union(*(queued_trees(ports, x) for x in queues)):
                print(f"skipped {tree}: a build is queued or running", file=out)
                continue
            for folder in _incremental(ports, tree):
                size = _size(ports, folder)
                ports.files.remove_tree(folder)
                total += size
                print(f"freed {size} {folder}", file=out)
    print(f"freed {total} bytes in total", file=out)
    return total
