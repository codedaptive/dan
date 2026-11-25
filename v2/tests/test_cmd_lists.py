from conftest import integration_module

import json
import os
import time

import pytest

from codeteam2.cli.main import main
from codeteam2.team import Team

pytestmark = integration_module


@pytest.mark.parametrize(
    ("settings", "tasks", "args", "expected"),
    [
        pytest.param('status_lists = true\n', [("fixture-alpha", "1", "work", "in_progress", 5)],
                     [], ("LISTS: ", "fixture-alpha#1", "4 h"), id="default-stale"),
        pytest.param('status_lists = true\nlists_stale_h = 6\n',
                     [("fixture-alpha", "1", "work", "in_progress", 5)], [], (), id="custom-threshold"),
        pytest.param('status_lists = true\n', [("fixture-alpha", "1", "work", "in_progress", 0)],
                     [], (), id="fresh"),
        pytest.param('status_lists = true\n', [("fixture-other", "1", "work", "in_progress", 5)],
                     [], (), id="unused-list"),
        pytest.param('', [("fixture-alpha", "1", "work", "in_progress", 5)],
                     [], (), id="status-lists-off"),
        pytest.param('status_lists = true\nlists_milestone_h = 2\n',
                     [("fixture-milestones", "1", "M5: a", "in_progress", 0),
                      ("fixture-alpha", "2", "[M5] b", "pending", 3)],
                     [], ("LISTS: ", "M5", "2 h"), id="custom-milestone-threshold"),
        pytest.param('status_lists = true\n',
                     [("fixture-milestones", "1", "M3: a", "completed", 0),
                      ("fixture-alpha", "2", "[M3] b", "in_progress", 0)],
                     ["--milestones"], ("M3: 0 open, 1 in progress, 1 done, 0 stalled",),
                     id="milestone-summary"),
    ],
)
def test_integration_lists(tmp_path, monkeypatch, capsys, settings, tasks, args, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "fixture"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path))}\n'
        'repo_name = "fixture"\nbase = "main"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n'
        '[[assistants]]\nname = "designer"\nrole = "designer"\ntier = "design"\n'
        f'[v2]\n{settings}'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "."}}}))
    for list_name, task_id, subject, status, age_h in tasks:
        folder = tmp_path / ".claude" / "tasks" / list_name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".lock").touch()
        (folder / ".highwatermark").write_text(task_id)
        task = folder / f"{task_id}.json"
        task.write_text(json.dumps({"id": task_id, "subject": subject, "description": "",
                                    "activeForm": "working", "status": status,
                                    "blocks": [], "blockedBy": []}))
        timestamp = time.time() - age_h * 3600
        os.utime(task, (timestamp, timestamp))

    assert main(["lists", str(manifest), *args]) in (None, 0)
    output = capsys.readouterr().out
    if expected:
        assert any(all(part in line for part in expected) for line in output.splitlines())
    else:
        assert output == ""
