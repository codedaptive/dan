"""Poll a job until it is done or broken, or a time limit passes."""
import sys

from dan.zone.answer_gone_job import answer_gone_job
from dan.zone.beat_age import beat_age
from dan.zone.ensure_runner import ensure_runner
from dan.timefmt.env_seconds import env_seconds
from dan.zone.job_process_gone import job_process_gone
from dan.zone.pause_until import pause_until
from dan.zone.print_done import print_done
from dan.zone.print_waiting import print_waiting
from dan.zone.read_job import read_job
from dan.zone.run_beating import run_beating
from dan.zone.runner_held import runner_held


def _settled(q, job, *, ports):
    """The exit for a job the queue shows done (0, its output printed) or broken (3, its BROKEN line), else None."""
    if job["state"] == "done":
        print_done(q, job, ports=ports)
        return 0
    if job["state"] == "broken":
        why = f", {job['exit_reason']}" if job.get("exit_reason") is not None else ""
        print(f"BROKEN: {job.get('reason')} (exit {job.get('exit')}{why})")
        return 3
    return None


def _gone_since(q, job, since, hung, *, ports):
    """When this wait first saw the running job gone (since, or now), or None while it is not. A job with a pid is gone
    when its process is (job_process_gone). A null pid is buildq's mark between running and spawning, so it is gone
    only while no runner serves the queue: none holds its lock, or the runner is hung and the job is not a fallback."""
    if job["state"] != "running":
        return None
    if job.get("pid") is None:
        gone = not runner_held(q, ports=ports) or (hung and not job.get("fallback"))
    else:
        gone = job_process_gone(job, ports=ports)
    return (since or ports.clock.now()) if gone else None


def _report_gone(job, since, hung, *, ports):
    """Whether a gone job is answered now: at once when the runner is hung and the job is not a fallback (its own
    client settles that), else after CODETEAM_BUILDQ_GONE_GRACE seconds gone, the runner's ticks to settle it."""
    if hung and not job.get("fallback"):
        return True
    return ports.clock.now() - since >= env_seconds("CODETEAM_BUILDQ_GONE_GRACE", 10, env=ports.env)


def _no_runner(ticket, job, runs_here, why):
    """(None, job) for a queued job no runner will take, when runs_here, so the submitter can run the test itself
    (run_fallback); else why and the command to wait on again are printed as WAITING lines and (4, job)."""
    if runs_here:
        return None, job
    print(f"WAITING: {why}")
    print(f"WAITING: zone-tool job wait {ticket}")
    return 4, job


def _hung_reason(held, age, stale, started, *, ports):
    if not held or run_beating(held, age, stale):
        return None
    if age is not None:
        return f"last beat {int(age)} s ago"
    return "no beat" if ports.clock.now() - started >= stale else None


def _continue_wait(q, ticket, job, held, runs_here, deadline, *, ports):
    if deadline and ports.clock.now() >= deadline:
        print_waiting(q, job, ports=ports)
        return 4, job
    if not held:
        why = ensure_runner(q, deadline=deadline, ports=ports)
        if why and job["state"] == "queued" and not (runs_here and deadline):
            return _no_runner(ticket, job, runs_here, f"the runner could not start: {why}")
    pause_until(deadline, ports=ports)
    return None


def wait_job(q, ticket, max_s, runs_here=False, deadline=None, *, ports):
    """Poll the job every CODETEAM_BUILDQ_TICK until it is done or broken, or until the deadline (epoch seconds)
    when one is given, else until max_s seconds pass (0: no limit); no sleep between polls runs past that limit.
    Returns (exit code, job): 0 done (its log, then a summary line, are printed), 4 still waiting, 3 broken (one
    `BROKEN: <reason> (exit N[, <exit_reason>])` line, the job's exit as its record holds it, or `exit unknown` for a
    gone job answer_gone_job answers), 2 no such job.
    A job the queue still shows running whose process is gone (_gone_since: a dead pid, or a null pid while no runner
    serves the queue) is answered whatever the deadline, at once when the runner is hung (holds its lock and its beat
    is older than CODETEAM_BUILDQ_STALE or missing after this wait has lasted that long; not for
    a fallback job), else after CODETEAM_BUILDQ_GONE_GRACE seconds
    (_report_gone): answer_gone_job reads it as buildq settles an adopted job, done (0) from a fresh record for a job
    with a pid, else broken (3); the job file is left as it is. A null pid under a live, beating runner is never
    answered.
    A runner found dead meanwhile is started again, and the wait for it to come up stops at the same deadline. A
    queued job whose runner is hung returns (None, job) when runs_here, so the submitter can try to run the test
    itself (run_fallback); otherwise it prints why and returns 4. A queued job whose runner could not be started does
    the same, except that a runs_here wait with a deadline goes on restarting the runner until it. A running job's
    wait goes on when the runner could not start: its process is watched."""
    started = ports.clock.now()
    if deadline is None:
        deadline = started + max_s if max_s else None
    stale = env_seconds("CODETEAM_BUILDQ_STALE", 60, env=ports.env)
    gone = None
    while True:
        job = read_job(q, ticket, ports=ports)
        if job is None:
            print(f"zone-tool: no such job {ticket}", file=sys.stderr)
            return 2, None
        if (code := _settled(q, job, ports=ports)) is not None:
            return code, job
        held = runner_held(q, ports=ports)
        reason = _hung_reason(held, beat_age(q, ports=ports), stale, started, ports=ports)
        hung = reason is not None
        gone = _gone_since(q, job, gone, hung, ports=ports)
        if gone and _report_gone(job, gone, hung, ports=ports):
            return answer_gone_job(q, job, ports=ports, hung=hung)
        if job["state"] == "queued" and hung:
            return _no_runner(ticket, job, runs_here, f"the runner is not responding ({reason})")
        if result := _continue_wait(q, ticket, job, held, runs_here, deadline, ports=ports):
            return result
