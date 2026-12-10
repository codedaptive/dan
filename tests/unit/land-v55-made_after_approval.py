import importlib
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_made_after_approval")


@pytest.mark.parametrize("approved,times,expected", [
    pytest.param("2026-01-01T00:00:00+00:00", {"C": 1767225600}, True, id="equal"),
    pytest.param("2026-01-01T00:00:00+00:00", {"C": 1767225599}, False, id="one-second-earlier"),
    pytest.param("2026-01-01T00:00:00", {"C": 1767225600}, None, id="no-offset"),
    pytest.param("not-iso", {"C": 1767225600}, None, id="not-iso"),
    pytest.param("2026-01-01T00:00:00+00:00", {}, None, id="commit-missing"),
])
def test_made_after_approval(monkeypatch, approved, times, expected):
    team = object()
    monkeypatch.setattr(cl, "commit_times", Mock(return_value=times))
    assert cl.made_after_approval(team, {"approved": approved}, "C") is expected
