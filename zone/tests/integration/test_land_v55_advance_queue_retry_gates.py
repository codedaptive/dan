"""A held queue pass must not retry the recorded zone moves."""
from contextlib import nullcontext
from types import SimpleNamespace
import json
from unittest.mock import Mock

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_advance_retry_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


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
    monkeypatch.setattr(cl, "current_positions", Mock(return_value={"refs/heads/main": "current"}))
    (team.dir / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "current"}}))
    monkeypatch.setattr(cl, "move_zones_onto", move)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "entries", Mock(return_value=[]))
    monkeypatch.setattr(cl, "lane_hold_moved_owed", Mock())
    monkeypatch.setattr(cl, "queue_priorities", Mock(return_value={}))
    monkeypatch.setattr(cl, "ready_batch", Mock(return_value=(None, [])))
    return team, path, move


@pytest.mark.parametrize("hold", ["restart", "positions"], ids=["restart", "positions"])
def test_hold_skips_retry(setup, hold):
    team, path, move = setup
    if hold == "restart":
        restart = team.dir / "restart" / "queue-run.json"
        restart.parent.mkdir()
        restart.write_text("{}")
    else:
        cl.positions_hold.return_value = True
        (team.dir / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": "old"}}))
    before = path.read_bytes()

    assert cl.advance_queue(team) is False
    assert path.read_bytes() == before
    move.assert_not_called()


@pytest.mark.parametrize("lock_state", ["open", "held"])
def test_open_gates_retry_recorded_moves(setup, monkeypatch, lock_state):
    team, path, move = setup
    if lock_state == "held":
        class HeldLock:
            def __enter__(self):
                raise RuntimeError("held")

            def __exit__(self, *exc):
                pass

        monkeypatch.setattr(cl, "Lock", lambda team: HeldLock())
        with pytest.raises(RuntimeError, match="held"):
            cl.advance_queue(team)
    else:
        assert cl.advance_queue(team) is False
    move.assert_called_once_with(team, "main", ["web"], team.dir / "jj.toml", published=None)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
