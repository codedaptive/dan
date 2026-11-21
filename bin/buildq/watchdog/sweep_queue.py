import json
import os
import signal
import subprocess
import time
from pathlib import Path

from buildq.repo_root import BIN, ROOT
from buildq.watchdog.alive import alive
from buildq.watchdog.notify import notify


def runs(job):
    """The job's process is alive and is still its tool (the build queue runner's own check, codeteam-buildq): a job
    file outlives its process, and the pid may since belong to something else (Kong, queue-sweeper F-1)."""
    if not alive(job.get("pid")) or not job.get("tool"):
        return False
    r = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(int(job["pid"]))], capture_output=True, text=True)
    return job["tool"] in r.stdout


def sweep_queue(q=None):
    """The build queue's duplicates and orphans (Bob, 2026-11-08: "do we have a duplicate sweeper"; four repeats of one
    cargo check in a morning, 30 minutes apart). A queued build job whose own process is gone is cancelled
    (zone-tool job cancel); of the same build running more than once in one tree, all but the newest are stopped.
    Test jobs are left alone: an identical one is joined at submit, and its record answers the next run. Returns the
    lines it logged."""
    q = Path(q or os.environ.get("CODETEAM_QUEUE_DIR") or ROOT / "run" / "queue")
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
        if j["state"] == "queued" and not alive(j.get("pid")):
            r = subprocess.run([str(BIN / "zone-tool"), "job", "cancel", j["ticket"]], capture_output=True, text=True,
                               env=dict(os.environ, CODETEAM_QUEUE_DIR=str(q)))
            if "cancelled" in r.stdout:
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
