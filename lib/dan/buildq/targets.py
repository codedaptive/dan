"""sweep_stale_targets: the watchdog's removal of dead <tree>/target folders in teams that build into cargo-target.

A team with CODETEAM_CARGO_TARGET=1 builds each work order tree into <tree>/cargo-target through codeteam's cargo
wrapper, so nothing should build into <tree>/target. One found beside cargo-target is cold output from a build that
skipped the wrapper (landing builds did), and it is removed at any free space, not only below the disk floor.
"""
from pathlib import Path
from dan.buildq.artifacts import empty_trash, directory, newest_write, order_trees, real_dir
from dan.manifest import reader
from dan.timefmt.stamp import Stamp, stamp


def _opted_in_root(m, ports):
    """The worktree root of the team whose manifest is m when its [env] sets CODETEAM_CARGO_TARGET to 1, else None
    (also when the manifest cannot be read)."""
    try:
        cfg = ports.files.read_manifest(m)
    except (OSError, ValueError):
        return None
    if str((cfg.get("env") or {}).get("CODETEAM_CARGO_TARGET")) != "1":
        return None
    return ports.expand(Path(reader.landing_root(cfg, m.stem)))


def _stale(tree, busy, since, files):
    """tree/target when it is a real folder beside a cargo-target folder, the tree has no queued or running build,
    and nothing in its top two levels was written after since; else None. Activity elsewhere in the tree (a lead
    editing) does not keep it: the folder is dead output either way."""
    t = tree / "target"
    if not real_dir(t, files) or not directory(tree / "cargo-target", files):
        return None
    if str(files.resolve(tree)) in busy or newest_write(t, files) > since:
        return None
    return t


def sweep_stale_targets(manifests, q, queued_trees, runs_from, have_gb: float | None, now=None, quiet_s=1800,
                        *, ports) -> list[str]:
    """For each opted-in team, moves every stale tree/target (_stale) among its work order trees (order_trees) to the
    root's .trash, then empties each .trash that received one in the background. A team whose runners run another
    checkout's tool (runs_from) has its builds read from that checkout's queue too. Prints and returns one line per
    folder removed. have_gb is the caller's free-space figure, printed rounded in each line as "<n> GB free"; None
    means the free space is unknown, and the sweep runs the same. When q is not a folder it removes nothing and reads
    no manifest: with no queue to read it cannot tell a tree with a build queued or running from an idle one. q is
    read with ~ expanded."""
    q = ports.expand(q)
    if not directory(q, ports.files):
        return []
    now = ports.clock.now() if now is None else now
    free = "free unknown" if have_gb is None else f"{have_gb:.0f} GB free"
    done, emptied = [], set()
    for m in manifests:
        root = _opted_in_root(m, ports)
        if root is None:
            continue
        elsewhere = runs_from(m.stem)
        busy = queued_trees(q) | (queued_trees(elsewhere[0] / "run" / "queue") if elsewhere else set())
        files = ports.files
        for tree in sorted(order_trees(root, files=files)):
            t = _stale(tree, busy, now - quiet_s, files)
            if t is None:
                continue
            try:
                dest = root / ".trash" / f"{stamp(now, Stamp.TICKET)}-{tree.name}-target"
                files.ensure_folder(dest.parent)
                files.move_atomic(t, dest)
            except OSError:
                continue
            emptied.add(root)
            line = f"removed {t} (beside cargo-target; no build queued or running)"
            ports.emit(f"{stamp(now, Stamp.LOG)} disk ({free}): {line}")
            done.append(line)
    for root in sorted(emptied):
        empty_trash(root, ports.proc)
    return done
