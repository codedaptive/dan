import json
import os
import signal
import time
from pathlib import Path

from buildq.queue_dir import queue_dir
from buildq.pid_started import pid_started
from buildq.watchdog.cancel_job import cancel_job
from codeteam_pid_alive import pid_alive
from buildq.watchdog.notify import notify
from buildq.watchdog.runs import runs


def sweep_queue(q=None):
    """The build queue's duplicates and orphans (Bob, 2026-11-08: "do we have a duplicate sweeper"; four repeats of one
    cargo check in a morning, 30 minutes apart). A queued build job whose own process is gone is cancelled
    (zone-tool job cancel); of the same build running more than once in one tree, all but the newest are stopped.
    Test jobs are left alone: an identical one is joined at submit, and its record answers the next run. Returns the
    removal lines it logged; a cancel that fails is logged by cancel_job and its job is left queued."""
    q = Path(q) if q else queue_dir()
    jobs = []
    for f in q.glob("*.json"):
        try:  # the build queue prunes finished jobs' files, so a listed file can be gone by now (D418)
            if time.time() - f.stat().st_mtime > 86400:
                continue
            j = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if j.get("kind") == "slot" and j.get("state") in ("queued", "running"):
            jobs.append(j)
    done = []
    for j in jobs:
        if j["state"] == "queued" and not pid_alive(j.get("pid"), started=pid_started(j)):
            if cancel_job(j["ticket"], q):
                done.append(f"cancelled {j['ticket']}: queued {' '.join(j.get('command') or [])} whose process is gone "
                            f"({j.get('worktree')})")
    same = {}
    for j in jobs:
        if j["state"] == "running" and runs(j):
            same.setdefault((j.get("worktree"), tuple(j.get("command") or [])), []).append(j)
    for (wt, cmd), group in same.items():
        group.sort(key=lambda x: x.get("submitted") or 0)
        for j in group[:-1]:
            try:
                os.kill(int(j["pid"]), signal.SIGTERM)
                done.append(f"stopped {j['ticket']}: {' '.join(cmd)} also running as {group[-1]['ticket']} in {wt}")
            except (OSError, ValueError):
                pass
    for line in done:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} queue: {line}", flush=True)
    if len(done) > 3:
        notify("codeteam watchdog: build queue", f"{len(done)} duplicate or orphaned build jobs removed; see run/watchdog.log")
    return done
