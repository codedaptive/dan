# codechi:test zut
import pytest

from dan.model.terminal_event import TerminalEvent
from dan.model.terminal_status import TerminalStatus


@pytest.mark.parametrize("notification,expected", [
    pytest.param({"method": "missed", "params": {"seq": 1}}, TerminalEvent(1, "missed"), id="missed"),
    pytest.param(
        {"method": "event", "params": {"seq": 2, "type": "status", "terminal": "host/a",
         "data": {"status": {"state": "busy", "msg": "working"}, "records": {"a": {"state": "blocked"}}}}},
        TerminalEvent(2, "status", "host/a", status=TerminalStatus("busy", None, "", None, "", "working")),
        id="status-explicit",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 3, "type": "status", "terminal": "host/a",
         "data": {"status": None, "records": {"a": {"state": "busy"}, "b": {"state": "blocked", "msg": "wait"},
                                                "c": {"state": "blocked", "msg": "later"}}}}},
        TerminalEvent(3, "status", "host/a", status=TerminalStatus("blocked", None, "", None, "", "wait")),
        id="status-first-blocked",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 5, "type": "turn", "terminal": "host/a",
         "data": {"turn": 4, "state": "running"}}},
        TerminalEvent(5, "turn", "host/a", turn=4, state="running"), id="turn",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 6, "type": "finished", "terminal": "host/a",
         "data": {"exit_code": 7, "reason": "exited"}}},
        TerminalEvent(6, "finished", "host/a", exit_code=7, reason="exited"), id="finished",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 7, "type": "lost", "terminal": "host/a",
         "data": {"reason": "disconnected"}}},
        TerminalEvent(7, "lost", "host/a", exit_code=None, reason="disconnected"), id="lost",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 8, "type": "labels", "terminal": "host/a",
         "data": {"labels": {"team": "blue"}}}},
        TerminalEvent(8, "labels", "host/a", labels={"team": "blue"}), id="labels",
    ),
    pytest.param(
        {"method": "event", "params": {"seq": 9, "type": "other", "terminal": "host/a",
         "data": {"turn": 4, "state": "running"}}},
        TerminalEvent(9, "other", "host/a"), id="other",
    ),
])
def test_decode_event(notification, expected):
    from dan.adapters.hc.decode_event import decode_event

    assert decode_event(notification) == expected
