"""Unit contracts for v5.5 review findings and incremental review."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_send_back", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    root = tmp_path / "team"
    (root / "zwt" / "app").mkdir(parents=True)
    (root / "zwt" / "orc").mkdir()
    land = root / "land"
    land.mkdir()
    team = SimpleNamespace(v55=True, zones={"app": [], "orc": []}, root=root, dir=land,
                           repo=tmp_path / "repo", m={"base": "main"},
                           c=lambda key, default: default, notify=Mock(), save_wo=Mock(),
                           wo_file=lambda wo: land / "wo" / f"{wo}.json")
    cfg = land / "config"
    resolve = Mock(return_value=("fullchange", "currentcommit"))
    squash = Mock(side_effect=lambda team, zone, cfg: "fullchange" if zone == "app" else None)
    show = Mock(return_value="diff output\n")
    save = Mock(wraps=cl.save_record)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "zone_squash", squash)
    monkeypatch.setattr(cl, "save_record", save)
    monkeypatch.setattr(cl, "now", Mock(return_value="review-time"))
    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", resolve)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(side_effect=AssertionError("unexpected jj call")))
    monkeypatch.setattr(cl.codeteam_jj, "show", show)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    monkeypatch.setattr(cl, "spawn", Mock(side_effect=AssertionError("unexpected notice")))
    monkeypatch.setattr(cl, "cmd_wo_cut", Mock(side_effect=AssertionError("unexpected work order")))
    monkeypatch.setattr(cl, "cmd_finding", Mock(side_effect=AssertionError("unexpected finding work")))
    return SimpleNamespace(team=team, cfg=cfg, resolve=resolve, squash=squash, show=show, save=save)


def args(findings=None, commit="currentcommit"):
    return SimpleNamespace(change="X", commit=commit, finding=findings if findings is not None else [
        ["a.py:3", "2", "boom"], ["b.py:4-6", "1", "x y"]])


def approval(team, commit="oldapproval"):
    path = team.dir / "approvals" / "fullchange.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"commit_id": commit}))
    return path


def sent_back(team, commit="reviewedcommit"):
    path = team.dir / "sent-back" / "fullchange.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"change_id": "fullchange", "commit_id": commit}))
    return path


def files(team):
    return {str(p.relative_to(team.dir)): p.read_bytes() for p in team.dir.rglob("*") if p.is_file()}


def test_send_back_requires_v55_before_jj(unit, capsys):
    unit.team.v55 = False
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args())
    assert exc.value.code == 5
    assert capsys.readouterr().err == "send-back needs [land] v55\n"
    unit.resolve.assert_not_called()
    unit.squash.assert_not_called()
    unit.team.notify.assert_not_called()
    assert files(unit.team) == {}


@pytest.mark.parametrize("where", ["a.py", "a.py:x", "a.py:3-", "a b.py:3"])
@pytest.mark.parametrize("position", [0, 1])
def test_send_back_rejects_bad_where_before_jj(unit, capsys, where, position):
    before = files(unit.team)
    findings = [["a.py:3", "2", "boom"], ["b.py:4", "1", "other"]]
    findings[position][0] = where
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args(findings))
    assert exc.value.code == 5
    assert where in capsys.readouterr().err
    unit.resolve.assert_not_called()
    unit.team.notify.assert_not_called()
    assert files(unit.team) == before


@pytest.mark.parametrize("severity", ["0", "4", "high", "02"])
@pytest.mark.parametrize("position", [0, 1])
def test_send_back_rejects_bad_severity_before_jj(unit, capsys, severity, position):
    before = files(unit.team)
    findings = [["a.py:3", "2", "boom"], ["b.py:4", "1", "other"]]
    findings[position][1] = severity
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args(findings))
    assert exc.value.code == 5
    assert severity in capsys.readouterr().err
    unit.resolve.assert_not_called()
    unit.team.notify.assert_not_called()
    assert files(unit.team) == before


def test_send_back_rejects_stale_commit_without_side_effects(unit, capsys):
    approval(unit.team)
    before = files(unit.team)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args(commit="stale"))
    assert exc.value.code == 5
    assert capsys.readouterr().err == "send-back X: it is at currentcommit, not stale; review it again\n"
    unit.resolve.assert_called_once_with(unit.team.repo, "X", config=unit.cfg)
    unit.team.notify.assert_not_called()
    assert files(unit.team) == before


def test_send_back_rejects_unowned_squash(unit, capsys):
    approval(unit.team)
    before = files(unit.team)
    unit.squash.return_value = None
    unit.squash.side_effect = None
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args())
    assert exc.value.code == 5
    assert capsys.readouterr().err == "send-back X: no zone's squash record holds fullchange\n"
    unit.team.notify.assert_not_called()
    assert files(unit.team) == before


def test_send_back_records_ordered_findings_and_previous_approval(unit):
    approval(unit.team)
    cl.cmd_send_back(unit.team, args())
    path = unit.team.dir / "sent-back" / "fullchange.json"
    assert json.loads(path.read_text()) == {
        "change_id": "fullchange", "commit_id": "currentcommit", "zone": "app",
        "findings": [{"where": "a.py:3", "severity": 2, "what": "boom"},
                     {"where": "b.py:4-6", "severity": 1, "what": "x y"}],
        "time": "review-time", "previous_approval": "oldapproval"}
    assert unit.save.call_count == 1
    assert unit.save.call_args.args[0] == path


def test_send_back_without_approval_records_null(unit):
    cl.cmd_send_back(unit.team, args())
    record = json.loads((unit.team.dir / "sent-back" / "fullchange.json").read_text())
    assert record["previous_approval"] is None


def test_send_back_removes_approval_and_does_not_open_work(unit):
    path = approval(unit.team)
    cl.cmd_send_back(unit.team, args())
    assert not path.exists()
    assert set(files(unit.team)) == {"sent-back/fullchange.json"}
    unit.team.save_wo.assert_not_called()
    cl.cmd_wo_cut.assert_not_called()
    cl.cmd_finding.assert_not_called()
    unit.team.notify.assert_called_once()


@pytest.mark.parametrize(("zone", "recipient"), [("app", "Coord-app"), ("orc", "orc")])
def test_send_back_notifies_coordinator_once_with_all_findings(unit, zone, recipient):
    unit.squash.side_effect = lambda team, candidate, cfg: "fullchange" if candidate == zone else None
    cl.cmd_send_back(unit.team, args())
    unit.team.notify.assert_called_once()
    to, kind, text = unit.team.notify.call_args.args
    assert (to, kind) == (recipient, "REQUEST")
    for value in ("fullchange", "currentcommit", "a.py:3 severity 2", "boom", "b.py:4-6 severity 1", "x y"):
        assert value in text


def test_send_back_picks_first_existing_matching_zone(unit):
    unit.team.zones = {"missing": [], "app": [], "orc": []}
    unit.squash.side_effect = lambda team, zone, cfg: "fullchange"
    cl.cmd_send_back(unit.team, args())
    record = json.loads((unit.team.dir / "sent-back" / "fullchange.json").read_text())
    assert record["zone"] == "app"
    assert all(call.args[1] != "missing" for call in unit.squash.call_args_list)


def test_send_back_prints_change_and_current_commit(unit, capsys):
    cl.cmd_send_back(unit.team, args())
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1
    assert output.startswith("sent back fullchange currentcommit")


def test_send_back_parser_dispatches_findings(monkeypatch):
    team = object()
    dispatch = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_send_back", dispatch, raising=False)
    cl.main(["manifest.toml", "send-back", "X", "C", "--finding", "a.py:3", "2", "boom",
             "--finding", "b.py:4-6", "1", "x y"])
    dispatch.assert_called_once()
    received_team, received = dispatch.call_args.args
    assert received_team is team
    assert (received.change, received.commit, received.finding) == (
        "X", "C", [["a.py:3", "2", "boom"], ["b.py:4-6", "1", "x y"]])


def test_send_back_parser_requires_finding(monkeypatch, capsys):
    monkeypatch.setattr(cl, "Team", Mock())
    with pytest.raises(SystemExit) as exc:
        cl.main(["manifest.toml", "send-back", "X", "C"])
    assert exc.value.code == 2
    assert "--finding" in capsys.readouterr().err
    cl.Team.assert_not_called()


def test_show_prefers_approval_to_older_sent_back(unit, capsys):
    approval(unit.team, "apprcommit")
    sent_back(unit.team, "oldercommit")
    cl.cmd_show(unit.team, SimpleNamespace(change="X", since_approval=True))
    unit.show.assert_called_once_with(unit.team.repo, "X", config=unit.cfg, approved="apprcommit")
    assert capsys.readouterr().out == "diff output\n"


def test_show_uses_sent_back_commit_without_approval(unit, capsys):
    sent_back(unit.team)
    cl.cmd_show(unit.team, SimpleNamespace(change="X", since_approval=True))
    unit.show.assert_called_once_with(unit.team.repo, "X", config=unit.cfg, approved="reviewedcommit")
    assert capsys.readouterr().out == "diff output\n"


def test_show_since_approval_without_review_dies(unit, capsys):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_show(unit.team, SimpleNamespace(change="X", since_approval=True))
    assert exc.value.code == 5
    assert capsys.readouterr().err == "show X: no approval recorded\n"
    unit.show.assert_not_called()


def test_show_without_since_approval_shows_full_diff(unit, capsys):
    approval(unit.team, "apprcommit")
    sent_back(unit.team)
    cl.cmd_show(unit.team, SimpleNamespace(change="X", since_approval=False))
    unit.show.assert_called_once_with(unit.team.repo, "X", config=unit.cfg, approved=None)
    assert capsys.readouterr().out == "diff output\n"


def test_second_send_back_preserves_first_round(unit):
    approval(unit.team)
    cl.cmd_send_back(unit.team, args())
    unit.resolve.return_value = ("fullchange", "secondcommit")
    cl.now.return_value = "second-time"
    cl.cmd_send_back(unit.team, args([["c.py:7", "3", "third"]], commit="secondcommit"))
    path = unit.team.dir / "sent-back" / "fullchange.json"
    assert json.loads(path.read_text()) == {
        "change_id": "fullchange", "commit_id": "secondcommit", "zone": "app",
        "findings": [{"where": "c.py:7", "severity": 3, "what": "third"}],
        "time": "second-time", "previous_approval": None,
        "earlier": [{"commit_id": "currentcommit", "zone": "app",
                     "findings": [{"where": "a.py:3", "severity": 2, "what": "boom"},
                                  {"where": "b.py:4-6", "severity": 1, "what": "x y"}],
                     "time": "review-time", "previous_approval": "oldapproval"}],
    }


def test_third_send_back_appends_rounds_oldest_first(unit):
    cl.cmd_send_back(unit.team, args([["a.py:1", "1", "first"]]))
    unit.resolve.return_value = ("fullchange", "secondcommit")
    cl.now.return_value = "second-time"
    approval(unit.team, "approval-between")
    cl.cmd_send_back(unit.team, args([["b.py:2", "2", "second"]], commit="secondcommit"))
    unit.resolve.return_value = ("fullchange", "thirdcommit")
    cl.now.return_value = "third-time"
    cl.cmd_send_back(unit.team, args([["c.py:3", "3", "third"]], commit="thirdcommit"))
    path = unit.team.dir / "sent-back" / "fullchange.json"
    assert json.loads(path.read_text()) == {
        "change_id": "fullchange", "commit_id": "thirdcommit", "zone": "app",
        "findings": [{"where": "c.py:3", "severity": 3, "what": "third"}],
        "time": "third-time", "previous_approval": None,
        "earlier": [
            {"commit_id": "currentcommit", "zone": "app", "findings": [{"where": "a.py:1", "severity": 1, "what": "first"}], "time": "review-time", "previous_approval": None},
            {"commit_id": "secondcommit", "zone": "app", "findings": [{"where": "b.py:2", "severity": 2, "what": "second"}], "time": "second-time", "previous_approval": "approval-between"},
        ],
    }


@pytest.mark.parametrize("bad", [b"not json\n", b'[]\n', b'{"change_id":"fullchange","commit_id":"c","zone":"app","findings":[],"earlier":null}\n'])
def test_send_back_refuses_bad_existing_record_without_side_effects(unit, capsys, bad):
    path = unit.team.dir / "sent-back" / "fullchange.json"
    path.parent.mkdir()
    path.write_bytes(bad)
    approved = approval(unit.team)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args())
    assert exc.value.code == 5
    assert str(path) in capsys.readouterr().err
    assert path.read_bytes() == bad
    assert approved.exists()
    unit.save.assert_not_called()
    unit.team.notify.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
