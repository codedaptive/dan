"""sweep_stale_targets: the watchdog's removal of dead <tree>/target folders in teams that build into cargo-target.

A team with CODETEAM_CARGO_TARGET=1 builds each work order tree into <tree>/cargo-target through codeteam's cargo
wrapper, so nothing should build into <tree>/target. One found beside cargo-target is cold output from a build that
skipped the wrapper (landing builds did), and it is removed at any free space, not only below the disk floor.
"""
import os
import shlex
import subprocess
import time
from dan.manifest import reader
from pathlib import Path

from codeteam_newest_write import directory, real_dir, newest_write
from codeteam_order_trees import order_trees

def _opted_in_root(m, ports):
    """The worktree root of the team whose manifest is m when its [env] sets CODETEAM_CARGO_TARGET to 1, else None
    (also when the manifest cannot be read)."""
    try:
        cfg = ports.files.read_manifest(m) if ports else reader.loads(m.read_text())
    except (OSError, ValueError):
        return None
    if str((cfg.get("env") or {}).get("CODETEAM_CARGO_TARGET")) != "1":
        return None
    return (ports.expand if ports else Path.expanduser)(Path(reader.landing_root(cfg, m.stem)))


def _stale(tree, busy, since, files=None):
    """tree/target when it is a real folder beside a cargo-target folder, the tree has no queued or running build,
    and nothing in its top two levels was written after since; else None. Activity elsewhere in the tree (a lead
    editing) does not keep it: the folder is dead output either way."""
    t = tree / "target"
    if not real_dir(t, files) or not directory(tree / "cargo-target", files):
        return None
    if (str(files.resolve(tree)) if files else os.path.realpath(tree)) in busy or newest_write(t, files) > since:
        return None
    return t


def sweep_stale_targets(manifests, q, queued_trees, runs_from, have_gb: float | None, now=None, quiet_s=1800,
                        popen=subprocess.Popen, *, ports=None) -> list[str]:
    """For each opted-in team, moves every stale tree/target (_stale) among its work order trees (order_trees) to the
    root's .trash, then empties each .trash that received one in the background. A team whose runners run another
    checkout's tool (runs_from) has its builds read from that checkout's queue too. Prints and returns one line per
    folder removed. have_gb is the caller's free-space figure, printed rounded in each line as "<n> GB free"; None
    means the free space is unknown, and the sweep runs the same. When q is not a folder it removes nothing and reads
    no manifest: with no queue to read it cannot tell a tree with a build queued or running from an idle one. q is
    read with ~ expanded."""
    q = ports.expand(q) if ports else Path(q).expanduser()
    if not directory(q, ports.files if ports else None):
        return []
    now = time.time() if now is None else now
    stamp = time.localtime(now)
    free = "free unknown" if have_gb is None else f"{have_gb:.0f} GB free"
    done, emptied = [], set()
    for m in manifests:
        root = _opted_in_root(m, ports)
        if root is None:
            continue
        elsewhere = runs_from(m.stem)
        busy = queued_trees(q) | (queued_trees(elsewhere[0] / "run" / "queue") if elsewhere else set())
        files = ports.files if ports else None
        for tree in sorted(order_trees(root, files=files) if files else order_trees(root)):
            t = _stale(tree, busy, now - quiet_s, files)
            if t is None:
                continue
            try:
                dest = root / ".trash" / f"{time.strftime('%Y%m%d-%H%M%S', stamp)}-{tree.name}-target"
                if files:
                    files.ensure_folder(dest.parent)
                    files.move_atomic(t, dest)
                else:
                    dest.parent.mkdir(exist_ok=True)
                    t.rename(dest)
            except OSError:
                continue
            emptied.add(root)
            line = f"removed {t} (beside cargo-target; no build queued or running)"
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S', stamp)} disk ({free}): {line}", flush=True)
            done.append(line)
    for root in sorted(emptied):
        argv = ["sh", "-c", f"rm -rf {shlex.quote(str(root / '.trash'))}/*"]
        if ports:
            ports.proc.spawn_detached(argv)
        else:
            popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return done
