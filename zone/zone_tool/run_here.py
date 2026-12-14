"""Run a job outside the runner when the queue cannot serve it: in a detached child with a ticket, here without."""
import contextlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from zone_tool.cmd_test_run import cmd_test
from zone_tool.exit_on_crash import exit_on_crash
from zone_tool.jin_team import jin_team
from zone_tool.log_answered import log_answered
from zone_tool.print_done import print_done
from zone_tool.read_job import read_job
from zone_tool.settle_ccjin import settle_ccjin
from zone_tool.update_job import update_job

TICKET = "CODETEAM_BUILDQ_TICKET"
_ZONE = Path(__file__).resolve().parent.parent
# bin goes last on sys.path, in this process and the child alike, so buildq imports without shadowing zone_tool or the
# stdlib.
sys.path.append(str(_ZONE.parent / "bin"))
from buildq.exit_fields import exit_fields  # noqa: E402

_NO_EXIT = "no exit code was collected"
# The child's first lines: zone, lib and share go on sys.path (argv 1 to 3) as bin/zone-tool puts them, not
# on PYTHONPATH, which cmd_test's own child would inherit and so see an environment a runner's run does not; this
# module then adds bin itself.
_BOOT = ("import runpy, sys; sys.path[0:0] = sys.argv[1:4]; sys.argv = ['zone_tool.run_here', *sys.argv[4:]]; "
         "runpy.run_module('zone_tool.run_here', run_name='__main__')")


def run_here(q, ticket, why, test_args):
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
    since nothing ran) and the summary. A child that cannot start (an OSError from
    _spawn; one from the wait is not caught, so the test never runs twice) leaves the test to run in this process
    (_run_with_ticket), with its output on the job log when the log opens, then the same settle and print_done.
    Returns the test's exit code."""
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return cmd_test(test_args)
    try:
        child = _spawn(q, ticket, test_args)
    except OSError as e:
        print(f"zone-tool: the fallback run's child could not start ({e}); running the test in this process",
              file=sys.stderr, flush=True)
        rc = _run_with_ticket(q, ticket, test_args)
    else:
        rc = child.wait()
    job = None
    with contextlib.suppress(Exception):
        job = read_job(q, ticket)
        if job is None or job["state"] == "running":
            job = _settle(q, ticket, rc)
    print_done(q, job or {"ticket": ticket, "record": None, **exit_fields(rc, _NO_EXIT)})
    return rc


def _spawn(q, ticket, test_args):
    """Start this module's main for the job in a new session (stdin /dev/null, stdout and stderr appended to the job
    log), its environment this process's plus CODETEAM_BUILDQ_TICKET, booted by _BOOT, and -P so the caller's
    folder cannot shadow zone_tool. The job's pid becomes the child's at once, only while the job is
    still running, so the runner sees a live pid for as long as the run lasts; a pid write that fails leaves the
    client's pid and is not a failed start, so the test never runs twice."""
    argv = [sys.executable, "-P", "-c", _BOOT, str(_ZONE), str(_ZONE.parent / "lib"),
            str(_ZONE.parent / "share"), str(q), ticket, *test_args]
    with open(q / f"{ticket}.log", "a") as log:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                 env={**os.environ, TICKET: ticket}, start_new_session=True)
    with contextlib.suppress(OSError):
        update_job(q, ticket, when="running", pid=child.pid)
    return child


def _run_with_ticket(q, ticket, test_args):
    """cmd_test in this process (through exit_on_crash, as the child runs it, so on a ccjin team a crash returns
    no verdict and the job still settles) with CODETEAM_BUILDQ_TICKET set to the ticket, so a nested submit runs in place, and
    sys.stdout and sys.stderr pointed at the job log (appended), so _settle sees an answered run there as it does
    for the child; both are restored after. The log is flushed, not closed: cmd_test's pump holds it as its sink and
    may still write after its join. A log that cannot be opened (most likely what stopped _spawn) leaves the output
    with the caller."""
    before = os.environ.get(TICKET)
    os.environ[TICKET] = ticket
    try:
        log = open(q / f"{ticket}.log", "a")
    except OSError:
        log = None
    try:
        with contextlib.redirect_stdout(log or sys.stdout), contextlib.redirect_stderr(log or sys.stderr):
            return exit_on_crash(cmd_test, test_args, os.environ)
    finally:
        if log:
            log.flush()
        if before is None:
            os.environ.pop(TICKET)
        else:
            os.environ[TICKET] = before


def _settle(q, ticket, rc):
    """Settle the job. On a ccjin team (jin_team) settle_ccjin settles it from rc alone (SPEC-build-job-exit §3): rc 0
    done PASS, 1 done FAIL, and any other exit or a signal broken, with its exit and exit_reason kept and the no-verdict
    reason settle_ccjin gives. Off a ccjin team it settles the job done:
    when the test answered from an existing record (the job log says so, see log_answered)
    and that record says PASS or FAIL, the job settles as the runner's finish_run settles an answered job: the
    record's result and exit, flagged answered; this comes first, since a restamped record is fresh but still answered.
    Otherwise the exit is rc (a kill by signal N is -N, with its killed-by reason in exit_reason), with the record's
    result only when this run wrote the record (its mtime is newer than the claim's record_mtime). A record it cannot
    read leaves the result out, never the settle. The updated job, or None."""
    if jin_team(os.environ):
        return settle_ccjin(q, ticket, rc, exit_fields(rc, _NO_EXIT))
    job = read_job(q, ticket) or {}
    path = job.get("record")
    record, fresh = {}, False
    with contextlib.suppress(OSError, ValueError):
        if path:
            record = json.loads(Path(path).read_text())
            fresh = os.path.getmtime(path) > (job.get("record_mtime") or -math.inf)
    if not isinstance(record, dict):
        record, fresh = {}, False
    changes = exit_fields(rc, _NO_EXIT)
    if record.get("result") in ("PASS", "FAIL") and log_answered(q / f"{ticket}.log"):
        changes = {**exit_fields(record.get("exit", rc), _NO_EXIT), "result": record["result"], "answered": True}
    elif fresh:
        changes["result"] = record.get("result")
    return update_job(q, ticket, state="done", finished=time.time(), **changes)


if __name__ == "__main__":
    # The child _spawn starts (through _BOOT): Q, the ticket, then cmd_test's arguments. Its output is flushed
    # before the settle, which reads the job log for an answered run (log_answered).
    _q, _ticket, *_args = sys.argv[1:]
    _rc = exit_on_crash(cmd_test, _args, os.environ)
    sys.stdout.flush()
    sys.stderr.flush()
    _settle(Path(_q), _ticket, _rc)
    sys.exit(_rc)
