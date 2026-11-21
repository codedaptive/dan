import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from deck_support import ReadOnlyHerdr  # noqa: E402
from codeteam2.deck import collect  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def collect_team(root, enabled, create_tasks):
    teams = root / "teams"
    teams.mkdir()
    team_root = root / "team-tessa"
    repo = root / "repo-tessa"
    (teams / "tessa.toml").write_text(
        f'product = "tessa"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(team_root))}\n[v2]\nstatus_lists = {str(enabled).lower()}\n'
    )
    home = team_root / "team"
    (home / "v2" / "launch").mkdir(parents=True)
    (home / "v2" / "up").touch()
    (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))
    tasks = root / "tasks"
    tasks.mkdir()
    if create_tasks:
        folder = tasks / "tessa-milestones"
        folder.mkdir()
        (folder / "10.json").write_text('{"id":"10", "subject":"Ship", "status":"pending"}')
        (folder / "2.json").write_text('{"id":"2", "subject":"Plan", "status":"completed"}')
        (folder / ".lock").touch()
    for folder in ("projects", "metrics", "queue"):
        (root / folder).mkdir()
    snapshot = collect.collect(
        teams_dir=teams, now=1_700_000_000, herdr=ReadOnlyHerdr(agents=[], panes=[]), ps_text="",
        queue_dir=root / "queue", metrics_dir=root / "metrics", projects_dir=root / "projects",
        tasks_dir=tasks, state_dir=root / "state",
    )
    assert len(snapshot["teams"]) == 1
    assert snapshot["teams"][0]["state"] != "?", snapshot["teams"][0]
    return snapshot["teams"][0]


@pytest.mark.parametrize(("enabled", "create_tasks", "want"), [
    pytest.param(True, True, [{"id": "2", "subject": "Plan", "status": "completed"},
                              {"id": "10", "subject": "Ship", "status": "pending"}], id="enabled"),
    pytest.param(False, True, None, id="disabled_is_omitted"),
    pytest.param(True, False, None, id="missing_is_omitted"),
])
def test_integration_deck_collect_milestones(tmp_path, enabled, create_tasks, want):
    """want None: the team row has no milestones key."""
    team = collect_team(tmp_path, enabled=enabled, create_tasks=create_tasks)
    assert team.get("milestones") == want
    assert ("milestones" in team) == (want is not None)
