import json
import signal
from pathlib import Path

from dan.buildq.pid_started import pid_started
from dan.buildq.slot.is_always import is_always
from dan.paths.queue import queue_path
from dan.buildq.watchdog.cancel_job import cancel_job
from dan.buildq.watchdog.runs import runs
from dan.model.errors import ProcessError
from dan.timefmt.stamp import Stamp, stamp


def sweep_queue(ports, q=None):
    """The build queue's duplicates and orphans (Bob, 2026-11-08: "do we have a duplicate sweeper"; four repeats of one
    cargo check in a morning, 30 minutes apart). A queued build job whose own process is gone is cancelled
    (zone-tool job cancel); of the same build running more than once in one tree, all but the newest are stopped.
    Test jobs are left alone: an identical one is joined at submit, and its record answers the next run. Returns the
    removal lines it logged; a cancel that fails is logged by cancel_job and its job is left queued."""
    q = Path(q) if q else queue_path(ports.env, ports.expand, lambda: ports.root)
    jobs = []
    for f in ports.files.glob(q, "*.json"):
        try:  # the build queue prunes finished jobs' files, so a listed file can be gone by now (D418)
            if ports.clock.now() - ports.files.info(f).mtime > 86400:
                continue
            j = json.loads(ports.files.read_text(f))
        except (OSError, ValueError):
            continue
        if j.get("kind") == "slot" and j.get("state") in ("queued", "running") and not is_always(j):
            jobs.append(j)
    done = []
    for j in jobs:
        if j["state"] == "queued" and not ports.proc.pid_alive(j.get("pid"), started=pid_started(j)):
            if cancel_job(ports, j["ticket"], q):
                done.append(f"cancelled {j['ticket']}: queued {' '.join(j.get('command') or [])} whose process is gone "
                            f"({j.get('worktree')})")
    same = {}
    for j in jobs:
        if j["state"] == "running" and runs(ports, j):
            same.setdefault((j.get("worktree"), tuple(j.get("command") or [])), []).append(j)
    for (wt, cmd), group in same.items():
        group.sort(key=lambda x: x.get("submitted") or 0)
        for j in group[:-1]:
            try:
                ports.proc.signal(int(j["pid"]), signal.SIGTERM)
                done.append(f"stopped {j['ticket']}: {' '.join(cmd)} also running as {group[-1]['ticket']} in {wt}")
            except (ProcessError, OSError, ValueError):
                pass
    for line in done:
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} queue: {line}", flush=True)
    if len(done) > 3:
        ports.panes.notify("codeteam watchdog: build queue", f"{len(done)} duplicate or orphaned build jobs removed; see run/watchdog.log", detached=True)
    return done
