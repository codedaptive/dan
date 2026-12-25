import json
import signal
from pathlib import Path

from dan.buildq.is_always import is_always
from dan.model.job_alive import job_alive
from dan.model.pid_started import pid_started
from dan.paths.program_name import program_name
from dan.paths.queue import queue_path
from dan.buildq.watchdog.cancel_job import cancel_job
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.twin_match import twin_match
from dan.buildq.watchdog.runs import runs
from dan.model.errors import ProcessError
from dan.timefmt.stamp import Stamp, stamp


def sweep_queue(ports, q=None):
    """The build queue's duplicates and orphans (Bob, 2026-11-08: "do we have a duplicate sweeper"; four repeats of one
    cargo check in a morning, 30 minutes apart). A queued build job whose own process is gone, or cannot be
    verified alive for want of a start stamp, is cancelled (zone-tool job cancel); of the same build running more than
    once in one tree, all but the newest are stopped. Test jobs are left alone: an identical one is
    joined at submit, and its record answers the next run. Returns the removal lines it logged; a cancel that fails is
    logged by cancel_job and its job is left queued."""
    q = Path(q) if q else queue_path(ports.env, ports.expand, lambda: ports.root)
    jobs = []
    for f in ports.files.glob(q, "*.json"):
        try:
            if ports.clock.now() - ports.files.info(f).mtime > 86400:
                continue
            j = json.loads(ports.files.read_text(f))
        except (OSError, ValueError):
            continue
        if j.get("kind") == "slot" and j.get("state") in ("queued", "running") and not is_always(j):
            jobs.append(j)
    done = []
    for j in jobs:
        if j["state"] == "queued" and not job_alive(j, ports.proc.pid_alive):
            if cancel_job(ports, j["ticket"], q):
                done.append(_cancelled_line(j))
    for group in _running_groups(j for j in jobs if j["state"] == "running" and runs(ports, j)):
        group.sort(key=lambda x: x.get("submitted") or 0)
        newest = group[-1]
        for j in group[:-1]:
            try:
                ports.proc.signal(int(j["pid"]), signal.SIGTERM)
                done.append(f"stopped {j['ticket']}: {' '.join(newest.get('command') or [])} also running as "
                            f"{newest['ticket']} in {newest.get('worktree')}")
            except (ProcessError, OSError, ValueError):
                pass
    for line in done:
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} queue: {line}", flush=True)
    if len(done) > 3:
        ports.panes.notify(f"{program_name('codeteam-watchdog')}: build queue",
                           f"{len(done)} duplicate or orphaned build jobs removed; see run/watchdog.log", detached=True)
    return done


def _cancelled_line(job):
    process = "not verified alive" if pid_started(job) is None else "gone"
    return (f"cancelled {job['ticket']}: queued {' '.join(job.get('command') or [])} whose process is {process} "
            f"({job.get('worktree')})")


def _running_groups(running):
    plain, shared = {}, []
    for j in running:
        if j.get("tool") not in SHARED_RUNNING:
            plain.setdefault((j.get("worktree"), tuple(j.get("command") or [])), []).append(j)
            continue
        twins = next((g for g in shared if twin_match(j, g[0])), None)
        if twins is None:
            shared.append([j])
        else:
            twins.append(j)
    return [*plain.values(), *shared]
