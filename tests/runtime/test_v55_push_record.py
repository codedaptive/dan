# codechi:test zut
import pytest


@pytest.mark.parametrize("initial,state,expected", [
    ({}, None, {"state": "lanes", "lanes": ["cli"], "exchange": ["new"],
                "tool_versions": [{"commit": "new", "python3": "py", "git": "git"}]}),
    ({"state": "lanes", "lanes": ["cli"], "exchange": ["old"]}, "main",
     {"state": "main", "lanes": ["cli"], "exchange": ["old", "new"],
      "tool_versions": [{"commit": "new", "python3": "py", "git": "git"}]}),
    ({"state": "integration", "lanes": ["web"], "exchange": [], "tool_versions": [{"commit": "old"}]}, None,
     {"state": "integration", "lanes": ["web", "cli"], "exchange": ["new"],
      "tool_versions": [{"commit": "old"}, {"commit": "new", "python3": "py", "git": "git"}]}),
], ids=["new", "existing-lane", "preserve-state"])
def test_push_record(initial, state, expected):
    from dan.runtime.doors.push_record import push_record

    team = {"features": {"f1": initial}} if initial else {}
    assert push_record(team, "f1", "cli", "new", {"python3": "py", "git": "git"}, state) is None
    assert team["features"]["f1"] == expected
