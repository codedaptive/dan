"""Setup shared by the land-v55-finding-* tests."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def team_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "socket"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_SESSION", "Kong")
    loader = importlib.machinery.SourceFileLoader("cl_finding", str(ROOT / "bin/codeteam-land"))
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


@pytest.fixture
def route_team(team_factory, tmp_path, monkeypatch):
    cl, team = team_factory(True)
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "config"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("CODETEAM_SESSION", "Nagatha")
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "Fixture"),
                 ("config", "user.email", "fixture@local"), ("config", "commit.gpgSign", "false")):
        _git(team.repo, *args)
    (team.repo / "app").mkdir()
    (team.repo / "app" / "x.py").write_text("# base\n")
    for args in (("add", "."), ("commit", "-qm", "seed"), ("branch", "integration"), ("branch", "landing")):
        _git(team.repo, *args)
    team.manifest.write_text(
        f'repo = {json.dumps(str(team.repo))}\nworktree_root = {json.dumps(str(team.root))}\n'
        '[land]\nv55 = true\nseed_index = false\nroot_files = []\nguard = "Kong"\n'
        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n'
    )
    team = cl.Team(team.manifest)
    team.notify = Mock()
    _published(team)
    return cl, team


def _args(feature, severity=3, kind="spec", zone="app", where=None):
    return SimpleNamespace(feature=feature, wo=None, same_as=None, zone=zone,
                           where=where if where is not None else f"{zone}/x.py:1", severity=severity, kind=kind,
                           what="finding to fix", belongs=zone)


def _published(team):
    rows = [{"change_id": change, "commit": "0123456789abcdef", "zone": "app",
             "time": "2026-11-22T10:00:00"} for change in ("changeone", "changetwo")]
    (team.dir / "v55-published.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))


def _git(repo, *args):
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def _backlog_team(team_factory):
    """A v5.4 team migrated with a backlog on zone A, so Kong may file v54-backlog-A findings."""
    cl, team = team_factory(False)
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "fixture"), ("config", "user.email", "f@x.invalid")):
        _git(team.repo, *args)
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
