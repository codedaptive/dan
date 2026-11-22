"""Findings route into per-zone fix-forward and backlog docs records."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration group only"
)


@pytest.fixture
def team_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "socket"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_SESSION", "Kong")
    loader = importlib.machinery.SourceFileLoader("cl_finding_batch", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(cl)

    def make_team(v55):
        repo = tmp_path / "repo"
        repo.mkdir()
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            'guard = "Kong"\n[[lanes]]\nname = "app"\npath = "app"\n'
            '[[lanes]]\nname = "A"\npath = "A"\n'
            f'[land]\nv55 = {str(v55).lower()}\nseed_index = false\ninterface = false\n'
            'orchestrator = "Skippy"\nnotify = "true"\n'
        )
        team = cl.Team(manifest)
        team.notify = Mock()
        return cl, team

    return make_team


def _args(feature, severity=3, kind="spec", zone="app"):
    return SimpleNamespace(feature=feature, wo=None, same_as=None, zone=zone,
                           where=f"{zone}/x.py:1", severity=severity, kind=kind,
                           what="finding to fix", belongs=zone)


def _published(team):
    rows = [{"change_id": change, "commit": "0123456789abcdef", "zone": "app",
             "time": "2026-11-22T10:00:00"} for change in ("changeone", "changetwo")]
    (team.dir / "v55-published.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))


def _git(repo, *args):
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip()


def test_severity_three_findings_share_daily_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    first_record = json.loads(paths[0].read_text()) if len(paths) == 1 else None
    cl.cmd_finding(team, _args("changetwo"))

    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changeone#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert first_record["fixes"] == ["changeone#1"]
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1", "changetwo#1"]
    for change in ("changeone", "changetwo"):
        assert [row["id"] for row in json.loads((team.dir / "findings" / f"{change}.json").read_text())] == [f"{change}#1"]


def test_severity_two_finding_sends_separate_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    cl.cmd_finding(team, _args("changetwo", severity=2))

    assert len(team.notify.call_args_list) == 2
    recipient, kind, text = team.notify.call_args_list[1].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changetwo#1")
    assert "squash app --fixes changetwo#1" in text
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    assert len(paths) == 1
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1"]


def _backlog_team(team_factory):
    """A v5.4 team migrated with a backlog on zone A, so Kong may file v54-backlog-A findings."""
    cl, team = team_factory(False)
    _git(team.repo, "init", "-q", "-b", "main")
    _git(team.repo, "config", "user.name", "fixture")
    _git(team.repo, "config", "user.email", "fixture@example.invalid")
    (team.repo / "A").mkdir()
    (team.repo / "A" / "x.py").write_text("# base\n")
    _git(team.repo, "add", "-A")
    _git(team.repo, "commit", "-qm", "base")
    _git(team.repo, "checkout", "-qb", "integration")
    (team.repo / "A" / "x.py").write_text("# backlog\n")
    _git(team.repo, "commit", "-qam", "backlog")
    _git(team.repo, "checkout", "-q", "main")
    cl.cmd_migrate_v54(team, SimpleNamespace())
    team.notify.reset_mock()
    return cl, team


def test_backlog_severity_three_findings_share_daily_order(team_factory):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("A-*.json"))
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))

    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-A", "REQUEST")
    assert text.startswith("FIX-FORWARD v54-backlog-A#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert "land <wo> --fixes" in text
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["v54-backlog-A#1", "v54-backlog-A#2"]


def test_backlog_comment_joins_docs_order(team_factory):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", kind="comment", zone="A"))

    rows = json.loads((team.dir / "findings" / "v54-backlog-A.json").read_text())
    assert [row["id"] for row in rows] == ["v54-backlog-A#1"]
    assert not [call for call in team.notify.call_args_list if call.args[:2] == ("Coord-A", "REQUEST")]
    record = json.loads((team.dir / "fix-forward" / "docs-A.json").read_text())
    assert record["fixes"] == ["v54-backlog-A#1"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
