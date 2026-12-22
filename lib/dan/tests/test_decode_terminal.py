# codechi:test zut
import pytest

from dan.model.terminal import Terminal
from dan.model.terminal_status import TerminalStatus


@pytest.mark.parametrize("record,expected", [
    pytest.param(
        {"address": "host/a", "name": "shell", "cwd": "/work", "argv": ["sh", "-l"],
         "labels": {"team": "blue"}, "state": "running", "status": {"state": "busy", "kind": "task",
         "app": "editor", "progress": 42, "title": "Build", "msg": "Compiling"},
         "records": {"one": {"state": "blocked"}}, "turn": 3, "exit_code": 7, "reason": "done", "pid": 123},
        Terminal("host/a", "shell", "/work", ("sh", "-l"), {"team": "blue"}, "running",
                 TerminalStatus("busy", "task", "editor", 42, "Build", "Compiling"), 3, 7, "done", 123),
        id="full-status-takes-precedence",
    ),
    pytest.param(
        {"address": "host/b", "cwd": "/tmp", "argv": [], "labels": {}, "state": "idle"},
        Terminal("host/b", None, "/tmp", (), {}, "idle", None, 0, None, None, None),
        id="minimal-defaults",
    ),
    pytest.param(
        {"address": "host/c", "cwd": "/tmp", "argv": ["sh"], "labels": {}, "state": "running",
         "records": {"one": {"state": "busy"}, "two": {"state": "blocked", "msg": "first"},
                     "three": {"state": "blocked", "msg": "second"}}},
        Terminal("host/c", None, "/tmp", ("sh",), {}, "running",
                 TerminalStatus("blocked", None, "", None, "", "first"), 0, None, None, None),
        id="first-blocked-record",
    ),
])
def test_decode_terminal(record, expected):
    from dan.adapters.hc.decode_terminal import decode_terminal

    assert decode_terminal(record) == expected
