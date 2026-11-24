"""Run the test in this process when the queue cannot serve the job."""
import contextlib
import json
import math
import os
import sys
import time
from pathlib import Path

from zone_tool.cmd_test_run import cmd_test
from zone_tool.print_done import print_done
from zone_tool.read_job import read_job
from zone_tool.update_job import update_job

TICKET = "CODETEAM_BUILDQ_TICKET"


def run_here(q, ticket, why, test_args):
    """The queue cannot serve the job, so the test runs in this process as `zone-tool test` does: a queue that
    fails never fails the build. With no ticket (the queue failed) the test writes to the caller and the
    environment is left alone. With a ticket the run is that job: CODETEAM_BUILDQ_TICKET is set to it for the
    run, as the runner sets it for the jobs it starts, so a `zone-tool job submit` inside the test runs in place
    instead of waiting on this job's own claim; its earlier value or absence is restored after. The test's output
    goes to the job log, as the runner's does; the job is settled done, then print_done shows the caller what a
    queued job's wait shows: the log, the queued/ran line and the summary. Returns the test's exit code."""
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return cmd_test(test_args)
    rc = _run_logged(q, ticket, test_args)
    job = None
    with contextlib.suppress(Exception):
        job = _settle(q, ticket, rc)
    print_done(q, job or {"ticket": ticket, "exit": rc, "record": None})
    return rc


def _run_logged(q, ticket, test_args):
    """cmd_test with the ticket in the environment and sys.stdout and sys.stderr on the job log."""
    before = os.environ.get(TICKET)
    os.environ[TICKET] = ticket
    out, err = sys.stdout, sys.stderr
    try:
        # The log stays open while the test's pump still writes to it, as the sink it holds: a line the pump writes
        # after cmd_test's join still lands in the job log. This function's own reference ends at its return.
        log = open(q / f"{ticket}.log", "a")
        sys.stdout = sys.stderr = log
        try:
            return cmd_test(test_args)
        finally:
            log.flush()
            sys.stdout, sys.stderr = out, err
    finally:
        if before is None:
            os.environ.pop(TICKET)
        else:
            os.environ[TICKET] = before


def _settle(q, ticket, rc):
    """Mark the job done with rc, and with its record's result when this run wrote the record (its mtime is newer
    than the claim's record_mtime, as the runner's finish_run decides); a record it cannot read leaves the result
    out, never the settle. The updated job, or None."""
    job = read_job(q, ticket) or {}
    path = job.get("record")
    result = {}
    with contextlib.suppress(OSError, ValueError, AttributeError):
        if path and os.path.getmtime(path) > (job.get("record_mtime") or -math.inf):
            result = {"result": json.loads(Path(path).read_text()).get("result")}
    return update_job(q, ticket, state="done", exit=rc, finished=time.time(), **result)
