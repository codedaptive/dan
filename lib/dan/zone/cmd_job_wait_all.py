"""zone-tool job wait-all: wait on several jobs under one time limit."""
import re
import sys
from contextlib import redirect_stdout
from io import StringIO

from dan.zone.job_ticket import TICKET
from dan.zone.pause_until import pause_until
from dan.zone.print_waiting import print_waiting
from dan.zone.submit_exit import submit_exit
from dan.zone.usage_error import usage_error
from dan.zone.wait_job_poll import wait_job_poll
from dan.zone.wait_no_runner_lines import wait_no_runner_lines
from dan.zone.wait_queue_fault import wait_queue_fault
from dan.zone.wait_runner_could_not_start import wait_runner_could_not_start
from dan.zone.wait_seconds import wait_seconds

USAGE = "usage: zone-tool job wait-all --since EPOCH --max SECONDS|auto <ticket|exit>..."
ITEM = re.compile(rf"{TICKET.pattern}|[0-9]+")
WAITING = 4


def _read_item(ticket: str, gone: float | None, *, ports):
    """One poll of the ticket: its (exit, output) when the poll answers it, else None; then (job, gone, held)."""
    with redirect_stdout(StringIO()) as output:
        code, job, gone, held, why = wait_job_poll(ports.queue, ticket, gone, ports=ports)
    result = None
    if why:
        result = WAITING, wait_no_runner_lines(ticket, why)
    elif code is not None:
        result = submit_exit(code, job, ports.env, ports=ports), output.getvalue()
    return result, (job, gone, held)


def _still_waiting(job, *, ports) -> tuple[int, str]:
    with redirect_stdout(StringIO()) as output:
        print_waiting(ports.queue, job, ports=ports)
    return WAITING, output.getvalue()


def _start_runner(pending: dict, deadline: float | None, *, ports) -> dict:
    """Start the runner when the last read found none; the answers of the queued tickets when it could not start."""
    _, _, held = list(pending.values())[-1]
    why = wait_runner_could_not_start(ports.queue, held, deadline, ports=ports)
    if why is None:
        return {}
    return {ticket: (WAITING, wait_no_runner_lines(ticket, why))
            for ticket, (job, _, _) in pending.items() if job["state"] == "queued"}


def _poll_pending(pending: dict, results: dict, *, ports) -> bool:
    failed = False
    for ticket, (_, gone, _) in list(pending.items()):
        result, pending[ticket] = _read_item(ticket, gone, ports=ports)
        if result:
            results[ticket] = result
            del pending[ticket]
            failed = failed or result[0] not in (0, WAITING)
    return failed


def _watch(tickets: list[str], failed: bool, deadline: float | None, *, ports) -> dict[str, tuple[int, str]]:
    started = ports.clock.now()
    logged = False
    results = {}
    pending = dict.fromkeys(tickets, (None, None, None))
    while pending:
        failed = _poll_pending(pending, results, ports=ports) or failed
        if not pending:
            return results
        folder = next(iter(pending.values()))[0].get("worktree") or ports.cwd
        logged = wait_queue_fault(started, logged, folder, ports=ports)
        if failed or (deadline and ports.clock.now() >= deadline):
            break
        results |= (stuck := _start_runner(pending, deadline, ports=ports))
        for ticket in stuck:
            del pending[ticket]
        if pending:
            pause_until(deadline, ports=ports)
    return results | {ticket: _still_waiting(job, ports=ports) for ticket, (job, _, _) in pending.items()}


def cmd_job_wait_all(args: list[str], *, ports) -> int:
    """zone-tool job wait-all --since EPOCH --max SECONDS|auto <ticket|exit>...

    An item is a job's ticket or an exit already known (digits only). Every ticket is watched together, under one
    deadline: EPOCH plus the seconds of --max (auto as in --wait auto; 0: no limit). Return as soon as any item has
    settled non-zero, a known non-zero exit counting from the start, each other ticket having been read once; the
    jobs run on. Else return when every ticket has settled or the deadline passes; each is read at least once. A
    queued ticket no runner will take (the runner is hung or could not start) is no longer watched and counts as
    waiting. Print each settled ticket's output as `job wait` does, in item order, then each still-waiting ticket's
    WAITING lines, in item order.
    Exit with the first settled non-zero exit in item order; else 4 when any item is 4, still waiting; else 0. A
    ticket's exit is that of `job submit --wait`: 0 passed, 1 failed, 4 still waiting, 3 broken, 2 no such job. A
    usage error is also exit 2."""
    if len(args) < 5 or args[0] != "--since" or args[2] != "--max" or not all(map(ITEM.fullmatch, args[4:])):
        usage_error(USAGE)
    try:
        since, limit = float(args[1]), wait_seconds(args[3], ports=ports)
    except ValueError:
        usage_error(USAGE)
    items = args[4:]
    known = {item: (int(item), "") for item in items if not TICKET.fullmatch(item)}
    failed = any(code not in (0, WAITING) for code, _ in known.values())
    tickets = [item for item in items if item not in known]
    results = known | _watch(tickets, failed, since + limit if limit else None, ports=ports)
    settled_first = sorted((results[item] for item in dict.fromkeys(items)), key=lambda result: result[0] == WAITING)
    sys.stdout.write("".join(output for _, output in settled_first))
    return next((code for code, _ in settled_first if code), 0)
