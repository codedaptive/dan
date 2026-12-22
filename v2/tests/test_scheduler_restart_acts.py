# codechi:test zut
import pytest

from dan.scheduler.restart_acts import restart_acts


@pytest.mark.parametrize("status,records,actions,ends,expected_records,expected_actions", [
    pytest.param("working", {"a": {"restart_pending": True}}, [], set(),
                 {"a": {"restart_pending": True, "restart_marked_at": 10000}}, [], id="unstamped"),
    pytest.param("working", {"a": {"restart_pending": None}}, [], set(),
                 {"a": {"restart_pending": None}}, [], id="not-marked"),
    pytest.param("working", {"a": {"restart_pending": True, "restart_marked_at": 9000}}, [], set(),
                 {"a": {"restart_pending": True, "restart_marked_at": 9000}}, [], id="stamped"),
    pytest.param("working", {"a": {"restart_pending": True, "restart_marked_at": 6400}},
                 [("deliver", "a", (1,)), ("start", "a"), ("redeliver", "a", (2,)),
                  ("deliver", "b", (3,))], {"a"},
                 {"a": {"restart_pending": True, "restart_marked_at": 6400}},
                 [("redeliver", "a", (2,)), ("deliver", "b", (3,)), ("restart", "a", "asked", (1,))],
                 id="deadline-actions"),
    pytest.param("idle", {"a": {"restart_pending": True, "restart_marked_at": 9000}},
                 [("deliver", "a", (1, 4))], set(),
                 {"a": {"restart_pending": True, "restart_marked_at": 9000}},
                 [("restart", "a", "sleep", (1, 4))], id="ready-actions"),
])
def test_restart_acts(status, records, actions, ends, expected_records, expected_actions):
    result = restart_acts(["a", "b"], {"a": status, "b": "working"}, records, 10000, ends, acts=actions)
    assert records == expected_records
    assert result == expected_actions
