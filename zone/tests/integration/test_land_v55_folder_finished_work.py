"""Hourly cleanup of finished request folders and v5.4 worktrees."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_folder_finished_work")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.fixture
def team(tmp_path):
    with setup.v55_team(tmp_path, cl, land_extra="idle_hours = 0\n") as team:
        yield team


@pytest.mark.parametrize("state, removed_by", [
    ("committed", "join"), ("uncommitted", None), ("untouched", "abandoned"),
])
def test_finish_ended_folders(team, monkeypatch, capsys, state, removed_by):
    cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False))
    rec = team.wo("w")
    folder = Path(rec["tree"])
    before = setup.git_out(team.repo, "rev-parse", "zone/app")
    if state != "untouched":
        (folder / "app" / "a.txt").write_text("finished work\n")
    expected = before
    env = dict(os.environ, JJ_CONFIG=str(cl.jj_config(team)))
    if state == "uncommitted":
        (folder / "app" / "new.txt").write_text("new work\n")
        at_before = subprocess.run(
            [JJ, "--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", 'change_id ++ " " ++ commit_id'],
            cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.strip()
        files_before = subprocess.run(
            [JJ, "--ignore-working-copy", "file", "list", "-r", "@"],
            cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.splitlines()
    if state == "committed":
        subprocess.run([JJ, "commit", "-m", "finished work"], cwd=folder, env=env,
                       check=True, capture_output=True, text=True)
        expected = subprocess.run([JJ, "log", "--no-graph", "-r", "@-", "-T", "commit_id"],
                                  cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.strip()
        assert expected != before
    team.notify = Mock()
    send = Mock()
    monkeypatch.setattr(cl, "spawn", send)

    cl.finish_ended_folders(team)

    retired = team.dir / "wo" / "w.retired.json"
    if state == "uncommitted":
        assert folder.is_dir()
        assert (folder / "app" / "a.txt").read_text() == "finished work\n"
        assert team.wo_file("w").is_file()
        assert not retired.exists()
        assert f"kept w: uncommitted changes in {folder}" in capsys.readouterr().out.splitlines()
        at_after = subprocess.run(
            [JJ, "--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", 'change_id ++ " " ++ commit_id'],
            cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.strip()
        files_after = subprocess.run(
            [JJ, "--ignore-working-copy", "file", "list", "-r", "@"],
            cwd=folder, env=env, check=True, capture_output=True, text=True).stdout.splitlines()
        assert at_after == at_before
        assert files_after == files_before
    else:
        assert not folder.exists()
        assert not team.wo_file("w").exists()
        assert json.loads(retired.read_text())["removed_by"] == removed_by
    assert setup.git_out(team.repo, "rev-parse", "zone/app") == expected
    team.notify.assert_not_called()
    send.assert_not_called()


sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
g4_sandbox = sets_setup.g4_sandbox


@pytest.mark.parametrize("state", ["open", "published", "published-leftover"])
def test_finish_ended_set_folders(g4_sandbox, state):
    box = g4_sandbox
    box.manifest.write_text(box.manifest.read_text().replace("[land]\n", "[land]\nidle_hours = 0\n"))
    folder = box.cut("abandoned")
    sets_file = box.land_dir / "v55-sets.json"
    saved_sets = json.loads(sets_file.read_text())
    if state != "open":
        for zone in ("app", "lib"):
            box.land("zit", zone)
            _, change, squash = box.land("squash", zone, "-m", zone).stdout.split()
            box.land("approve", change, squash)
        box.land("land-change", "--all")
        box.land("land-verdict", "pass")
        if state == "published-leftover":
            # Put the set entry back: a set that outlived its publish, still decided by the published log.
            sets_file.write_text(json.dumps(saved_sets))
    with patch.dict(os.environ, box.env, clear=True):
        sets_setup.helpers.cl.finish_ended_folders(sets_setup.helpers.cl.Team(box.manifest))
    live = box.land_dir / "wo/abandoned.json"
    retired = box.land_dir / "wo/abandoned.retired.json"
    if state == "open":
        assert folder.is_dir()
        assert live.is_file()
        assert not retired.exists()
    else:
        assert not folder.exists()
        assert not live.exists()
        assert json.loads(retired.read_text())["removed_by"] == "abandoned"


@pytest.mark.parametrize("state", ["landed", "retired", "carried", "landed-dirty"])
def test_remove_finished_v54_trees(team, capsys, state):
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
        status = "landed" if state == "landed-dirty" else state
        rec = team.wo("w")
        rec[status] = "2026-11-22 12:00"
        record.write_text(json.dumps(rec))
        record = record.rename(team.dir / "wo" / f"w.{status}.json")
        if state == "landed-dirty":
            (folder / "app" / "a.txt").write_text("uncommitted work\n")

    cl.remove_finished_v54_trees(team)

    if state == "landed-dirty":
        assert folder.is_dir()
        assert (folder / "app" / "a.txt").read_text() == "uncommitted work\n"
        assert "tree_removed" not in json.loads(record.read_text())
        assert f"kept w: uncommitted changes in {folder}" in capsys.readouterr().out.splitlines()
        return
    assert not folder.exists()
    if state == "carried":
        assert not record.exists()
        record = team.dir / "wo" / "w.retired.json"
        assert json.loads(record.read_text())["retired_reason"] == "carried"
    else:
        assert json.loads(record.read_text())["tree_removed"]
