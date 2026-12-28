# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.terminal import Terminal
from dan.scheduler.own_terminal import own_terminal
from dan.scheduler.unknown_owner_line import unknown_owner_line


@pytest.mark.parametrize("labels, state, expected", [
    pytest.param(None, None, False, id="none"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice"}, "live", True, id="own-live"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice"}, "finished", True, id="own-finished"),
    pytest.param({"dan.team": "demo", "dan.seat": "alice", "extra": "value"}, "live", True, id="own-extra"),
    pytest.param({"dan.team": "demo", "dan.seat": "bob"}, "live", False, id="other-seat"),
    pytest.param({"dan.team": "other", "dan.seat": "alice"}, "live", False, id="other-team"),
    pytest.param({}, "live", False, id="no-dan-labels"),
])
def test_own_terminal(labels, state, expected):
    terminal = None if labels is None else Terminal("t1", "seat", "/work", ("bash",), labels, state)
    assert own_terminal(terminal, "demo", "alice") is expected


@pytest.mark.parametrize("case, expected", [
    pytest.param("no-address", False, id="no-address"),
    pytest.param("gone", False, id="gone"),
    pytest.param("own-live", False, id="own-live"),
    pytest.param("other-seat-live", True, id="other-seat-live"),
    pytest.param("other-team-live", True, id="other-team-live"),
    pytest.param("other-seat-finished", False, id="other-seat-finished"),
])
def test_unknown_owner_line(case, expected):
    terminals = FakeTerminals()
    labels = {"dan.team": "other" if case == "other-team-live" else "demo",
              "dan.seat": "bob" if case in ("other-seat-live", "other-seat-finished") else "alice"}
    address = terminals.run("seat", "/work", ["bash"], labels=labels).address
    if case == "other-seat-finished":
        terminals.exit(address, 0)
    if case == "gone":
        terminals.exit(address, 0)
        terminals.rm(address)
    rec = {"address": address, "started_at": 1, "previous_address": None,
           "reason": "mail", "parent": "", "ended_at": None, "exit_code": None}
    if case == "no-address":
        rec = {}
    line = unknown_owner_line(terminals, "demo", SimpleNamespace(agent="alice", display="Alice"), rec)
    if expected:
        assert line is not None and "unknown owner" in line and address in line
    else:
        assert line is None
