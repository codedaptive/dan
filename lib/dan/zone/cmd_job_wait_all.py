"""zone-tool job wait-all: wait on several jobs under one time limit."""
import re
import sys
from contextlib import redirect_stdout
from io import StringIO

from dan.zone.job_ticket import TICKET
from dan.zone.submit_exit import submit_exit
from dan.zone.usage_error import usage_error
from dan.zone.wait_job import wait_job
from dan.zone.wait_seconds import wait_seconds

USAGE = "usage: zone-tool job wait-all --since EPOCH --max SECONDS|auto <ticket|exit>..."
ITEM = re.compile(rf"{TICKET.pattern}|[0-9]+")
WAITING = 4


def _item_result(item: str, deadline: float | None, *, ports) -> tuple[int, str]:
    """The item's exit and the output its wait printed; an exit already known has no output."""
    if not TICKET.fullmatch(item):
        return int(item), ""
    with redirect_stdout(StringIO()) as output:
        code, job = wait_job(ports.queue, item, 0, deadline=deadline, ports=ports)
    return submit_exit(code, job, ports.env, ports=ports), output.getvalue()


def cmd_job_wait_all(args: list[str], *, ports) -> int:
    """zone-tool job wait-all --since EPOCH --max SECONDS|auto <ticket|exit>...

    An item is a job's ticket or an exit already known (digits only). Wait on each ticket in item order. All share one
    deadline: EPOCH plus the seconds of --max (auto as in --wait auto; 0: no limit). A ticket reached after the
    deadline is still read once. After the last wait, print each settled ticket's output as `job wait` does, in item
    order, then each still-waiting ticket's, in item order.
    Exit with the first settled non-zero exit in item order; else 4 when any item is 4, still waiting; else 0. A
    ticket's exit is that of `job submit --wait`: 0 passed, 1 failed, 4 still waiting, 3 broken, 2 no such job. A
    usage error is also exit 2."""
    if len(args) < 5 or args[0] != "--since" or args[2] != "--max" or not all(map(ITEM.fullmatch, args[4:])):
        usage_error(USAGE)
    try:
        since, limit = float(args[1]), wait_seconds(args[3], ports=ports)
    except ValueError:
        usage_error(USAGE)
    deadline = since + limit if limit else None
    results = [_item_result(item, deadline, ports=ports) for item in args[4:]]
    settled_first = sorted(results, key=lambda result: result[0] == WAITING)
    sys.stdout.write("".join(output for _, output in settled_first))
    return next((code for code, _ in settled_first if code), 0)
