"""Both zone-move paths re-read and save the moves record under its lock."""
import importlib
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_moves_record_under_lock", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("operation", ["move_zones_onto", "failure-path"])
def test_moves_record_under_lock(monkeypatch, tmp_path, operation):
    (tmp_path / "zwt/app").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", m={}, zones=["app"],
                           notify=Mock(), c=lambda key, default: default)
    move = cl.codeteam_jj.ZoneMove("later", {}, None, None, None)
    jj = SimpleNamespace(squash_out=Mock(return_value=None), JjError=cl.codeteam_jj.JjError,
                         move_zones=Mock(return_value={"zone/app": move}))
    if operation == "failure-path":
        jj.move_zones.side_effect = jj.JjError("move failed")
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    inside = False
    locks, reads, saves = [], [], []
    file_lock, moves_record, save_record = cl.file_lock, cl.moves_record, cl.save_record

    @contextmanager
    def recording_lock(path):
        nonlocal inside
        locks.append(path)
        with file_lock(path):
            inside = True
            try:
                yield
            finally:
                inside = False

    def read(path):
        reads.append((path, inside))
        return moves_record(path)

    def save(path, record):
        saves.append((path, inside))
        return save_record(path, record)

    monkeypatch.setattr(cl, "file_lock", recording_lock)
    monkeypatch.setattr(cl, "moves_record", Mock(side_effect=read))
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=save))
    if operation == "move_zones_onto":
        cl.move_zones_onto(team, "main", ["app"])
    else:
        with pytest.raises(SystemExit) as exc:
            cl.move_published_zones(team, "app", "X", "land-verdict")
        assert exc.value.code == 1

    path = team.dir / "v55-moves.json"
    assert locks == [team.dir / "v55-moves.json.lock"] * 2  # once per save: before the moves, and after (or on failure)
    assert (path, True) in reads
    assert (path, True) in saves


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
