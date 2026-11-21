"""zone-tool job wait <ticket> [--max SECONDS]: wait on a queued or running job."""
import os
import re as _re

from zone_tool.queue_dir import queue_dir
from zone_tool.usage_error import usage_error
from zone_tool.wait_job import wait_job
from zone_tool.wait_seconds import wait_seconds


TICKET = _re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}")


def cmd_job_wait(args):
    """zone-tool job wait <ticket> [--max SECONDS]  (default: the shell limit less a minute, as --wait auto; 540 s when no limit is set)

    The default was 540 s, under Claude Code's old 10-minute shell ceiling. codeteam sessions have a 30-minute
    default since 2026-11-02, so each re-wait now blocks up to 29 minutes instead of 9: fewer turns, each of
    which re-reads the waiting agent's whole context (Bob, 2026-11-05).

    Exit 0 done: the job's output, then `zone-test: <result> (exit N); record <path>` (a FAIL is still exit 0);
    4 still waiting (the last line is the command to wait on again); 3 broken; 2 no such job."""
    if not args or not TICKET.fullmatch(args[0]) or len(args) not in (1, 3) or args[1:2] not in ([], ["--max"]):
        usage_error("usage: zone-tool job wait <ticket> [--max SECONDS]")
    return wait_job(queue_dir(), args[0], float(args[2]) if len(args) == 3 else (wait_seconds("auto") if "BASH_DEFAULT_TIMEOUT_MS" in os.environ else 540))[0]
