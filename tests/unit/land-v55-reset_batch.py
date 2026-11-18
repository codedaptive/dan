"""Batch reset peels merge commits newest first."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_reset_batch", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_peels_to_previous_positions_before_resetting_to_base(monkeypatch):
    team = SimpleNamespace(integration="integration")
    folder, cfg = Path("/integration"), Path("/config")
    rec = {"base": "BASE", "batch": [{"position": "P1"}, {"position": "P2"}, {"position": "P3"}]}
    events = []
    jj = SimpleNamespace(reset_integration=Mock(side_effect=lambda *a, **kw: events.append((a, kw))))
    reset = Mock(side_effect=lambda *a, **kw: events.append("base") or "BASE")
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "reset_landing", reset)
    assert cl.reset_batch(team, rec, folder, cfg, "ORIGIN", "custom-step") == "BASE"
    assert events == [((folder, "integration", "P2"), {"config": cfg}), ((folder, "integration", "P1"), {"config": cfg}), "base"]
    reset.assert_called_once_with(team, rec, folder, cfg, "ORIGIN", "custom-step")


def test_single_record_uses_existing_reset(monkeypatch):
    team, rec, folder, cfg = object(), {"change_id": "A"}, Path("/integration"), Path("/config")
    reset = Mock(return_value="BASE")
    monkeypatch.setattr(cl, "reset_landing", reset)
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(reset_integration=Mock()))
    assert cl.reset_batch(team, rec, folder, cfg) == "BASE"
    reset.assert_called_once_with(team, rec, folder, cfg, None, "land-verdict")
    cl.codeteam_jj.reset_integration.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
