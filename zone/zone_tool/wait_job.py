"""Poll a job until it is done or broken, or a time limit passes."""
import sys
import time

from zone_tool.beat_age import beat_age
from zone_tool.ensure_runner import ensure_runner
from zone_tool.env_seconds import env_seconds
from zone_tool.print_done import print_done
from zone_tool.print_waiting import print_waiting
from zone_tool.read_job import read_job
from zone_tool.runner_held import runner_held


def wait_job(q, ticket, max_s, runs_here=False, deadline=None):
    """Poll the job every CODETEAM_BUILDQ_TICK until it is done or broken, or until the deadline (epoch seconds)
    when one is given, else until max_s seconds pass (0: no limit); no sleep between polls runs past that limit.
    Returns (exit code, job): 0 done (its log, then a summary line, are printed), 4 still waiting, 3 broken, 2 no
    such job. A runner found dead meanwhile is started again, and the wait for it to come up stops at the same
    deadline. A runner that holds its lock but has stopped beating (hung) while the job is still queued returns
    (None, job) when runs_here, so the submitter can try to run the test itself (run_fallback); otherwise it prints
    that and returns 4."""
    if deadline is None:
        deadline = time.time() + max_s if max_s else None
    stale = env_seconds("CODETEAM_BUILDQ_STALE", 60)
    while True:
        job = read_job(q, ticket)
        if job is None:
            print(f"zone-tool: no such job {ticket}", file=sys.stderr)
            return 2, None
        if job["state"] == "done":
            print_done(q, job)
            return 0, job
        if job["state"] == "broken":
            print(f"BROKEN: {job.get('reason')}")
            return 3, job
        age = beat_age(q)
        if job["state"] == "queued" and age is not None and age > stale and runner_held(q):
            if runs_here:
                return None, job
            print(f"WAITING: the runner is not responding (last beat {int(age)} s ago)")
            print(f"WAITING: zone-tool job wait {ticket}")
            return 4, job
        if deadline and time.time() >= deadline:
            print_waiting(q, job)
            return 4, job
        if not runner_held(q):
            ensure_runner(q, deadline=deadline)
        _pause(deadline)


def _pause(deadline):
    """Sleep one CODETEAM_BUILDQ_TICK, cut short at the deadline when one is given. Clamped at 0 because
    ensure_runner can return after the deadline and time.sleep refuses a negative value."""
    tick = env_seconds("CODETEAM_BUILDQ_TICK", 1)
    time.sleep(max(0.0, min(tick, deadline - time.time())) if deadline else tick)
