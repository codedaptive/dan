"""Exercise cmd_send_back's round history and existing-record refusal through the real record check and save."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
loader = importlib.machinery.SourceFileLoader("cl_v55_send_back_zit", str(ROOT / "bin" / "codeteam-land"))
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
