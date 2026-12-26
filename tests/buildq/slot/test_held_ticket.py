# codechi:test zut
import json
from types import SimpleNamespace

import pytest

from dan.buildq.slot.held_ticket import held_ticket
from dan.buildq.slot.held_ticket_ports import HeldTicketPorts
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.testing.buildq import child


@pytest.mark.parametrize("ancestor,missing_proc", [
    pytest.param(False, False, id="same-pid"),
    pytest.param(True, False, id="ancestor-pid"),
    pytest.param(False, True, id="missing-proc"),
])
def test_held_ticket(ports, ancestor, missing_proc):
    assert set(HeldTicketPorts.__annotations__) == {"env", "expand", "root", "files", "clock", "proc", "pid"}
    pid = child(ports.proc, 0, 60)
    owner = child(ports.proc, 0, 60) if ancestor else pid
    if ancestor:
        ports.proc.processes[pid].parent = owner
    ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = "held-123"
    queue = queue_path(ports.env, ports.expand, lambda: ports.root)
    ports.files.ensure_folder(queue)
    ports.files.write_text(queue / "held-123.json", json.dumps({
        "state": "running", "pid": owner, "started": ports.clock.now(),
    }))
    stand_in = SimpleNamespace(env=ports.env, expand=ports.expand, root=ports.root, files=ports.files,
                               clock=ports.clock, proc=ports.proc, pid=pid)
    if missing_proc:
        del stand_in.proc
        with pytest.raises(AttributeError, match="proc"):
            held_ticket(stand_in)
    else:
        assert held_ticket(stand_in) == "held-123"
