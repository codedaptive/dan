"""Unit contracts for findings output with v5.5 sent-back records."""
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
loader = importlib.machinery.SourceFileLoader("cl_v55_findings", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    return SimpleNamespace(v55=True, dir=tmp_path)


def args(feature=None, open=False, zone=None, json=False):
    return SimpleNamespace(feature=feature, open=open, zone=zone, json=json)


def write(team, folder, name, data):
    path = team.dir / folder / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data))


def finding(team):
    write(team, "findings", "feature", [{"id": "feature#1", "state": "open", "severity": 2,
          "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"],
          "where": "old.py:1", "what": "old problem"}])


def held(team, change="alpha", zone="app", what="new problem"):
    write(team, "sent-back", change, {"change_id": change, "commit_id": "1234567890abcdef",
          "zone": zone, "findings": [{"where": "new.py:2", "severity": 1, "what": what}],
          "time": "2026-11-14T10:00:00-06:00", "previous_approval": None})


def approve(team, change, time):
    write(team, "approvals", change, {"change_id": change, "commit_id": "newcommit", "approved": time,
          "how": "review", "previous": None})


def test_v55_off_text_is_unchanged_with_sent_back(team, capsys):
    team.v55 = False
    finding(team)
    held(team)
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"


def test_v55_off_json_is_unchanged_with_sent_back(team, capsys):
    team.v55 = False
    finding(team)
    held(team)
    cl.cmd_findings(team, args(json=True))
    assert capsys.readouterr().out == ('[\n {\n  "id": "feature#1",\n  "state": "open",\n  "severity": 2,\n'
        '  "kind": "bug",\n  "zone": "app",\n  "wos": [\n   "wo1"\n  ],\n'
        '  "by": "reviewer",\n  "also": [\n   "peer"\n  ],\n  "where": "old.py:1",\n'
        '  "what": "old problem"\n }\n]\n')


def test_v55_off_empty_text_ignores_sent_back(team, capsys):
    team.v55 = False
    held(team)
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "no findings\n"


def test_v55_text_appends_held_after_v54_lines(team, capsys):
    finding(team)
    held(team)
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == ("feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"
        "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: new problem\n")


def test_v55_text_held_alone_does_not_say_no_findings(team, capsys):
    held(team)
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: new problem\n"


def test_v55_text_empty_says_no_findings(team, capsys):
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "no findings\n"


def test_v55_text_truncates_held_what_at_100(team, capsys):
    held(team, what="0123456789" * 11)
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == ("sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: "
        "0123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789\n")


def test_v55_json_contains_both_lists(team, capsys):
    finding(team)
    held(team)
    cl.cmd_findings(team, args(json=True))
    output = json.loads(capsys.readouterr().out)
    assert isinstance(output, dict)
    assert set(output) == {"findings", "sent_back"}
    assert output == {"findings": [{"id": "feature#1", "state": "open", "severity": 2, "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"], "where": "old.py:1", "what": "old problem"}],
        "sent_back": [{"change_id": "alpha", "commit_id": "1234567890abcdef", "zone": "app", "where": "new.py:2", "severity": 1, "what": "new problem", "time": "2026-11-14T10:00:00-06:00"}]}


def test_v55_zone_filters_both_lists(team, capsys):
    finding(team)
    write(team, "findings", "other", [{"id": "other#1", "state": "open", "severity": 3, "kind": "bug", "zone": "other", "wos": [], "by": "r", "also": [], "where": "other.py:1", "what": "other"}])
    held(team)
    held(team, "zeta", "other")
    cl.cmd_findings(team, args(zone="app", json=True))
    assert json.loads(capsys.readouterr().out) == {"findings": [{"id": "feature#1", "state": "open", "severity": 2, "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"], "where": "old.py:1", "what": "old problem"}],
        "sent_back": [{"change_id": "alpha", "commit_id": "1234567890abcdef", "zone": "app", "where": "new.py:2", "severity": 1, "what": "new problem", "time": "2026-11-14T10:00:00-06:00"}]}


def test_v55_open_filters_v54_but_keeps_held(team, capsys):
    write(team, "findings", "feature", [{"id": "feature#1", "state": "closed", "severity": 2, "kind": "bug", "zone": "app", "wos": [], "by": "r", "also": [], "where": "old.py:1", "what": "old"}])
    held(team)
    cl.cmd_findings(team, args(open=True, json=True))
    assert json.loads(capsys.readouterr().out) == {"findings": [], "sent_back": [{"change_id": "alpha", "commit_id": "1234567890abcdef", "zone": "app", "where": "new.py:2", "severity": 1, "what": "new problem", "time": "2026-11-14T10:00:00-06:00"}]}


def test_v55_feature_json_excludes_sent_back(team, capsys):
    finding(team)
    held(team)
    cl.cmd_findings(team, args(feature="feature", json=True))
    assert json.loads(capsys.readouterr().out) == {"findings": [{"id": "feature#1", "state": "open", "severity": 2, "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"], "where": "old.py:1", "what": "old problem"}], "sent_back": []}


def test_v55_feature_text_excludes_sent_back(team, capsys):
    finding(team)
    held(team)
    cl.cmd_findings(team, args(feature="feature"))
    assert capsys.readouterr().out == "feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"


@pytest.mark.parametrize("as_json", [False, True], ids=["text", "json"])
def test_v55_approved_since_absent_earlier_approval_kept(team, capsys, as_json):
    held(team)
    approve(team, "alpha", "2026-11-14T16:00:00+00:00")
    held(team, "zeta", "other")
    approve(team, "zeta", "2026-11-14T09:00:00-06:00")
    cl.cmd_findings(team, args(json=as_json))
    out = capsys.readouterr().out
    if as_json:
        assert json.loads(out) == {"findings": [], "sent_back": [{"change_id": "zeta", "commit_id": "1234567890abcdef", "zone": "other", "where": "new.py:2", "severity": 1, "what": "new problem", "time": "2026-11-14T10:00:00-06:00"}]}
    else:
        assert out == "sent-back zeta at 1234567890ab  sev 1  zone other  new.py:2: new problem\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
