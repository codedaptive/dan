from functools import partial

from dan.paths.queue import queue_path
from dan.buildq.watchdog.busy_land_clones import busy_land_clones
from dan.buildq.watchdog.check_teams import check_teams
from dan.buildq.watchdog.constants import DISK_IDLE_S
from dan.buildq.watchdog.disk_emergency import disk_emergency
from dan.buildq.watchdog.free_gb import free_gb
from dan.buildq.watchdog.land_clones import land_clones
from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.queued_trees import queued_trees
from dan.buildq.watchdog.runs_from import runs_from
from dan.buildq.watchdog.sweep_disk import sweep_disk
from dan.buildq.watchdog.sweep_queue import sweep_queue
from dan.timefmt.stamp import Stamp, stamp


def check(ports):
    """One pass: the build queue sweep, the disk emergency (D420), the disk floor, the stale target sweep (a
    <tree>/target beside cargo-target in a CODETEAM_CARGO_TARGET=1 team), the prune of old cargo copies and
    incremental folders in idle landing clones (prune_reused_trees), then each team's loop and landing runners. Free
    space is read once per pass (free_gb is slow). The emergency and the floor judge it; when it is unknown (free_gb
    returns None, or raises, logged first), a line says so and those two are skipped this pass. The stale target sweep
    and the prune make no free-space judgment and run every pass; the stale sweep gets the figure, or None, for its
    log line. Each part runs even when one before it fails, and the failure is logged when the log can be written: on
    a full disk the state file cannot be written, and the floor after it must still run (Orc-Moot #4108, D403)."""
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    have = _free(ports)
    floors = (("disk_emergency", lambda: disk_emergency(ports, free=lambda: have)),
              ("sweep_disk", lambda: sweep_disk(ports, free=lambda: have)))
    if have is None:
        _log(ports, "free space unknown; the emergency and the floor are skipped this pass")
        floors = ()
    for name, part in (("sweep_queue", partial(sweep_queue, ports)), *floors,
                       ("sweep_stale_targets", lambda: ports.rules.sweep_stale_targets(
                           manifests(ports), q, partial(queued_trees, ports), partial(runs_from, ports), have, ports=ports, now=ports.clock.now(), quiet_s=DISK_IDLE_S)),
                       ("prune_reused_trees", lambda: ports.rules.prune_reused_trees(
                           manifests(ports), q, partial(queued_trees, ports), partial(runs_from, ports), partial(land_clones, ports), partial(busy_land_clones, ports), ports=ports, now=ports.clock.now())),
                       ("check_teams", partial(check_teams, ports))):
        try:
            part()
        except Exception as e:
            _log(ports, f"{name} failed: {type(e).__name__}: {e}")


def _free(ports):
    try:
        return free_gb(ports)
    except Exception as e:
        _log(ports, f"free_gb failed: {type(e).__name__}: {e}")
        return None


def _log(ports, line):
    try:
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} {line}", flush=True)
    except OSError:
        pass                            # the log is on the full disk too
