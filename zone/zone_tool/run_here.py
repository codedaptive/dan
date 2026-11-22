"""Run the test in this process when the queue cannot serve the job."""
import contextlib
import os
import sys
import time

from zone_tool.cmd_test_run import cmd_test
from zone_tool.update_job import update_job

TICKET = "CODETEAM_BUILDQ_TICKET"


def run_here(q, ticket, why, test_args):
    """The queue cannot serve the job, so the test runs in this process as `zone-tool test` does: a queue that
    fails never fails the build. With a ticket the run is that job: CODETEAM_BUILDQ_TICKET is set to it for the
    run, as the runner sets it for the jobs it starts, so a `zone-tool job submit` inside the test runs in place
    instead of waiting on this job's own claim; its earlier value or absence is restored after. With no ticket
    (the queue failed) the environment is left alone."""
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    if not ticket:
        return cmd_test(test_args)
    before = os.environ.get(TICKET)
    os.environ[TICKET] = ticket
    try:
        rc = cmd_test(test_args)
    finally:
        if before is None:
            os.environ.pop(TICKET)
        else:
            os.environ[TICKET] = before
    with contextlib.suppress(Exception):
        update_job(q, ticket, state="done", exit=rc, finished=time.time())
    return rc
