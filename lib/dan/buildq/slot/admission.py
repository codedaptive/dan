from __future__ import annotations

import json
from contextlib import suppress
from pathlib import Path

from dan.buildq.launch import start_runner
from dan.buildq.queue import queue_lock, store_job
from dan.buildq.slot.admission_fault import admission_fault
from dan.buildq.slot.deadline_wait import deadline_wait
from dan.buildq.slot.queued_twin import queued_twin
from dan.buildq.slot.served import Served
from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.withdraw_grant import withdraw_grant
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import QueueUnavailable
from dan.paths.pid_started import pid_started
from dan.paths.queue import queue_path
from dan.paths.worktree import worktree_team
from dan.timefmt.env_seconds import env_seconds
from dan.timefmt.stamp import Stamp, stamp


def warm_lock(ports):
    if ports.env.get("CODETEAM_WARMING"):
        return None
    try:
        gd = ports.git.git_dir(str(ports.cwd))
        lock = Path(gd) / "codeteam-warm.lock"
        return str(lock) if gd and ports.files.exists(lock) else None
    except Exception:
        return None


def slot_class(ports):
    if ports.env.get(SlotAlways.CLASS_ENV):
        return ports.env[SlotAlways.CLASS_ENV]
    if ports.env.get("CODETEAM_LANDING") == "1":
        return SlotAlways.FULL if ports.env.get("CODETEAM_TEST_GROUP") == "validation" else "land"
    return "dev"


def write_job(ports, q, name, args, *, binary: str | None = None, format_stamp=stamp, front=False,
              always: bool = False) -> Path:
    worktree = build_worktree(ports)
    ticket = format_stamp(ports.clock.now(), Stamp.TICKET) + "-" + ports.ticket_suffix()
    job = {"ticket": ticket, "kind": "slot", "class": slot_class(ports), "key": f"slot {name}", "command": [name, *args],
           "worktree": worktree, "env": {}, "session": ports.env.get("CODETEAM_SESSION") or None,
           "team": worktree_team(worktree), "folder": str(ports.cwd),
           "submitted": ports.clock.now(), "started": None, "finished": None, "pid": ports.pid, "state": "queued",
           "record": None, "cost": None, "estimated_start": None, "warm_lock": warm_lock(ports), "test_flags": [],
           "tool": name, "record_mtime": None, "exit": None, "result": None, "reason": None, "fallback": False,
           "position": None}
    if always:
        job[SlotAlways.JOB_FLAG] = True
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
    token = ports.files.lock(q / ".runner.lock", timeout=0)
    if token is None:
        return True
    ports.files.unlock(token)
    return False


def ensure_runner(ports, q, *, expires: float | None = None):
    if runner_alive(ports, q):
        return 0.0
    if (why := start_runner(ports, q)):
        raise QueueUnavailable(why)
    wait = env_seconds("CODETEAM_BUILDQ_START_WAIT", 10, env=ports.env)
    deadline = ports.clock.now() + wait
    while ports.clock.now() < deadline:
        if runner_alive(ports, q):
            return deadline
        ports.clock.sleep(deadline_wait(ports.clock.now(), expires, 0.02))
    raise QueueUnavailable(f"the runner did not come alive within {wait:g} s")


def heartbeat_age(ports, q):
    try:
        return ports.clock.now() - json.loads(ports.files.read_text(q.parent / "queue-runner.json"))["beat"]
    except (OSError, ValueError, KeyError, TypeError):
        return float("inf")


def wait_in_queue(ports, q, jf, quiet_until, *, deadline: float | None = None) -> None:
    tick = env_seconds("CODETEAM_BUILDQ_TICK", 1.0, env=ports.env)
    stale = env_seconds("CODETEAM_BUILDQ_STALE", 60, env=ports.env)
    told, warned = None, False
    while True:
        job = json.loads(ports.files.read_text(jf))
        if job["state"] not in ("running", "queued"):
            raise QueueUnavailable(f"the runner ended the job ({job['state']})")
        tick = deadline_wait(ports.clock.now(), deadline, tick)
        if job["state"] == "running":
            ports.files.chmod(jf, 0o600)
            break
        if not job.get(SlotAlways.JOB_FLAG) and job.get("hold") == "warm" and not warned:
            ports.report("This worktree is still being warmed (codeteam's make warm, started when it was created). "
                         "Waiting for it; this build then reuses its work.")
            warned = True
        place = None if job.get(SlotAlways.JOB_FLAG) else job.get("position")
        if place and place > 1 and place != told:
            ports.report(f"The build queue is full: you are number {place} among the queued jobs of its class.")
            told = place
        if ports.clock.now() > quiet_until and heartbeat_age(ports, q) > stale:
            raise QueueUnavailable(f"the runner has been quiet for over {stale:g} s")
        ports.clock.sleep(tick)
    if told is not None or warned:
        ports.report("A build share is free. Starting.")


def claim_fallback(ports, q, jf, why):
    with queue_lock(ports, q):
        job = json.loads(ports.files.read_text(jf))
        before = job["state"]
        if before == "queued":
            if job.get(SlotAlways.JOB_FLAG) or job.get("tool") == "ccjin":
                job.update(state="broken", finished=ports.clock.now(), reason=why)
            else:
                job.update(state="running", started=ports.clock.now(), fallback=True, reason=f"fallback: {why}", position=None)
            store_job(ports, q, job["ticket"], job)
        return before


def same_build_running(ports, q, name, args):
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
        if j.get(SlotAlways.JOB_FLAG):
            continue
        if (j.get("kind"), j.get("state"), j.get("worktree"), j.get("command")) != ("slot", "running", worktree, cmd):
            continue
        pid = j.get("pid")
        if pid and pid != ports.pid and ports.proc.pid_alive(pid, started=pid_started(j)):
            return j
    return None


def wait_for_same_build(ports, q, name, args):
    told = False
    while (j := same_build_running(ports, q, name, args)) is not None:
        if not told:
            ports.report(f"codeteam-slot: the same {name} is already building in this tree (job {j.get('ticket')}); "
                         "waiting for it instead of starting it twice")
            told = True
        ports.clock.sleep(5)


def wait_for_turn(ports, name, args, *, binary: str | None = None, front=False,
                  always: bool = False, deadline: float | None = None) -> Path | None:
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    jf = None
    try:
        while True:
            if not always:
                wait_for_same_build(ports, q, name, args)
            path = write_job(ports, q, name, args, binary=binary, front=front, always=always)
            if always or not Served.wait_if_joined(ports, path, name):
                jf = path
                break
        expires = None
        if always and deadline is not None:
            expires = json.loads(ports.files.read_text(jf))["submitted"] + deadline
        quiet_until = ensure_runner(ports, q, expires=expires)
        wait_in_queue(ports, q, jf, quiet_until, deadline=expires)
    except Served:
        raise
    except Exception as error:
        fault = admission_fault(error, always)
        with suppress(OSError, ValueError, KeyError):
            if jf and claim_fallback(ports, q, jf, str(fault)) == "running":
                if fault.code != SlotAlways.DEADLINE:
                    return jf
                withdraw_grant(ports, jf, str(error))
        if always:
            raise fault from error
        if name == "ccjin":
            raise QueueUnavailable(str(fault)) from error
        ports.report(f"codeteam-slot: build queue unavailable ({fault}); running the build now")
    return jf
