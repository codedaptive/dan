# codechi:test zut
import pytest

from dan.model.terminal_status import TerminalStatus


@pytest.mark.parametrize("status,records,expected", [
    pytest.param(None, None, None, id="no-status"),
    pytest.param({"state": "busy"}, None, TerminalStatus("busy", None, "", None, "", ""), id="defaults"),
    pytest.param(
        {"state": "busy", "kind": "task", "app": "editor", "progress": 42, "title": "Build", "msg": "Compiling"},
        {"one": {"state": "blocked"}}, TerminalStatus("busy", "task", "editor", 42, "Build", "Compiling"),
        id="explicit-status-precedes-records",
    ),
    pytest.param(
        None, {"one": {"state": "busy"}, "two": {"state": "blocked", "msg": "first"},
               "three": {"state": "blocked", "msg": "second"}},
        TerminalStatus("blocked", None, "", None, "", "first"), id="first-blocked-record",
    ),
    pytest.param(None, {"one": {"state": "busy"}, "two": {"state": "idle"}}, None, id="no-blocked-record"),
])
def test_decode_status(status, records, expected):
    from dan.adapters.hc.decode_status import decode_status

    assert decode_status(status, records) == expected
