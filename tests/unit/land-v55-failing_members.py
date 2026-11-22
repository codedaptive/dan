"""Failure ownership and conservative fallback."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_failing_members", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("zones, rec, owners, fallback_members, failures, expected, fallback_line", [
    pytest.param({"app": ["app"], "lib": ["lib"], "ext": ["ext"]},
                 {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]},
                 {"app/a.py": "app", "lib/b.py": "lib", "ext/x.py": "ext"}, ["B"],
                 ["lib/b.py:2 b", "ext/x.py:3 x", "app/a.py:1 a"],
                 ({"A": ["app/a.py:1 a"], "B": ["lib/b.py:2 b", "ext/x.py:3 x"]}, []),
                 "ext/x.py:3 x", id="owned-and-fallback"),
    pytest.param({}, {"batch": [{"change_id": "A", "zone": "app"}]}, {}, [],
                 ["outside/test.py:7 failed"], ({}, ["outside/test.py:7 failed"]),
                 None, id="unmatched"),
])
def test_failing_members(monkeypatch, zones, rec, owners, fallback_members, failures, expected, fallback_line):
    team = SimpleNamespace(zones=zones)
    folder = Path("/integration")
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"])
    monkeypatch.setattr(cl, "owning_zone", lambda zones, path, in_scope: owners.get(path))
    fallback = Mock(return_value=fallback_members)
    monkeypatch.setattr(cl, "unowned_failure", fallback)
    assert cl.failing_members(team, folder, rec, failures) == expected
    if fallback_line is not None:
        fallback.assert_called_once_with(team, folder, rec, fallback_line)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
