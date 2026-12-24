# codechi:test zit
"""Retries leave enough durable state to finish the recorded operation."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.positions import guard
from dan.landing.recheck import advance
from dan.landing.validation import checkout, services
from dan.landing.validation import runner as validation
from dan.testing.validation import validation_inputs


@pytest.fixture
def team():
    return SimpleNamespace(dir=Path("/checkout"), repo=Path("/checkout"), m={}, cfg={"enabled": True},
                           manifest=Path("demo.toml"), integration="integration")


def test_dirty_checkout_reports_owed_restarts(monkeypatch, team):
    ports = validation_inputs()
    note, move = Mock(), Mock()
    monkeypatch.setattr(checkout, "uncommitted", Mock(return_value=" M changed.py"))
    monkeypatch.setattr(checkout, "lfs_pointer_kept", Mock(return_value=None))
    monkeypatch.setattr(checkout, "_owed_restarts", Mock(return_value=(True, [], None)))
    monkeypatch.setattr(checkout, "promote_note", note)
    monkeypatch.setattr(checkout, "_move_live_checkout_error", move)
    checkout.move_live_checkout(ports, team, "old", "new")
    move.assert_not_called()
    assert all(word in note.call_args.args[-1] for word in
               ("changed.py", "codeteam2 loops", "landing runners", "build queue", "checkout --detach main"))


@pytest.mark.parametrize("started, waited", [(1, "set A"), (2, "no job running"), (3, "no job running")])
def test_restart_consumed_once_at_job_boundary(team, started, waited, capsys):
    ports = validation_inputs()
    path = team.dir / "restart" / "queue-run.json"
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, json.dumps({"tip": "abc", "requested_ts": 2}))
    assert services.runner_restart(ports, team, "queue-run", (started, lambda: "set A"))
    assert waited in capsys.readouterr().out
    assert not services.runner_restart(ports, team, "queue-run")


@pytest.mark.parametrize("halted,passes,now", [(False, 3, 15), (True, 0, 60)])
def test_queue_run_passes_until_restarted_and_idles_while_halted(team, monkeypatch, halted, passes, now):
    ports = validation_inputs(line_buffered_stdout=Mock())
    team.c = lambda key, default: 5
    monkeypatch.setattr(advance, "drive_buildq_restart", Mock())
    monkeypatch.setattr(advance, "runner_restart", lambda *_: ports.clock.now() >= now)
    monkeypatch.setattr(advance, "halted", Mock(return_value=halted))
    monkeypatch.setattr(advance, "queue_maintenance", Mock(return_value=0))
    moves = Mock(side_effect=lambda *a, **k: ports.line_buffered_stdout.assert_called_once_with())
    monkeypatch.setattr(advance, "advance_moves", moves)
    advance.cmd_queue_run(team, SimpleNamespace(once=False), ports=ports)
    assert moves.call_count == passes and ports.clock.now() == now


def test_runner_line_buffers_before_first_lock(team, monkeypatch):
    ports = validation_inputs(line_buffered_stdout=Mock())

    def busy(*args, **kwargs):
        ports.line_buffered_stdout.assert_called_once_with()
        return None

    monkeypatch.setattr(ports.files, "lock", busy)
    validation.cmd_validate_run(ports, team, None)


def test_accept_records_publications_before_releasing_stop(monkeypatch, team):
    ports = validation_inputs(output=Mock())
    path, stopped = team.dir / guard.POSITIONS_FILE, team.dir / guard.STOPPED_FILE
    old, new = {"main": "old"}, {"main": "tip"}
    ports.files.write_text(path, json.dumps({"refs": old}))
    ports.files.write_text(stopped, "hold")

    def publish(p, t, before, after):
        assert (before, after) == (old, new)
        assert p.files.exists(stopped) and json.loads(p.files.read_text(path))["refs"] == old

    monkeypatch.setattr(guard, "current_positions", Mock(return_value=new))
    accepted = Mock(side_effect=publish)
    monkeypatch.setattr(guard, "accepted_publications", accepted)
    guard.cmd_accept_positions(ports, team, None)
    accepted.assert_called_once()
    assert json.loads(ports.files.read_text(path))["refs"] == new
    assert not ports.files.exists(stopped)
    ports.output.assert_called_once_with("main tip")
