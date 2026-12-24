# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc, Invocation, Process
from dan.paths.held_ticket import held_ticket
from dan.paths.ticket_env import TicketEnv


def test_ticket_env():
    assert TicketEnv.NAMESPACE == "CODETEAM_"
    assert TicketEnv.TICKET == "CODETEAM_SLOT_TICKET"
    assert TicketEnv.RUNNER_TICKET == "CODETEAM_BUILDQ_TICKET"
    assert TicketEnv.HELD == "CODETEAM_SLOT_HELD"


@pytest.mark.parametrize("case", [
    pytest.param("ticket", id="ticket-ancestor"),
    pytest.param("fallback", id="fallback-run"),
    pytest.param("fallback-late", id="fallback-run-reused-pid"),
    pytest.param("nostart", id="run-no-started"),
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
def test_held_ticket(case):
    clock = FakeClock(100)
    q = Path("/queue")
    files = FakeFiles(q, clock=clock)
    proc = FakeProc(clock)
    proc.processes[100] = Process(Invocation(("holder",), "/", {}, b"", False),
                                  100_000_000, 1, 1, 0 if case == "dead" else 60)
    caller = 100 if case == "self" else 200
    table = {200: (1 if case == "unrelated" else 100, 0.0), 100: (1, 0.0)}
    job = {"kind": "slot", "state": case if case in ("done", "queued") else "running",
           "pid": 100, "submitted": 90 if case == "reused" else 100}
    job = {
        "fallback": {"kind": "run", "state": "running", "pid": 100, "fallback": True, "started": 99},
        "fallback-late": {"kind": "run", "state": "running", "pid": 100, "fallback": True, "started": 98},
        "nostart": {"kind": "run", "state": "running", "pid": 100, "submitted": 100},
    }.get(case, job)
    files.write_text(q / "allocation.json", json.dumps(job))
    if case == "slash":
        files.ensure_folder(q / "bad")
        files.write_text(q / "bad" / "name.json", json.dumps(job))
    ticket = {"missing": "absent", "slash": "bad/name"}.get(case, "allocation")
    key = "CODETEAM_BUILDQ_TICKET" if case == "runner" else "CODETEAM_SLOT_TICKET"
    env = {} if case == "none" else {key: ticket}

    actual = held_ticket(env, q, files, proc, caller, lambda: table)
    assert actual == (job if case in ("ticket", "fallback", "runner", "self") else None)
