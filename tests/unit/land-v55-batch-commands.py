"""Batch dispatch, verdicts, conflict continuation, and CLI parsing."""
import importlib.machinery
import importlib.util
import json
import subprocess
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_batch_commands", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class DieCalled(Exception):
    def __init__(self, message, code=cl.REFUSED):
        super().__init__(message, code)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=Path("/repo"), integration="integration", m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "Lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "jj_failures", lambda step: nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: Path("/cfg"))
    monkeypatch.setattr(cl, "positions_hold", lambda team: False)
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "batch_queue", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "fail_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "fail_landing", Mock())
    monkeypatch.setattr(cl, "g7_slow_tests", Mock())
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: Path("/integration"))
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(resolve_revision=Mock(side_effect=lambda repo, change, config: (change, "COMMIT"))))
    return team


@pytest.mark.parametrize("all_flag", [False, True])
def test_empty_batch_reports_nothing_waiting(setup, capsys, all_flag):
    cl.cmd_land_change(setup, SimpleNamespace(change=None, all=all_flag))
    assert "nothing to land: no approved squash waits" in capsys.readouterr().out
    cl.land_batch.assert_not_called()


def test_one_waiting_squash_uses_single_landing_path(setup, tmp_path, monkeypatch):
    cl.batch_queue.return_value = ["A"]
    (tmp_path / "zwt" / "app").mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: "A")
    monkeypatch.setattr(cl, "land_under_zit_lock", Mock(return_value=(Path("/integration"), "CA", SimpleNamespace(landed=True, position="P1", resolved=[]))))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "recorded_positions", lambda path: {"refs/heads/main": "BASE"})
    monkeypatch.setattr(cl, "landing_list", lambda *args: ["a.py"])
    monkeypatch.setattr(cl, "now", lambda: "TIME")
    monkeypatch.setattr(cl, "comment_only_squash", lambda *args: False)
    monkeypatch.setattr(cl, "g7_commands", lambda *args: [])
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(cl, "wait_for_verdict", Mock(), raising=False)
    cl.cmd_land_change(setup, SimpleNamespace(change=None, all=True))
    cl.land_under_zit_lock.assert_called_once_with(setup, "A", "A", "app", Path("/cfg"))
    cl.land_batch.assert_not_called()


def test_change_and_all_are_conflicting_arguments(setup, monkeypatch):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    with pytest.raises(DieCalled) as exc:
        cl.cmd_land_change(setup, SimpleNamespace(change="A", all=True))
    assert exc.value.args == ("land-change: name a change or --all, not both", cl.CONFLICT)


def test_waiting_batch_refuses_and_lists_all_ids(setup, monkeypatch):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps({"batch": [{"change_id": "A"}, {"change_id": "B"}]}))
    with pytest.raises(DieCalled) as exc:
        cl.cmd_land_change(setup, SimpleNamespace(change=None, all=True))
    assert exc.value.args == (
        "land-change: A B are landed and wait for one verdict: land-verdict pass|fail", cl.REFUSED)
    cl.batch_queue.assert_not_called()


@pytest.mark.parametrize(("change", "verdict"), [(None, "pass"), ("B", "pass"), ("A", "fail")])
def test_batch_verdict_dispatch_and_single_slow_flag_for_first_member(setup, change, verdict):
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    failures = ["app/a.py:3 bad"] if verdict == "fail" else []
    cl.cmd_land_verdict(setup, SimpleNamespace(change=change, verdict=verdict, failure=failures))
    cl.g7_slow_tests.assert_called_once_with(setup, Path("/integration"), {**rec, **rec["batch"][0]})
    if verdict == "pass":
        cl.publish_batch.assert_called_once_with(setup, rec, Path("/integration"), Path("/cfg"))
        cl.fail_batch.assert_not_called()
    else:
        cl.fail_batch.assert_called_once_with(setup, change, rec, Path("/integration"), failures, Path("/cfg"))
        cl.publish_batch.assert_not_called()


@pytest.mark.parametrize("verdict", ["pass", "fail"])
def test_single_verdict_keeps_single_dispatch(setup, verdict):
    rec = {"change_id": "A", "zone": "app"}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    failures = ["app/a.py:3 bad"] if verdict == "fail" else []
    cl.cmd_land_verdict(setup, SimpleNamespace(change="A", verdict=verdict, failure=failures))
    if verdict == "pass":
        cl.publish_landing.assert_called_once_with(setup, "A", rec, Path("/integration"), Path("/cfg"))
    else:
        cl.fail_landing.assert_called_once_with(setup, rec, Path("/integration"), failures, Path("/cfg"))


def test_conflict_go_on_notifies_and_returns(setup, monkeypatch, capsys):
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-app")
    landing = SimpleNamespace(conflicts=["a.py"], resolved=["CHANGELOG.md"])
    assert cl.refuse_conflicted_landing(setup, "A", "app", landing, go_on=True) is None
    setup.notify.assert_called_once_with("coord-app", "REQUEST", "A conflicted on integration: a.py; the squash comes back with the same change ID to resolve and squash again")
    assert capsys.readouterr().out == "conflicted A: back to zone/app\nunion-resolved: CHANGELOG.md\n  a.py\n"


@pytest.mark.parametrize(("argv", "name", "change", "verdict", "all_flag", "failure"), [
    (["land-change"], "cmd_land_change", None, None, False, None),
    (["land-change", "--all"], "cmd_land_change", None, None, True, None),
    (["land-verdict", "pass"], "cmd_land_verdict", None, "pass", None, None),
    (["land-verdict", "X", "fail", "--failure", "a.py:3 x"], "cmd_land_verdict", "X", "fail", None, ["a.py:3 x"]),
])
def test_parser_dispatches_batch_forms(monkeypatch, argv, name, change, verdict, all_flag, failure):
    team, command = Mock(), Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, name, command)
    cl.main(["manifest.toml", *argv])
    command.assert_called_once()
    args = command.call_args.args[1]
    assert args.change == change
    if name == "cmd_land_change":
        assert args.all is all_flag
    else:
        assert args.verdict == verdict
        if failure is not None:
            assert args.failure == failure


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
