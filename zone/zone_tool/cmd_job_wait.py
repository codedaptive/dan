"""zone-tool job wait <ticket> [--max SECONDS]: wait on a queued or running job."""
import re as _re

from zone_tool.queue_dir import queue_dir
from zone_tool.usage_error import usage_error
from zone_tool.wait_job import wait_job
from zone_tool.wait_seconds import wait_seconds


TICKET = _re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}")


def cmd_job_wait(args):
    """zone-tool job wait <ticket> [--max SECONDS]  (default: the same as --wait auto)

    Exit 0 done: the job's output, then `zone-test: <result> (exit N[, <exit_reason>])[; record <path>]`, the record
    clause only for a job with a record path, never for a ccjin run (a FAIL is still exit 0); 4 still waiting, also
    when the runner could not start (the last line is the command to wait on again); 3 broken, also when the job's
    process is gone and the queue still shows it running, unless a fresh record answers a job with a pid
    (answer_gone_job: 0); 2 no such job."""
    if not args or not TICKET.fullmatch(args[0]) or len(args) not in (1, 3) or args[1:2] not in ([], ["--max"]):
        usage_error("usage: zone-tool job wait <ticket> [--max SECONDS]")
    return wait_job(queue_dir(), args[0], float(args[2]) if len(args) == 3 else wait_seconds("auto"))[0]
