"""Finding reports are associated with a published change."""
import contextlib
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_change_finding", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_SESSION", "Reviewer")
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchangeid123", "commit": "commit123456789"}), raising=False)
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(cl, "FindingsLock", lambda team: contextlib.nullcontext())
    items = []
    monkeypatch.setattr(cl, "load_findings", lambda team, feature: list(items))
    monkeypatch.setattr(cl, "save_findings", lambda team, feature, value: items.__setitem__(slice(None), value))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone)
    monkeypatch.setattr(cl, "agree_finding", Mock())
    monkeypatch.setattr(cl, "finding_work_orders", lambda team, feature, wos, me: ({"W1"}, {}))
    monkeypatch.setattr(cl, "validate_finding", lambda team, args, in_feature, **kwargs: setattr(args, "wo", args.wo or []))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(v55=True, dir=tmp_path, zones={"app": []}, manifest="team.toml", notify=Mock(), m={}, c=lambda key, default: default)
    args = SimpleNamespace(feature="full", wo=None, same_as=None, zone="app", where="a.py:3", severity=2, kind="spec", what="broken", belongs="app")
    return SimpleNamespace(team=team, args=args, items=items)


def test_unknown_change_dies(unit, capsys):
    cl.published_change.return_value = None
    with pytest.raises(SystemExit):
        cl.cmd_finding(unit.team, unit.args)
    assert "not a published change" in capsys.readouterr().err


def test_work_order_is_refused(unit, capsys):
    unit.args.wo = ["W1"]
    with pytest.raises(SystemExit):
        cl.cmd_finding(unit.team, unit.args)
    assert "not work orders" in capsys.readouterr().err


@pytest.mark.parametrize("field", ["zone", "where", "severity", "kind", "what"])
def test_missing_field_dies(unit, field, capsys):
    setattr(unit.args, field, None)
    with pytest.raises(SystemExit):
        cl.cmd_finding(unit.team, unit.args)
    assert "--" + field in capsys.readouterr().err


def test_unknown_zone_dies_and_files_nothing(unit, capsys):
    unit.args.zone = "nowhere"
    with pytest.raises(SystemExit):
        cl.cmd_finding(unit.team, unit.args)
    assert "unknown zone nowhere" in capsys.readouterr().err
    assert unit.items == []
    unit.team.notify.assert_not_called()


def test_record_and_sequential_ids(unit):
    cl.cmd_finding(unit.team, unit.args)
    cl.cmd_finding(unit.team, unit.args)
    assert unit.items == [
        {"id": "fullchangeid123#1", "time": "now", "by": "Reviewer", "also": [], "feature": "fullchangeid123", "change_id": "fullchangeid123", "commit": "commit123456789", "wos": [], "zone": "app", "where": "a.py:3", "severity": 2, "kind": "spec", "what": "broken", "belongs": "app", "state": "open", "fixed_by": None, "closed": None, "reason": None},
        {"id": "fullchangeid123#2", "time": "now", "by": "Reviewer", "also": [], "feature": "fullchangeid123", "change_id": "fullchangeid123", "commit": "commit123456789", "wos": [], "zone": "app", "where": "a.py:3", "severity": 2, "kind": "spec", "what": "broken", "belongs": "app", "state": "open", "fixed_by": None, "closed": None, "reason": None},
    ]


def test_request_goes_to_zone_coordinator_with_fix_forward(unit):
    unit.args.zone = "orc"
    cl.cmd_finding(unit.team, unit.args)
    recipient, kind, text = unit.team.notify.call_args.args
    assert (recipient, kind) == ("Orchestrator", "REQUEST")
    assert "FIX-FORWARD fullchangeid123#1" in text
    assert "squash orc --fixes fullchangeid123#1" in text


def test_same_as_uses_full_change_id(unit):
    unit.args.same_as = "fullchangeid123#1"
    cl.cmd_finding(unit.team, unit.args)
    cl.agree_finding.assert_called_once_with(unit.team, "fullchangeid123", "fullchangeid123#1", "Reviewer")


def test_security_change_routes_through_fix_forward(unit, monkeypatch):
    route = Mock()
    monkeypatch.setattr(cl, "security_fix_forward", route, raising=False)
    unit.args.kind = "security"
    cl.cmd_finding(unit.team, unit.args)
    assert len(unit.items) == 1
    assert (unit.items[0]["kind"], unit.items[0]["state"]) == ("security", "open")
    route.assert_called_once_with(unit.team,
                                  {"id": "fullchangeid123#1", "time": "now", "by": "Reviewer", "also": [],
                                   "feature": "fullchangeid123", "change_id": "fullchangeid123", "commit": "commit123456789",
                                   "wos": [], "zone": "app", "where": "a.py:3", "severity": 2, "kind": "security",
                                   "what": "broken", "belongs": "app", "state": "open", "fixed_by": None,
                                   "closed": None, "reason": None},
                                  "change fullchangeid123 at commit123456",
                                  "codeteam-land team.toml squash app --fixes fullchangeid123#1")
    unit.team.notify.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
