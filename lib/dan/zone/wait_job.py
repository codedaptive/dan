"""Poll a job until it is done or broken, or a time limit passes."""
import sys

from dan.zone.pause_until import pause_until
from dan.zone.print_waiting import print_waiting
from dan.zone.wait_job_poll import wait_job_poll
from dan.zone.wait_no_runner_lines import wait_no_runner_lines
from dan.zone.wait_runner_could_not_start import wait_runner_could_not_start


def _no_runner(ticket, job, runs_here, why):
    """(None, job) for a queued job no runner will take, when runs_here, so the submitter can run the test itself
    (run_fallback); else why and the command to wait on again are printed as WAITING lines and (4, job)."""
    if runs_here:
        return None, job
    sys.stdout.write(wait_no_runner_lines(ticket, why))
    return 4, job


def _continue_wait(q, ticket, job, held, runs_here, deadline, *, ports):
    if deadline and ports.clock.now() >= deadline:
        print_waiting(q, job, ports=ports)
        return 4, job
    why = wait_runner_could_not_start(q, held, deadline, ports=ports)
    if why and job["state"] == "queued" and not (runs_here and deadline):
        return _no_runner(ticket, job, runs_here, why)
    pause_until(deadline, ports=ports)
    return None


def wait_job(q, ticket, max_s, runs_here=False, deadline=None, *, ports):
    """Poll the job every CCDAN_BUILDQ_TICK until it is done or broken, or until the deadline (epoch seconds)
    when one is given, else until max_s seconds pass (0: no limit); no sleep between polls runs past that limit.
    Returns (exit code, job): 0 done (its log, then a summary line, are printed), 4 still waiting, 3 broken (one
    `BROKEN: <reason> (exit N[, <exit_reason>])` line, the job's exit as its record holds it, or `exit unknown` for a
    gone job answer_gone_job answers), 2 no such job.
    Each poll is one wait_job_poll, whose _gone_since and _report_gone settle the gone-job rules below.
    A job the queue still shows running whose process is gone (_gone_since: a dead pid, or a null pid while no runner
    serves the queue) is answered whatever the deadline. A runner is hung if it holds its lock and its beat is older
    than CCDAN_BUILDQ_STALE, or if it holds its lock without a beat and the take time written in the lock is at
    least that old (no readable take time: not hung). A gone job is answered at once when the runner is hung and
    the job is not a fallback, else after CCDAN_BUILDQ_GONE_GRACE seconds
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
    gone = None
    while True:
        code, job, gone, held, why = wait_job_poll(q, ticket, gone, ports=ports)
        if code is not None:
            return code, job
        if why:
            return _no_runner(ticket, job, runs_here, why)
        if result := _continue_wait(q, ticket, job, held, runs_here, deadline, ports=ports):
            return result
