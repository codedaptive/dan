import os
import time
from pathlib import Path

from codeteam_prune_reused import prune_reused_trees
from codeteam_stale_target import sweep_stale_targets

from buildq.repo_root import ROOT
from buildq.watchdog.busy_land_clones import busy_land_clones
from buildq.watchdog.check_teams import check_teams
from buildq.watchdog.constants import DISK_IDLE_S
from buildq.watchdog.disk_emergency import disk_emergency
from buildq.watchdog.free_gb import free_gb
from buildq.watchdog.land_clones import land_clones
from buildq.watchdog.manifests import manifests
from buildq.watchdog.queued_trees import queued_trees
from buildq.watchdog.runs_from import runs_from
from buildq.watchdog.sweep_disk import sweep_disk
from buildq.watchdog.sweep_queue import sweep_queue


def check():
    """One pass: the build queue sweep, the disk emergency (D420), the disk floor, the stale target sweep (a
    <tree>/target beside cargo-target in a CODETEAM_CARGO_TARGET=1 team, whatever the free space, once it is known),
    the prune of old cargo copies and incremental folders in idle landing clones (prune_reused_trees, which reads no
    free space), then each team's loop and landing runners. Free space is read once per pass (free_gb is slow) and
    given to the three disk parts: the emergency, the floor and the stale target sweep, which needs the number for its
    log line. When it is unknown (free_gb returns None, or raises, which is logged), one line is logged and those three
    are skipped this pass; the build queue sweep, the prune and the teams check run every pass. Each part runs even
    when one before it fails, and the failure is logged when the log can be written: on a full disk the state file
    cannot be written, and the floor after it must still run (Orc-Moot #4108, D403)."""
    q = Path(os.environ.get("CODETEAM_QUEUE_DIR") or ROOT / "run" / "queue")
    have = _free()
    disk = (("disk_emergency", lambda: disk_emergency(free=lambda: have)),
            ("sweep_disk", lambda: sweep_disk(free=lambda: have)),
            ("sweep_stale_targets", lambda: sweep_stale_targets(
                manifests(), q, queued_trees, runs_from, have, quiet_s=DISK_IDLE_S)))
    if have is None:
        _log("free space unknown; disk parts skipped this pass")
        disk = ()
    for name, part in (("sweep_queue", sweep_queue), *disk,
                       ("prune_reused_trees", lambda: prune_reused_trees(
                           manifests(), q, queued_trees, runs_from, land_clones, busy_land_clones)),
                       ("check_teams", check_teams)):
        try:
            part()
        except Exception as e:
            _log(f"{name} failed: {type(e).__name__}: {e}")


def _free():
    try:
        return free_gb()
    except Exception as e:
        _log(f"free_gb failed: {type(e).__name__}: {e}")
        return None


def _log(line):
    try:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}", flush=True)
    except OSError:
        pass                            # the log is on the full disk too
