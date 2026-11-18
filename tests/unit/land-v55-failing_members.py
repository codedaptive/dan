"""Failure ownership and conservative fallback."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_failing_members", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_owned_failures_go_to_their_members_and_unowned_to_fallback(monkeypatch):
    team = SimpleNamespace(zones={"app": ["app"], "lib": ["lib"], "ext": ["ext"]})
    folder = Path("/integration")
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"], raising=False)
    monkeypatch.setattr(cl, "owning_zone", lambda zones, path, in_scope: {"app/a.py": "app", "lib/b.py": "lib", "ext/x.py": "ext"}[path])
    fallback = Mock(return_value=["B"])
    monkeypatch.setattr(cl, "unowned_failure", fallback, raising=False)
    assert cl.failing_members(team, folder, rec, ["lib/b.py:2 b", "ext/x.py:3 x", "app/a.py:1 a"]) == ({
        "A": ["app/a.py:1 a"], "B": ["lib/b.py:2 b", "ext/x.py:3 x"]}, [])
    fallback.assert_called_once_with(team, folder, rec, "ext/x.py:3 x")


def test_unmatched_failures_are_returned_separately(monkeypatch):
    team = SimpleNamespace(zones={})
    rec = {"batch": [{"change_id": "A", "zone": "app"}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"])
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value=None))
    monkeypatch.setattr(cl, "unowned_failure", Mock(return_value=[]))
    assert cl.failing_members(team, Path("/integration"), rec, ["outside/test.py:7 failed"]) == ({}, ["outside/test.py:7 failed"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
