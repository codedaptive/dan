"""Run a job outside the runner when the queue cannot serve it: in a detached child with a ticket, here without."""
import contextlib
import json
import math
import sys
from functools import partial
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.exit_fields import exit_fields
from dan.zone.cmd_test_run import cmd_test
from dan.zone.exit_on_crash import exit_on_crash
from dan.zone.jin_team import jin_team
from dan.zone.print_done import print_done
from dan.zone.read_job import read_job
from dan.zone.settle_ccjin import settle_ccjin
from dan.zone.update_job import update_job

TICKET = "CODETEAM_BUILDQ_TICKET"


_NO_EXIT = "no exit code was collected"


def run_here(q, ticket, why, test_args, *, ports):
    """The queue cannot serve the job, so the test runs without the runner, as `zone-tool test` does: a queue that
    fails never fails the build. With no ticket (the queue failed) the test runs in this process and writes to the
    caller. With a ticket the run is that job, in a child in its own session (_spawn), so killing this client or its
    process group does not stop it: the child runs the test with its output on the job log, as the runner's jobs do
    (on a ccjin team through exit_on_crash, so a crash exits with no verdict, not FAIL), and settles the job (_settle:
    done, or broken for a ccjin run with no verdict) itself. Its environment has CODETEAM_BUILDQ_TICKET set to the
    ticket, as the runner sets it for the jobs it starts, so a `zone-tool job submit` inside the test runs in place
    instead of waiting on this job's own claim; this process's environment is not changed. This process waits for
    the child and settles the job with the child's exit code only if it is still running (the child died before
    settling; a killed child's exit is minus the signal number, with its killed-by reason); then print_done shows the
    caller what a queued job's wait shows: the log, the queued/ran line (left out for a job answered from a record,
    since nothing ran) and the summary. A child that cannot start (a ProcessError from
    _spawn; one from the wait is not caught, so the test never runs twice) leaves the test to run in this process
    (_run_with_ticket), with its output on the job log when the log opens, then the same settle and print_done.
    Returns the test's exit code."""
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return cmd_test(test_args, ports=ports)
    try:
        child = _spawn(q, ticket, test_args, ports=ports)
    except ProcessError as e:
        print(f"zone-tool: the fallback run's child could not start ({e}); running the test in this process",
              file=sys.stderr, flush=True)
        rc = _run_with_ticket(q, ticket, test_args, ports=ports)
    else:
        rc = ports.proc.wait(child)
    job = None
    with contextlib.suppress(Exception):
        job = read_job(q, ticket, ports=ports)
        if job is None or job["state"] == "running":
            job = _settle(q, ticket, rc, ports=ports)
    print_done(q, job or {"ticket": ticket, "record": None, **exit_fields(rc, _NO_EXIT)}, ports=ports)
    return rc


def _spawn(q, ticket, test_args, *, ports):
    """Start this module's main for the job in a new session (stdin /dev/null, stdout and stderr appended to the job
    log), its environment this process's plus CODETEAM_BUILDQ_TICKET, using the checkout's entry directory so the caller's folder cannot shadow dan.zone. The job's pid becomes the child's at once, only while the job is
    still running, so the runner sees a live pid for as long as the run lasts; a pid write that fails leaves the
    client's pid and is not a failed start, so the test never runs twice."""
    argv = [sys.executable, ports.fallback, str(q), ticket, *test_args]
    child = ports.proc.start_job(argv, env={**ports.env, TICKET: ticket}, new_session=True,
                                 log=str(q / f"{ticket}.log"))
    with contextlib.suppress(OSError):
        update_job(q, ticket, when="running", pid=child, ports=ports)
    return child


def _run_with_ticket(q, ticket, test_args, *, ports):
    """cmd_test in this process (through exit_on_crash, as the child runs it, so on a ccjin team a crash returns
    no verdict and the job still settles) with CODETEAM_BUILDQ_TICKET set to the ticket, so a nested submit runs in place, and
    sys.stdout and sys.stderr pointed at the job log (appended), so _settle sees an answered run there as it does
    for the child; both are restored after. The log is flushed, not closed: cmd_test's pump holds it as its sink and
    may still write after its join. A log that cannot be opened (most likely what stopped _spawn) leaves the output
    with the caller."""
    from dataclasses import replace

    ports = replace(ports, env={**ports.env, TICKET: ticket})
    path = q / f"{ticket}.log"
    try:
        ports.files.append(path, "")
    except OSError:
        return exit_on_crash(partial(cmd_test, ports=ports), test_args, ports.env, ports=ports)
    class JobLog:
        def write(self, text):
            ports.files.append(path, text)
            return len(text)

        def flush(self):
            # Each append publishes its bytes before returning.
            pass

    log = JobLog()
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        return exit_on_crash(partial(cmd_test, ports=ports), test_args, ports.env, ports=ports)


def _settle(q, ticket, rc, *, ports):
    """Settle the job. On a ccjin team (jin_team) settle_ccjin settles it from rc alone (SPEC-build-job-exit §3): rc 0
    done PASS, 1 done FAIL, and any other exit or a signal broken, with its exit and exit_reason kept and the no-verdict
    reason settle_ccjin gives. Off a ccjin team it settles the job done:
    when the test answered from an existing record (the job log says so, see log_answered)
    and that record says PASS or FAIL, the job settles as the runner's finish_run settles an answered job: the
    record's result and exit, flagged answered; this comes first, since a restamped record is fresh but still answered.
    Otherwise the exit is rc (a kill by signal N is -N, with its killed-by reason in exit_reason), with the record's
    result only when this run wrote the record (its mtime is newer than the claim's record_mtime). A record it cannot
    read leaves the result out, never the settle. The updated job, or None."""
    job = read_job(q, ticket, ports=ports) or {}
    changes = exit_fields(rc, _NO_EXIT)
    if job.get("stopped") is not None:
        return update_job(q, ticket, state="broken", reason=job.get("reason"), finished=ports.clock.now(),
                          **changes, ports=ports)
    if jin_team(ports.env, ports=ports):
        return settle_ccjin(q, ticket, rc, changes, ports=ports)
    path = job.get("record")
    record, fresh = {}, False
    with contextlib.suppress(OSError, ValueError):
        if path:
            record = json.loads(ports.files.read_text(Path(path)))
            fresh = ports.files.info(path).mtime > (job.get("record_mtime") or -math.inf)
    if not isinstance(record, dict):
        record, fresh = {}, False
    if record.get("result") in ("PASS", "FAIL") and ports.rules.log_answered(q / f"{ticket}.log"):
        changes = {**exit_fields(record.get("exit", rc), _NO_EXIT), "result": record["result"], "answered": True}
    elif fresh:
        changes["result"] = record.get("result")
    return update_job(q, ticket, state="done", finished=ports.clock.now(), **changes, ports=ports)


def fallback_child(q, ticket, args, *, ports):
    """Flush the child's log before checking it for a cached answer."""
    rc = exit_on_crash(partial(cmd_test, ports=ports), args, ports.env, ports=ports)
    sys.stdout.flush()
    sys.stderr.flush()
    _settle(Path(q), ticket, rc, ports=ports)
    return rc
