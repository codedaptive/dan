import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_module
pytestmark = integration_module


@pytest.fixture
def lane(tmp_path, monkeypatch):
    from codeteam2.clean_idle_lane import clean_idle_lane
    queue = tmp_path / "queue"
    queue.mkdir()
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(queue))
    tree = tmp_path / "workcrews" / "alpha" / "repo-main-alpha"
    tree.mkdir(parents=True)
    (tree / ".git").write_text("gitdir: elsewhere\n")
    t = SimpleNamespace(m={}, repo_name="repo", target="main", lane_dir=lambda key: tmp_path / "workcrews" / key)
    team = SimpleNamespace(t=t, team_json=lambda: {"lanes": {"alpha": {"path": "."}}})
    session = SimpleNamespace(key="alpha", kind="lane", display="Coord-alpha")
    starts, logs = [], []
    monkeypatch.setattr("codeteam2.clean_idle_lane.start_zone_clean", lambda path, home: starts.append((path, home)) or True)
    return SimpleNamespace(clean=clean_idle_lane, team=team, session=session, tree=tree, queue=queue, starts=starts, logs=logs)


def test_clean_idle_lane_git_tree_and_log(lane):
    from codeteam2.team import CT_HOME
    lane.clean(lane.team, lane.session, lane.logs.append)
    assert lane.starts == [(lane.tree, CT_HOME)]
    assert len(lane.logs) == 1 and str(lane.tree) in lane.logs[0]


@pytest.mark.parametrize("case", ["non_git", "staff", "running"])
def test_clean_idle_lane_skipped(lane, case):
    if case == "non_git":
        (lane.tree / ".git").unlink()
    elif case == "staff":
        lane.session.kind = "staff"
    else:
        (lane.queue / "job.json").write_text(json.dumps({"state": "running", "class": "dev", "worktree": str(lane.tree / "nested")}))
    lane.clean(lane.team, lane.session, lane.logs.append)
    assert lane.starts == []


def test_clean_idle_lane_queued_job_does_not_stop_clean(lane):
    (lane.queue / "job.json").write_text(json.dumps({"state": "queued", "class": "dev", "worktree": str(lane.tree)}))
    lane.clean(lane.team, lane.session, lane.logs.append)
    assert [path for path, _ in lane.starts] == [lane.tree]


def test_clean_idle_lane_v55_zone_folder(lane):
    from codeteam2.team import CT_HOME
    lane.team.t.m = {"land": {"enabled": True}}
    lane.clean(lane.team, lane.session, lane.logs.append)
    assert lane.starts == [(lane.tree.parent, CT_HOME)]
    assert len(lane.logs) == 1 and str(lane.tree.parent) in lane.logs[0]


def test_clean_idle_lane_exception_logged(lane):
    def fail():
        raise ValueError("broken team record")
    lane.team.team_json = fail
    lane.clean(lane.team, lane.session, lane.logs.append)
    assert lane.starts == [] and any("broken team record" in line for line in lane.logs)
