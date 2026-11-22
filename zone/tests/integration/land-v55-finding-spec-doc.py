"""Spec and rule documents get individual fix-forward requests."""
import importlib.machinery
import importlib.util
import json
import os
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
    loader = importlib.machinery.SourceFileLoader("cl_finding_spec_doc", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(cl)

    def make_team(v55):
        repo = tmp_path / "repo"
        repo.mkdir()
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            'guard = "Kong"\n[[lanes]]\nname = "app"\npath = "app"\n'
            f'[land]\nv55 = {str(v55).lower()}\nseed_index = false\ninterface = false\n'
            'orchestrator = "Skippy"\nnotify = "true"\n'
        )
        team = cl.Team(manifest)
        team.notify = Mock()
        return cl, team

    return make_team


def _args(feature, where):
    return SimpleNamespace(feature=feature, wo=None, same_as=None, zone="app", where=where,
                           severity=3, kind="spec", what="finding to fix", belongs="app")


def _published(team):
    row = {"change_id": "changeone", "commit": "0123456789abcdef", "zone": "app",
           "time": "2026-11-22T10:00:00"}
    (team.dir / "v55-published.jsonl").write_text(json.dumps(row) + "\n")


@pytest.mark.parametrize("where", ["docs/design/x.md:1", "rules/x.md:1"])
def test_spec_doc_finding_sends_separate_order(team_factory, where):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone", where))
    assert team.notify.call_count == 1
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changeone#1")
    assert "squash app --fixes changeone#1" in text
    assert not list((team.dir / "fix-forward").glob("app-*.json"))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
