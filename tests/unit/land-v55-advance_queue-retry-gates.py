"""A held queue pass must not retry the recorded zone moves."""
import importlib.machinery
import importlib.util
import os
from contextlib import nullcontext
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_advance_retry_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    (tmp_path / "zwt/web").mkdir(parents=True)
    path = tmp_path / "v55-moves.json"
    path.write_bytes(b'{ "web": "failed: boom" }\n')
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, v55=True, m={"base": "main"}, notify=Mock())
    move = Mock()
    monkeypatch.setattr(cl, "prune_queue", Mock())
    monkeypatch.setattr(cl, "Lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "positions_hold", Mock(return_value=False))
    monkeypatch.setattr(cl, "move_zones_onto", move)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "entries", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_hold_moved_owed", Mock())
    monkeypatch.setattr(cl, "queue_priorities", Mock(return_value={}))
    monkeypatch.setattr(cl, "ready_batch", Mock(return_value=(None, [])))
    return team, path, move


def test_restart_hold_skips_retry(setup):
    team, path, move = setup
    restart = team.dir / "restart" / "queue-run.json"
    restart.parent.mkdir()
    restart.write_text("{}")
    before = path.read_bytes()

    assert cl.advance_queue(team) is False
    assert path.read_bytes() == before
    move.assert_not_called()


def test_positions_hold_skips_retry(setup):
    team, path, move = setup
    cl.positions_hold.return_value = True
    before = path.read_bytes()

    assert cl.advance_queue(team) is False
    assert path.read_bytes() == before
    move.assert_not_called()


def test_open_gates_retry_recorded_moves(setup):
    team, path, move = setup

    assert cl.advance_queue(team) is False
    move.assert_called_once_with(team, "main", ["web"], team.dir / "jj.toml")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
