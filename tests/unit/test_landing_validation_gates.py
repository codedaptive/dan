# codechi:test zit
"""Evidence, promotion and runner boundaries use one in-memory checkout and clock."""
import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation import promotion, reservations, runner, stages
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    return validation_inputs(line_buffered_stdout=Mock(), localtime=time.gmtime)


@pytest.fixture
def team(ports):
    return SimpleNamespace(dir=ports.root, repo=ports.root, manifest=ports.root / "demo.toml",
                           integration="integration", landing="landing", m={}, lab=False,
                           c=lambda key, default: default, notify=Mock())


@pytest.mark.parametrize("gate,reason", [
    ("inner", "inside a --with set"), ("missing", "no passing Stage 6"), ("open", "one, two"),
    ("ancestry", "not on landing"), ("held", "checked out in /other"), ("checkout", "not on main"),
])
def test_promotion_refuses_before_writing_intent(ports, team, monkeypatch, gate, reason):
    replies = dict(move_tip=None, set_inner_commits=["C"] if gate == "inner" else [],
                   validation_rows=[] if gate == "missing" else [dict(commit="C", result="pass", tests=[])],
                   all_findings=[], landed_hashes={}, ancestry=lambda *_: gate != "ancestry",
                   unfixed_failures=["one", "two"] if gate == "open" else [],
                   integration_holders=["/other"] if gate == "held" else [], out="topic")
    for name, value in replies.items():
        monkeypatch.setattr(promotion, name, Mock(return_value=value))
    with pytest.raises(promotion.PromotionRefused, match=reason):
        promotion.stage7(ports, team, "C")
    assert not ports.files.exists(team.dir / "promote.json")


@pytest.mark.parametrize("base", ["C", "newer"])
def test_already_promoted_has_no_side_effects(ports, team, monkeypatch, base):
    monkeypatch.setattr(promotion, "check_promotion", Mock())
    monkeypatch.setattr(promotion, "out", Mock(return_value=base))
    monkeypatch.setattr(promotion, "ancestry", Mock(return_value=lambda a, b: (a, b) == ("C", "newer")))
    monkeypatch.setattr(promotion, "finish_promotion", Mock(side_effect=AssertionError))
    assert promotion.stage7(ports, team, "C") == base
    assert not ports.files.exists(team.dir / "promote.json")


@pytest.mark.parametrize("error", [SystemExit(5), promotion.StampFailed("stamp refused")])
def test_stamp_failure_leaves_documents_owed(ports, team, monkeypatch, error):
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    ports.diagnostic = Mock()
    monkeypatch.setattr(promotion, "stamp_docs", Mock(side_effect=error))
    promotion.promotion_stamp(ports, team, "C", "previous")
    assert "Promoted without a stamp" in ports.diagnostic.call_args.args[0]
    assert team.notify.call_args.args[:2] == ("Orc-Dan2x", "NOTE")
    assert "documents stay owed" in team.notify.call_args.args[-1]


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
    team.root, team.v55, team.zones = ports.root, True, {}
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
    with stages.stage_admit(ports, "Stage 6", "validate", ports.root / "queue", team="ours"):
        marker, = ports.files.glob(folder / "stages", "*.json")
        row = json.loads(ports.files.read_text(marker))
        assert row["team"] == "ours" and "wos" not in row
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
