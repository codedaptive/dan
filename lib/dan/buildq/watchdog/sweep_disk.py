import shlex
from pathlib import Path

from dan.buildq.folders import real_folder
from dan.model.errors import GitError
from dan.paths.build_output import BUILD_OUTPUT_DIRS
from dan.paths.env_name import env_name
from dan.paths.is_build_output import is_build_output
from dan.paths.queue import queue_path
from dan.buildq.watchdog.busy_land_clones import busy_land_clones
from dan.buildq.watchdog.constants import (
    DISK_IDLE_S,
    DISK_MIN_GB,
    LAND_DISK_MIN_GB,
)
from dan.buildq.watchdog.free_gb import free_gb
from dan.buildq.watchdog.land_clones import land_clones
from dan.buildq.watchdog.last_active import last_active
from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.queued_trees import queued_trees
from dan.buildq.watchdog.runs_from import runs_from
from dan.manifest import reader
from dan.timefmt.stamp import Stamp, stamp


def _sweepable(files, git, tree, name):
    """Whether git tracks nothing in the folder; a tree with no .git entry that git does not know tracks nothing, and
    a checkout git cannot read keeps its folders."""
    try:
        return is_build_output(git, str(tree), name)
    except GitError:
        pass
    marker = tree / ".git"
    if files.is_link(marker) or files.exists(marker):
        return False
    try:
        return not git.inside_worktree(str(tree))
    except GitError:
        return False


def sweep_disk(ports, teams=None, q=None, min_gb=None, idle_s=None, free=None, land_min_gb=None, devlop=None, agents=None):
    """When free disk is below min_gb: the build output of every work order tree with no queued or running build and
    nothing touched for idle_s is moved to its team's .trash and removed in the background, oldest tree first. Below
    land_min_gb, the landing tool's own clones (land_clones) are swept the same way, except one a live Stage 5 or 6
    run of the same team (by manifest name) holds (busy_land_clones). A team whose runners run another checkout's
    tool (runs_from) has its builds read from that checkout's queue too, and its landing clones are left alone
    (D413). Each removal is a line in the watchdog's log; nobody is messaged. When free space is unknown (free
    returns None) it logs one line and touches nothing. Returns the lines it logged."""
    min_gb = float(ports.env.get(env_name("CODETEAM_DISK_MIN_GB"), DISK_MIN_GB)) if min_gb is None else min_gb
    land_min_gb = LAND_DISK_MIN_GB if land_min_gb is None else land_min_gb
    idle_s = DISK_IDLE_S if idle_s is None else idle_s
    have = (free or (lambda: free_gb(ports)))()
    if have is None:
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} disk: free space unknown; skipped", flush=True)
        return []
    if have >= min_gb:
        return []
    q = Path(q) if q else queue_path(ports.env, ports.expand, lambda: ports.root)
    land_busy = busy_land_clones(ports, q.parent / "restart" / "stages") if have < land_min_gb else set()
    held = {(p if p == "*" else Path(p).stem, kind) for p, kind in land_busy}
    busy = queued_trees(ports, q)
    found = []
    for m in manifests(ports, teams, devlop):
        elsewhere = runs_from(ports, m.stem, agents)
        try:
            cfg = ports.files.read_manifest(m)
        except (OSError, ValueError):
            continue
        root = Path(ports.expand(reader.landing_root(cfg, m.stem)))
        if elsewhere:
            busy |= queued_trees(ports, elsewhere[0] / "run" / "queue")
        trees = set()
        if have < land_min_gb and not elsewhere:
            trees |= {clone for kind, clone in land_clones(ports, cfg, root).items()
                      if not {(m.stem, kind), ("*", kind)} & held}
        trees |= ports.rules.order_trees(root, files=ports.files)
        for tree in sorted(trees):
            dirs = [tree / d for d in sorted(BUILD_OUTPUT_DIRS)
                    if real_folder(ports.files, tree / d) and _sweepable(ports.files, ports.git, tree, d)]
            if not dirs or str(ports.files.resolve(tree)) in busy:
                continue
            last = last_active(ports, tree, dirs)
            if ports.clock.now() - last >= idle_s:
                found.append((last, root, tree, dirs))
    done = []
    for last, root, tree, dirs in sorted(found, key=lambda x: x[0]):
        trash = root / ".trash"
        ports.files.ensure_folder(trash)
        for d in dirs:
            dest = trash / f"{stamp(ports.clock.now(), Stamp.TICKET)}-{tree.name}-{d.name.lstrip('.')}"
            try:
                ports.files.move_atomic(d, dest)
            except OSError:
                continue
            done.append(f"removed {d} (idle {(ports.clock.now() - last) / 3600:.1f} h)")
    for root in {x[1] for x in found}:
        if ports.files.exists(root / ".trash") and ports.files.info(root / ".trash").is_dir:
            ports.proc.spawn_detached(["sh", "-c", f"rm -rf {shlex.quote(str(root / '.trash'))}/*"])
    timestamp = stamp(ports.clock.now(), Stamp.LOG)
    for line in done:
        print(f"{timestamp} disk ({have:.0f} GB free): {line}", flush=True)
    return done
