"""Hourly cleanup of finished v5.4 worktrees."""
import importlib
import json
import os

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_folder_finished_work")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="zone integration only")


@pytest.fixture
def team(tmp_path):
    with setup.v55_team(tmp_path, cl, land_extra="idle_hours = 0\n") as team:
        yield team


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
