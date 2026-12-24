# codechi:test zit
import pytest

from dan.buildq.process_table import process_table
from dan.paths.held_ticket import held_ticket
from dan.paths.ticket_env import TicketEnv
from dan.testing.buildq import child, process_listing


@pytest.mark.parametrize("case", [
    pytest.param("ticket", id="ticket-ancestor"),
    pytest.param("runner", id="runner-ticket-ancestor"),
    pytest.param("self", id="holder-is-caller"),
    pytest.param("done", id="stale-done"),
    pytest.param("queued", id="wrong-state"),
    pytest.param("dead", id="dead-holder"),
    pytest.param("reused", id="reused-pid"),
    pytest.param("unrelated", id="unrelated-holder"),
    pytest.param("missing", id="missing-file"),
    pytest.param("slash", id="bad-name"),
    pytest.param("none", id="no-ticket"),
])
def test_held_ticket(ports, world, case):
    holder = child(ports.proc, 0, 60 if case != "dead" else 0)
    caller = holder if case == "self" else child(ports.proc, 0, 60)
    if caller != holder:
        ports.proc.processes[caller].parent = 1 if case == "unrelated" else holder
    process_listing(ports.proc)
    ticket = "allocation"
    row = world.put(ticket, kind="slot", state=case if case in ("done", "queued") else "running",
                    pid=holder, submitted=ports.clock.now() - (10 if case == "reused" else 0))
    if case == "missing":
        ticket = "absent"
    elif case == "slash":
        ticket = "bad/name"
    env = {} if case == "none" else {TicketEnv.RUNNER_TICKET if case == "runner" else TicketEnv.TICKET: ticket}
    actual = held_ticket(env, world.q, ports.files, ports.proc, caller, lambda: process_table(ports.proc))
    assert actual == (row if case in ("ticket", "runner", "self") else None)
