"""Unit contracts for findings output with v5.5 sent-back records: v5.5 off, and the feature filter."""
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_findings_unit")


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


@pytest.mark.parametrize("v55, feature", [
    pytest.param(False, None, id="v55-off"),
    pytest.param(True, "feature", id="feature-filter"),
])
def test_text_excludes_sent_back(team, capsys, v55, feature):
    team.v55 = v55
    finding(team)
    held(team)
    cl.cmd_findings(team, args(feature=feature))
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


def test_v55_feature_json_excludes_sent_back(team, capsys):
    finding(team)
    held(team)
    cl.cmd_findings(team, args(feature="feature", json=True))
    assert json.loads(capsys.readouterr().out) == {"findings": [{"id": "feature#1", "state": "open", "severity": 2, "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"], "where": "old.py:1", "what": "old problem"}], "sent_back": []}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
