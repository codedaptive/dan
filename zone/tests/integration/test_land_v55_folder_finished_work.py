"""Hourly cleanup of finished request folders and v5.4 worktrees."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_folder_finished_work")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.fixture
def team(tmp_path, monkeypatch):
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
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "config", "user.name", "Fixture")
    setup.git_out(repo, "config", "user.email", "fixture@local")
    setup.git_out(repo, "config", "commit.gpgSign", "false")
    (repo / "app").mkdir()
    (repo / "app" / "a.txt").write_text("seed\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "seed")
    setup.git_out(repo, "branch", "integration")
    setup.git_out(repo, "branch", "landing")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\nidle_hours = 0\n'
                        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n')
    return cl.Team(manifest)


@pytest.mark.parametrize("state, removed_by", [("committed", "join"), ("uncommitted", "abandoned")])
def test_finish_ended_folders(team, monkeypatch, state, removed_by):
    cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False))
    rec = team.wo("w")
    folder = Path(rec["tree"])
    before = setup.git_out(team.repo, "rev-parse", "zone/app")
    (folder / "app" / "a.txt").write_text("finished work\n")
    expected = before
    if state == "committed":
        env = dict(os.environ, JJ_CONFIG=str(cl.jj_config(team)))
        subprocess.run([JJ, "commit", "-m", "finished work"], cwd=folder, env=env,
                       check=True, capture_output=True, text=True)
        expected = subprocess.run([JJ, "log", "--no-graph", "-r", "@-", "-T", "commit_id"],
                                  cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.strip()
        assert expected != before
    team.notify = Mock()
    send = Mock()
    monkeypatch.setattr(cl, "spawn", send)

    cl.finish_ended_folders(team)

    assert not folder.exists()
    assert not team.wo_file("w").exists()
    retired = json.loads((team.dir / "wo" / "w.retired.json").read_text())
    assert retired["removed_by"] == removed_by
    assert setup.git_out(team.repo, "rev-parse", "zone/app") == expected
    team.notify.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize("state", ["landed", "retired", "carried"])
def test_remove_finished_v54_trees(team, state):
    folder = cl.wo_cut_git(team, "app", "w")
    record = team.wo_file("w")
    if state == "carried":
        (folder / "app" / "a.txt").write_text("carried work\n")
        setup.git_out(folder, "add", "app/a.txt")
        setup.git_out(folder, "commit", "-qm", "carried work")
        tip = setup.git_out(folder, "rev-parse", "HEAD")
        assert tip != team.wo("w")["base"]
        setup.git_out(team.repo, "update-ref", "refs/heads/landing", tip)
    else:
        rec = team.wo("w")
        rec[state] = "2026-11-22 12:00"
        record.write_text(json.dumps(rec))
        record = record.rename(team.dir / "wo" / f"w.{state}.json")

    cl.remove_finished_v54_trees(team)

    assert not folder.exists()
    if state == "carried":
        assert not record.exists()
        record = team.dir / "wo" / "w.retired.json"
        assert json.loads(record.read_text())["retired_reason"] == "carried"
    else:
        assert json.loads(record.read_text())["tree_removed"]
