"""Run the test in this process when the queue cannot serve the job."""
import contextlib
import sys
import time

from zone_tool.cmd_test_run import cmd_test
from zone_tool.update_job import update_job


def run_here(q, ticket, why, test_args):
    """The queue cannot serve the job, so the test runs in this process as `zone-tool test` does: a queue that
    fails never fails the build."""
    print(f"zone-tool: build queue unavailable ({why}); running the test here", file=sys.stderr, flush=True)
    rc = cmd_test(test_args)
    if ticket:
        with contextlib.suppress(Exception):
            update_job(q, ticket, state="done", exit=rc, finished=time.time())
    return rc
