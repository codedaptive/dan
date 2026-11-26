import os
import shlex
import subprocess
import time
import tomllib
from pathlib import Path

from codeteam_order_trees import order_trees

from buildq.repo_root import ROOT
from buildq.watchdog.busy_land_clones import busy_land_clones
from buildq.watchdog.constants import BUILD_DIRS, DISK_IDLE_S, DISK_MIN_GB, LAND_DISK_MIN_GB
from buildq.watchdog.free_gb import free_gb
from buildq.watchdog.land_clones import land_clones
from buildq.watchdog.last_active import last_active
from buildq.watchdog.manifests import manifests
from buildq.watchdog.queued_trees import queued_trees
from buildq.watchdog.runs_from import runs_from


def sweep_disk(teams=None, q=None, min_gb=None, idle_s=None, free=None, land_min_gb=None, devlop=None, agents=None):
    """When free disk is below min_gb: the build output of every work order tree with no queued or running build and
    nothing touched for idle_s is moved to its team's .trash and removed in the background, oldest tree first. Below
    land_min_gb, the landing tool's own clones (land_clones) are swept the same way, except one a live Stage 5 or 6
    run of the same team (by manifest name) holds (busy_land_clones). A team whose runners run another checkout's
    tool (runs_from) has its builds read from that checkout's queue too, and its landing clones are left alone
    (D413). Each removal is a line in the watchdog's log; nobody is messaged. When free space is unknown (free
    returns None) it logs one line and touches nothing. Returns the lines it logged."""
    min_gb = float(os.environ.get("CODETEAM_DISK_MIN_GB", DISK_MIN_GB)) if min_gb is None else min_gb
    land_min_gb = LAND_DISK_MIN_GB if land_min_gb is None else land_min_gb
    idle_s = DISK_IDLE_S if idle_s is None else idle_s
    have = (free or free_gb)()
    if have is None:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} disk: free space unknown; skipped", flush=True)
        return []
    if have >= min_gb:
        return []
    q = Path(q or os.environ.get("CODETEAM_QUEUE_DIR") or ROOT / "run" / "queue")
    land_busy = busy_land_clones(q.parent / "restart" / "stages") if have < land_min_gb else set()
    held = {(p if p == "*" else Path(p).stem, kind) for p, kind in land_busy}
    busy = queued_trees(q)
    found = []
    for m in manifests(teams, devlop):
        elsewhere = runs_from(m.stem, agents)
        try:
            cfg = tomllib.loads(m.read_text())
        except (OSError, ValueError):
            continue
        root = Path(os.path.expanduser(cfg.get("worktree_root") or f"~/devlop/team-{m.stem}"))
        if elsewhere:
            busy |= queued_trees(elsewhere[0] / "run" / "queue")
        trees = set()
        if have < land_min_gb and not elsewhere:
            trees |= {clone for kind, clone in land_clones(cfg, root).items()
                      if not {(m.stem, kind), ("*", kind)} & held}
        trees |= order_trees(root)
        for tree in sorted(trees):
            dirs = [tree / d for d in BUILD_DIRS if (tree / d).is_dir() and not (tree / d).is_symlink()]
            if not dirs or os.path.realpath(tree) in busy:
                continue
            last = last_active(tree, dirs)
            if time.time() - last >= idle_s:
                found.append((last, root, tree, dirs))
    done = []
    for last, root, tree, dirs in sorted(found, key=lambda x: x[0]):
        trash = root / ".trash"
        trash.mkdir(exist_ok=True)
        for d in dirs:
            dest = trash / f"{time.strftime('%Y%m%d-%H%M%S')}-{tree.name}-{d.name.lstrip('.')}"
            try:
                d.rename(dest)
            except OSError:
                continue
            done.append(f"removed {d} (idle {(time.time() - last) / 3600:.1f} h)")
    for root in {x[1] for x in found}:
        if (root / ".trash").is_dir():
            subprocess.Popen(["sh", "-c", f"rm -rf {shlex.quote(str(root / '.trash'))}/*"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
    stamp = time.strftime('%Y-%m-%d %H:%M:%S')
    for line in done:
        print(f"{stamp} disk ({have:.0f} GB free): {line}", flush=True)
    return done
