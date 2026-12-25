# codechi:test zit
"""Admission, reservation and runner boundaries use one in-memory checkout and clock."""
import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation import reservations, runner, stages
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    return validation_inputs(line_buffered_stdout=Mock(), localtime=time.gmtime)


@pytest.fixture
def team(ports):
    return SimpleNamespace(dir=ports.root, repo=ports.root, manifest=ports.root / "demo.toml",
                           integration="integration", landing="landing", m={}, lab=False,
                           c=lambda key, default: default, notify=Mock())


@pytest.mark.parametrize("restart", [True, False])
def test_build_queue_restart_precedes_runner_restart_and_poll(ports, team, monkeypatch, restart):
    calls = []
    monkeypatch.setattr(runner, "drive_buildq_restart", lambda *_: calls.append("buildq"))
    monkeypatch.setattr(runner, "runner_restart", lambda *_: calls.append("runner") or restart)
    monkeypatch.setattr(runner, "due_validation", lambda *_: calls.append("due"))
    assert runner.cmd_validate_run(ports, team, SimpleNamespace(once=True)) is None
    assert calls == (["buildq", "runner"] if restart else ["buildq", "runner", "due", "runner"])


@pytest.mark.parametrize('stdout,stderr,rc,expected', [
    ('{"result":"error","detail":"not run"}\n',
     'ccdan land slot: submitted 100\nccdan land slot: started 103\nccdan land slot: finished 108\n', 0,
     'validation 0123456789 error (queued 3 s, ran 5 s)'),
    ('{"result":"error","detail":"not run"}\n', '', 0, 'validation 0123456789 error'),
    ('', 'ccdan slot: unavailable\n', 7, 'validation 0123456789 queue fault'),
], ids=['timed', 'untimed', 'queue-fault'])
def test_cmd_validate_run_reports_result(ports, team, stdout, stderr, rc, expected):
    from dan.landing.validation.remote_check import REMOTE_CHECK
    from dan.model.process import Result

    ports.here, ports.env, ports.stdout = Path('/checkout/bin'), {}, Mock()
    ports.buildq_dir = lambda: ports.root / 'run/queue'
    team.root, team.zones = ports.root, {}
    team.m = {'env': {'TMPDIR': '/checkout/tmp'}}
    team.c = lambda key, default: 'true' if key == 'bob_notify' else default
    clone = ports.root / 'clone'
    team.cfg = {'validate': {'local': True, 'path': str(clone), 'suite': 'test'}}
    ports.files.ensure_folder(clone / '.git')
    ports.files.write_text(clone / '.git/land-check', REMOTE_CHECK)
    ports.proc.programs['git'] = lambda invocation: (0, Result(
        0, b'0123456789abcdef\n' if invocation.argv[1] == 'rev-parse' else b''))
    ports.proc.programs['sh'] = lambda invocation: (0, Result(0, b'fingerprint'))
    ports.proc.programs['/bin/sh'] = lambda invocation: (0, Result(rc, stdout.encode(), stderr.encode()))
    row = runner.cmd_validate_run(ports, team, SimpleNamespace(once=True))
    assert row is not None
    ports.stdout.assert_called_once_with(expected)


def test_pending_restart_does_not_block_admission(ports, monkeypatch):
    monkeypatch.setattr(stages, "now", lambda _: "now")
    folder = ports.root / "restart"
    ports.files.ensure_folder(folder)
    ports.files.write_text(folder / "buildq.json", "{}")
    with stages.stage_admit(ports, "Stage 6", "validate", ports.root / "queue"):
        marker, = ports.files.glob(folder / "stages", "*.json")
        assert json.loads(ports.files.read_text(marker)) == dict(stage="Stage 6", name="validate", pid=42, started="now")
    assert not ports.files.exists(marker) and ports.files.exists(folder / "buildq.json")


def test_reservation_uses_manifest_owner_and_fake_clock(ports, team, capsys):
    store = Mock()
    ports.reservations = Mock(return_value=store)
    store.take.return_value = {"by": "demo", "until": 3600}
    store.release.return_value = True
    args = SimpleNamespace(host="remote", minutes=60, reason="test")
    reservations.cmd_host_reserve(ports, team, args)
    ports.clock.sleep(2)
    reservations.cmd_host_release(ports, team, args)
    store.take.assert_called_once_with("remote", 60, "demo", "test", 0)
    store.release.assert_called_once_with("remote", "demo", 2)
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("remote reserved by demo until ") and lines[1] == "remote released"
