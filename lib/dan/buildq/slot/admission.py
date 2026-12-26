from dan.paths.worktree import worktree_team
import json
from contextlib import suppress
from pathlib import Path

from dan.buildq.is_always import is_always
from dan.buildq.launch import start_runner
from dan.buildq.queue import store_job
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.beat_age_seconds import beat_age_seconds
from dan.buildq.slot.bounded_queue_lock import bounded_queue_lock
from dan.buildq.slot.fault_reason import fault_reason
from dan.buildq.slot.job_origin import job_origin
from dan.buildq.slot.lock_take_time import lock_take_time
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.no_fallback_refusal import no_fallback_refusal
from dan.buildq.slot.queued_twin import queued_twin
from dan.buildq.slot.runner_alive import runner_alive
from dan.buildq.slot.join_running_twin import join_running_twin
from dan.buildq.slot.served import Served
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.stamp_fingerprint import stamp_fingerprint
from dan.buildq.slot.tree_fingerprint import tree_fingerprint
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import LockStall, QueueUnavailable
from dan.model.job_alive import job_alive
from dan.paths.env_name import env_name
from dan.paths.program_name import program_name
from dan.paths.queue import queue_path
from dan.timefmt.env_seconds import env_seconds
from dan.timefmt.start_wait_seconds import start_wait_seconds
from dan.timefmt.stamp import Stamp, stamp


def warm_lock(ports):
    """The worktree's warm lock file when it exists, for the runner to hold the build until the warm that holds it
    ends. The warm's own builds (CODETEAM_WARMING) never wait for themselves. Never raises: it runs on every
    gated build."""
    if ports.env.get(env_name("CODETEAM_WARMING")):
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
    if ports.env.get(env_name("CODETEAM_SLOT_CLASS")):
        return ports.env[env_name("CODETEAM_SLOT_CLASS")]
    if ports.env.get(env_name("CODETEAM_LANDING")) == "1":
        return "full" if ports.env.get(env_name("CODETEAM_TEST_GROUP")) == "validation" else "land"
    return "dev"


def write_job(ports, q, name, args, *, binary: str | None = None, format_stamp=stamp, front=False,
              estimate: float | None = None, always=False) -> tuple[Path, bool]:
    worktree = build_worktree(ports)
    ticket = format_stamp(ports.clock.now(), Stamp.TICKET) + "-" + ports.ticket_suffix()
    job = {"ticket": ticket, "kind": "slot", "class": slot_class(ports), "key": f"slot {name}", "command": [name, *args],
           "worktree": worktree, "cwd": str(ports.cwd), "env": {}, **job_origin(ports.env),
           "team": worktree_team(worktree),
           "submitted": ports.clock.now(), "started": None, "finished": None, "pid": ports.pid, "state": "queued",
           "record": None, "cost": None, "estimated_start": None, "warm_lock": warm_lock(ports), "test_flags": [],
           "tool": name, "record_mtime": None, "exit": None, "result": None, "reason": None, "fallback": False,
           "position": None}
    if name == "ccjin":
        job["jin_estimate_min"] = estimate
    job |= {key: value for key, value in (("binary", binary), ("front", front), ("always", always)) if value}
    if name in SHARED_RUNNING:
        job["fingerprint"] = tree_fingerprint(ports)
    ports.files.ensure_folder(q, private=not ports.files.exists(q))
    try:
        with bounded_queue_lock(ports, q, ticket):
            if twin := queued_twin(ports, q, job):
                return twin, False
            store_job(ports, q, ticket, job)
    except LockStall as e:
        lock_wait_fault(ports, e, purpose="queue the build", outcome="no job was written")
        raise
    return q / f"{ticket}.json", True


def ensure_runner(ports, q) -> float:
    deadline = 0.0
    if not runner_alive(ports, q):
        if (why := start_runner(ports, q)):
            raise QueueUnavailable(why)
        wait = start_wait_seconds(ports.env)
        deadline = ports.clock.now() + wait
        while ports.clock.now() < deadline:
            if runner_alive(ports, q):
                break
            ports.clock.sleep(0.02)
        else:
            raise QueueUnavailable(f"the runner did not come alive within {wait:g} s")
    taken = lock_take_time(ports, q)
    if taken is None:
        return deadline
    return taken + env_seconds(env_name("CODETEAM_BUILDQ_STALE"), 60, env=ports.env)


def wait_in_queue(ports, q, jf, quiet_until, deadline: float | None = None):
    """Polls the job file until the runner marks it running. The runner writes the job's place among the queued
    jobs of its class (a place of 1 is next in line and says nothing) and a hold of "warm" while the worktree's warm runs."""
    tick = env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1.0, env=ports.env)
    stale = env_seconds(env_name("CODETEAM_BUILDQ_STALE"), 60, env=ports.env)
    told, warned = None, False
    while True:
        job = json.loads(ports.files.read_text(jf))
        if job["state"] == "running":
            ports.files.chmod(jf, 0o600)
            break
        if job["state"] != "queued":
            raise QueueUnavailable(f"the runner ended the job ({job['state']})")
        if job.get("hold") == "warm" and not warned:
            ports.report(f"This worktree is still being warmed ({program_name('codeteam')}'s make warm, "
                         "started when it was created). "
                         "Waiting for it; this build then reuses its work.")
            warned = True
        place = job.get("position")
        if place and place > 1 and place != told:
            ports.report(f"The build queue is full: you are number {place} among the queued jobs of its class.")
            told = place
        if ports.clock.now() > quiet_until:
            if beat_age_seconds(ports, q) > stale:
                raise QueueUnavailable(f"the runner has been quiet for over {stale:g} s")
        if deadline is not None and ports.clock.now() > deadline:
            raise AlwaysRefused(4, "no ticket before the deadline")
        ports.clock.sleep(tick)
    if told is not None or warned:
        ports.report("A build share is free. Starting.")


def claim_fallback(ports, q, jf, why):
    """Compare-and-swap under the queue lock: this build takes its own turn only while the runner has not granted
    one. Returns the state the job was in before, so a caller finding "running" runs as the granted turn. When
    Q/.lock cannot be taken in time, the lock-wait fault line is written and LockStall raised."""
    try:
        with bounded_queue_lock(ports, q, jf.stem):
            job = json.loads(ports.files.read_text(jf))
            before = job["state"]
            if before == "queued":
                if job.get("tool") == "ccjin":
                    job.update(state="broken", finished=ports.clock.now(), reason=why)
                else:
                    job.update(state="running", started=ports.clock.now(), fallback=True, reason=f"fallback: {why}",
                               position=None)
                store_job(ports, q, job["ticket"], job)
            return before
    except LockStall as e:
        lock_wait_fault(ports, e, purpose="claim the build's own turn")
        raise


def same_build_running(ports, q, name, args, skip=frozenset()):
    """A live slot job (alive by dan.model.job_alive) in this worktree running the same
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
        if is_always(j) or (j.get("kind"), j.get("state"), j.get("worktree"), j.get("command")) != (
                "slot", "running", worktree, cmd):
            continue
        pid = j.get("pid")
        if pid and pid != ports.pid and j.get("ticket") not in skip and job_alive(j, ports.proc.pid_alive):
            return j
    return None


def wait_for_same_build(ports, q, name, args):
    told = False
    while (j := same_build_running(ports, q, name, args)) is not None:
        if name in SHARED_RUNNING:
            return join_running_twin(ports, q, name, args, same_build_running)
        if not told:
            ports.report(f"{SLOT}: the same {name} is already building in this tree (job {j.get('ticket')}); "
                         "waiting for it instead of starting it twice")
            told = True
        ports.clock.sleep(5)


def wait_for_turn(ports, name, args, *, binary: str | None = None, front=False,
                  estimate: float | None = None) -> Path | None:
    q = queue_path(ports.env, ports.expand, lambda: ports.root)
    path = jf = None
    own = False
    try:
        while True:
            wait_for_same_build(ports, q, name, args)
            path, own = write_job(ports, q, name, args, binary=binary, front=front, estimate=estimate)
            if not Served.wait_if_joined(ports, path, name, args):
                jf = path
                break
        wait_in_queue(ports, q, jf, ensure_runner(ports, q))
    except Served:
        raise
    except Exception as e:
        why = fault_reason(e)
        jf = jf or (path if own else None)
        if ports.env.get(env_name("CODETEAM_SLOT_NO_FALLBACK")) == "1":
            raise no_fallback_refusal(ports, jf, why) from e
        if jf:
            with suppress(Exception):
                if claim_fallback(ports, q, jf, why) == "running":
                    stamp_fingerprint(ports, q, jf, name)
                    return jf
        if name == "ccjin":
            raise QueueUnavailable(f"build queue unavailable ({why}); not run") from e
        ports.report(f"{SLOT}: build queue unavailable ({why}); running the build now")
    stamp_fingerprint(ports, q, jf, name)
    return jf
