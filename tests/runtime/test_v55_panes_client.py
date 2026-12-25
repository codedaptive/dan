# codechi:test zit
import json

import pytest
from codeteam2.herdr.constants import HERDR_BIN
from codeteam2.machine import machine
from dan.model.process import Result
from dan.ports.panes import Panes
from dan.program.session import runtime_ports


def test_open_panes_implements_port():
    client = runtime_ports().open_panes("sample")
    missing = sorted(name for name, value in vars(Panes).items()
                     if not name.startswith("_") and callable(value)
                     and not callable(getattr(client, name, None)))
    assert not missing, f"Missing Panes methods: {', '.join(missing)}"


@pytest.mark.parametrize(
    "running,present,found,expected",
    [
        pytest.param(True, True, True, "", id="live"),
        pytest.param(True, False, True, "pane closed", id="pane-closed"),
        pytest.param(True, True, False, "absent from herdr", id="agent-not-found"),
        pytest.param(False, True, True, None, id="server-down"),
    ],
)
def test_absence_with_runtime_panes(runtime_session, monkeypatch, running, present, found, expected):
    ports = runtime_session.ports
    monkeypatch.setattr(machine, "proc", ports.proc)
    monkeypatch.setattr(ports, "workspace", lambda team, create: "workspace", raising=False)
    monkeypatch.setattr(ports, "timeout_error", TimeoutError, raising=False)
    panes = [{"label": "other"}]
    if present:
        panes.append({"label": "seat", "pane_id": "pane-1"})
    agent = {"result": {"agent": {"pane_id": "pane-1"}}} if found else {
        "error": {"code": "agent_not_found", "message": "not found"}}
    responses = {
        ("status", "server"): b"status: running" if running else b"status: stopped",
        ("pane", "list", "--workspace", "workspace"): json.dumps({"result": {"panes": panes}}).encode(),
        ("agent", "get", "pane-1"): json.dumps(agent).encode(),
    }
    ports.proc.programs[HERDR_BIN] = lambda call: (0, Result(0, responses[call.argv[1:]]))
    seat = {"product": "sample", "label": "seat", "others": ["other"]}
    assert runtime_session._absence(runtime_ports().open_panes("sample"), seat) == expected
