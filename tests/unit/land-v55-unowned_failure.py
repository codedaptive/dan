"""Conservative attribution of failures without a batch owner."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_unowned_failure", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(zones={"external": ["ext"]})
    rec = {"base": "BASE", "batch": [{"change_id": "A", "changed": ["a.py"]}, {"change_id": "B", "changed": ["b.py"]}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"], raising=False)
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value="external"))
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    return team, rec


def test_changed_path_identifies_member(setup):
    team, rec = setup
    assert cl.unowned_failure(team, Path("/integration"), rec, "a.py") == ["A"]


def test_reaching_owning_zone_identifies_member(setup):
    team, rec = setup
    cl.reach.side_effect = lambda team, folder, files, base: ["external"] if files == ["b.py"] else []
    assert cl.unowned_failure(team, Path("/integration"), rec, "ext/test.py") == ["B"]


def test_unexplained_failure_returns_every_member(setup):
    team, rec = setup
    assert cl.unowned_failure(team, Path("/integration"), rec, "ext/test.py") == ["A", "B"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
