"""Slot admission, waiting and fallback."""
from dan.paths.worktree import worktree_team
import json
from pathlib import Path

from dan.buildq.launch import start_runner
from dan.buildq.pid_started import pid_started
from dan.buildq.queue import queue_lock, store_job
from dan.buildq.slot.queued_twin import queued_twin
from dan.buildq.slot.served import Served
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import QueueUnavailable
from dan.paths.queue import queue_path
from dan.timefmt.env_seconds import env_seconds
from dan.timefmt.stamp import Stamp, stamp


def warm_lock(ports):
    """The worktree's warm lock file when it exists, for the runner to hold the build until the warm that holds it
    ends. The warm's own builds (CODETEAM_WARMING) never wait for themselves. Never raises: it runs on every
    gated build."""
    if ports.env.get("CODETEAM_WARMING"):
        return None
    try:
        gd = ports.git.git_dir(str(ports.cwd))
        lock = Path(gd) / "codeteam-warm.lock"
        return str(lock) if gd and ports.files.exists(lock) else None
    except Exception:
        return None


def slot_class(ports):
    """The build queue class of a gated build (production 98696d9, D616): the landing tool's builds (CODETEAM_LANDING=1,
    set by its team env) are class land, or full for a validation run, so a repo's own check script that calls swift
    or xcodebuild is not queued behind every team's development builds (moot, 2026-11-22: a batch sat as number 45
    among dev jobs and its AriaMcpKit check took 47 minutes). CODETEAM_SLOT_CLASS overrides; everything else stays
    dev."""
    if ports.env.get("CODETEAM_SLOT_CLASS"):
        return ports.env["CODETEAM_SLOT_CLASS"]
    if ports.env.get("CODETEAM_LANDING") == "1":
        return "full" if ports.env.get("CODETEAM_TEST_GROUP") == "validation" else "land"
    return "dev"


def write_job(ports, q, name, args, *, binary: str | None = None, format_stamp=stamp, front=False) -> Path:
    worktree = build_worktree(ports)
    ticket = format_stamp(ports.clock.now(), Stamp.TICKET) + "-" + ports.ticket_suffix()
    job = {"ticket": ticket, "kind": "slot", "class": slot_class(ports), "key": f"slot {name}", "command": [name, *args],
           "worktree": worktree, "env": {}, "session": ports.env.get("CODETEAM_SESSION") or None,
           "team": worktree_team(worktree),
           "submitted": ports.clock.now(), "started": None, "finished": None, "pid": ports.pid, "state": "queued",
           "record": None, "cost": None, "estimated_start": None, "warm_lock": warm_lock(ports), "test_flags": [],
           "tool": name, "record_mtime": None, "exit": None, "result": None, "reason": None, "fallback": False,
           "position": None}
    if binary:
        job["binary"] = binary
    if front:
        job["front"] = True
    ports.files.ensure_folder(q, private=not ports.files.exists(q))
    with queue_lock(ports, q):
        if twin := queued_twin(ports, q, job):
            return twin
        store_job(ports, q, ticket, job)
    return q / f"{ticket}.json"


def runner_alive(ports, q):
    """The runner holds Q/.runner.lock while it serves Q, so a lock this probe can take means none serves it."""
    token = ports.files.lock(q / ".runner.lock", timeout=0)
    if token is None:
        return True
    ports.files.unlock(token)
    return False


def ensure_runner(ports, q):
    """Request a runner when none holds the lock, then wait for it to come alive. Returns the
    time before which an old heartbeat file means only that the runner has not written its first beat yet."""
    if runner_alive(ports, q):
        return 0.0
    if (why := start_runner(ports, q)):
        raise QueueUnavailable(why)
    wait = env_seconds("CODETEAM_BUILDQ_START_WAIT", 10, env=ports.env)
    deadline = ports.clock.now() + wait
    while ports.clock.now() < deadline:
        if runner_alive(ports, q):
            return deadline
        ports.clock.sleep(0.02)
    raise QueueUnavailable(f"the runner did not come alive within {wait:g} s")


def heartbeat_age(ports, q):
    try:
        return ports.clock.now() - json.loads(ports.files.read_text(q.parent / "queue-runner.json"))["beat"]
    except (OSError, ValueError, KeyError, TypeError):
        return float("inf")


def wait_in_queue(ports, q, jf, quiet_until):
    """Polls the job file until the runner marks it running. The runner writes the job's place among the queued
    jobs of its class (a place of 1 is next in line and says nothing) and a hold of "warm" while the worktree's warm runs."""
    tick = env_seconds("CODETEAM_BUILDQ_TICK", 1.0, env=ports.env)
    stale = env_seconds("CODETEAM_BUILDQ_STALE", 60, env=ports.env)
    told, warned = None, False
    while True:
        job = json.loads(ports.files.read_text(jf))
        if job["state"] == "running":
            ports.files.chmod(jf, 0o600)    # the runner writes job files 0600 too; this keeps the file private whatever wrote it
            break
        if job["state"] != "queued":
            raise QueueUnavailable(f"the runner ended the job ({job['state']})")
        if job.get("hold") == "warm" and not warned:
            ports.report("This worktree is still being warmed (codeteam's make warm, started when it was created). "
                         "Waiting for it; this build then reuses its work.")
            warned = True
        place = job.get("position")
        if place and place > 1 and place != told:
            ports.report(f"The build queue is full: you are number {place} among the queued jobs of its class.")
            told = place
        if ports.clock.now() > quiet_until and heartbeat_age(ports, q) > stale:
            raise QueueUnavailable(f"the runner has been quiet for over {stale:g} s")
        ports.clock.sleep(tick)
    if told is not None or warned:
        ports.report("A build share is free. Starting.")


def claim_fallback(ports, q, jf, why):
    """Compare-and-swap under the queue lock: this build takes its own turn only while the runner has not granted
    one. Returns the state the job was in before, so a caller finding "running" runs as the granted turn."""
    with queue_lock(ports, q):
        job = json.loads(ports.files.read_text(jf))
        before = job["state"]
        if before == "queued":
            if job.get("tool") == "ccjin":
                job.update(state="broken", finished=ports.clock.now(), reason=why)
            else:
                job.update(state="running", started=ports.clock.now(), fallback=True, reason=f"fallback: {why}", position=None)
            store_job(ports, q, job["ticket"], job)
        return before


def same_build_running(ports, q, name, args):
    """A live slot job (its pid alive and not a reused one, by pid_started) in this worktree running the same
    command, or None. A lead whose shell gave up after its 30-min limit runs the same `cargo check` again, and the
    first one is still building (2026-11-08: the same command three times in one tessera tree, 30 minutes apart, each
    waiting on the others' cargo lock)."""
    worktree, cmd = build_worktree(ports), [name, *args]
    try:
        names = ports.files.list_folder(q)
    except OSError:
        return None
    for filename in names:
        if not filename.endswith(".json"):
            continue
        f = q / filename
        try:
            j = json.loads(ports.files.read_text(f))
        except (OSError, ValueError):
            continue
        if (j.get("kind"), j.get("state"), j.get("worktree"), j.get("command")) != ("slot", "running", worktree, cmd):
            continue
        pid = j.get("pid")
        if pid and pid != ports.pid and ports.proc.pid_alive(pid, started=pid_started(j)):
            return j
    return None


def wait_for_same_build(ports, q, name, args):
    """Wait while the same build already runs in this tree; then this one runs on its output (fast, incremental)."""
    told = False
    while (j := same_build_running(ports, q, name, args)) is not None:
        if not told:
            ports.report(f"codeteam-slot: the same {name} is already building in this tree (job {j.get('ticket')}); "
                         "waiting for it instead of starting it twice")
            told = True
        ports.clock.sleep(5)


def wait_for_turn(ports, name, args, *, binary: str | None = None, front=False) -> Path | None:
    """Return our job file or a direct fallback, or raise Served for a completed twin."""
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    jf = None
    try:
        while True:
            wait_for_same_build(ports, q, name, args)
            path = write_job(ports, q, name, args, binary=binary, front=front)
            if not Served.wait_if_joined(ports, path, name):
                jf = path
                break
        wait_in_queue(ports, q, jf, ensure_runner(ports, q))
    except Served:
        raise
    except Exception as e:
        why = str(e) if isinstance(e, QueueUnavailable) else f"{type(e).__name__}: {e}"
        if jf:
            try:
                if claim_fallback(ports, q, jf, why) == "running":
                    return jf
            except Exception:
                pass
        if name == "ccjin":
            raise QueueUnavailable(why) from e
        ports.report(f"codeteam-slot: build queue unavailable ({why}); running the build now")
    return jf
