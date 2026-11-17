"""G7 failure-zone masking for a re-landed remainder."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_g7_masked", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize(("owner", "expected"), [("app", True), ("other", False), (None, True)])
def test_failure_zone_masks_only_when_reached_or_unowned(monkeypatch, owner, expected):
    team = SimpleNamespace(zones={"app": ["app"], "other": ["other"]})
    folder = Path("/integration")
    rec = {"base": "BASE", "changed": ["lib/a.py"]}
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value=owner))
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    assert cl.g7_masked(team, folder, rec, ["app/test.py:7 bad"]) is expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
