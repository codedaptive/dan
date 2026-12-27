import sys

from dan.zone.pause_until import pause_until
from dan.zone.print_waiting import print_waiting
from dan.zone.wait_job_poll import wait_job_poll
from dan.zone.wait_no_runner_lines import wait_no_runner_lines
from dan.zone.wait_queue_fault import wait_queue_fault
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
    started = ports.clock.now()
    if deadline is None:
        deadline = started + max_s if max_s else None
    gone = None
    logged = False
    while True:
        code, job, gone, held, why = wait_job_poll(q, ticket, gone, ports=ports)
        if code is not None:
            return code, job
        if why:
            return _no_runner(ticket, job, runs_here, why)
        logged = wait_queue_fault(started, logged, job.get("worktree") or ports.cwd, ports=ports)
        if result := _continue_wait(q, ticket, job, held, runs_here, deadline, ports=ports):
            return result
