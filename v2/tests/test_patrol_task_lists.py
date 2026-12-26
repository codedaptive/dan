# codechi:test rit
"""Exercise patrol delivery with in-memory task files, panes, mail and time."""
import pytest
from dan.fakes.mailstore import FakeMailStore
from dan.fakes.panes import FakePanes
from dan.model.process import Result
from dan.team.team import Team
from dan.testing.team import patrol_manifest, write_tasks

from loop_support import make_runtime




@pytest.fixture
def list_patrol(tmp_path, team_inputs, bind_patrol):
    def build(enabled):
        team = Team(*team_inputs(tmp_path, product="demo", lanes=["core"],
                                 assistants={"Designer-Demo": {"role": "designer"}},
                                 cfg={"status_lists": enabled, "patrol_min": 30}))
        team.t = patrol_manifest(team)
        bind_patrol(team)
        clock = team.ports.clock

        def task(name, ident, subject, status, age=0):
            write_tasks(team.ports, [(name, ident, subject, status, age / 3600)])

        return team, task, FakeMailStore(clock), clock.now()

    return build


def test_integration_patrol_persists_start_before_findings_and_restart(list_patrol):
    team, _, store, _ = list_patrol(True)
    rt = make_runtime(team, log=lambda line: None, store=store)
    rt.files.ensure_folder(team.t.root / "land" / "wo")
    observed = []

    def ps(request):
        observed.append(team.load_state().get("_patrol", {}).get("at"))
        return 0, Result(0)

    rt.ports.proc.programs["ps"] = ps
    rt.patrol({"core": "working"}, team.load_state(), 1_800_000_000)

    restarted_team = Team(team.manifest, team.settings, team.ports)
    restarted_team.t = patrol_manifest(restarted_team)
    restarted = make_runtime(restarted_team, log=lambda line: None, store=store)
    restarted.patrol({"core": "working"}, restarted_team.load_state(), 1_800_000_005)

    assert observed == [1_800_000_000]


@pytest.mark.parametrize(("enabled", "subject", "expected"), [
    pytest.param(True, "[M3] work", True, id="stale-task-rides"),
    pytest.param(True, "[M3] IDLE WITH WORK", True, id="wake-words-still-ride"),
    pytest.param(True, "[M3] DEAD LEAD", True, id="dead-lead-words-still-ride"),
    pytest.param(False, "[M3] work", False, id="lists-disabled"),
])
def test_integration_patrol_task_list_exceptions(list_patrol, enabled, subject, expected):
    team, task, store, now = list_patrol(enabled)
    task("demo-core", "7", subject, "in_progress", age=5 * 3600)
    herdr = FakePanes(team.ports.clock)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
    rt.patrol({"core": "working"}, {}, now)

    assert not [line for line in logs if line.startswith("patrol skipped:")]
    assert herdr.prompts == [] and herdr.runs == [] and herdr.keys == [] and herdr.notifications == []
    rows = store.pending(target="orc")
    lines = [row for row in rows if "LISTS: " in row["body"]]
    assert not [row for row in lines if not row["ride"]]
    if expected:
        assert any(row["ride"] and "demo-core#7" in row["body"] for row in lines)
    else:
        assert lines == []
        assert store.pending(target="Designer-Demo") == []


def test_integration_patrol_task_list_rides_once_until_cleared(list_patrol):
    team, task, store, now = list_patrol(True)
    task("demo-core", "7", "[M3] work", "in_progress", age=5 * 3600)
    rt = make_runtime(team, log=lambda line: None, herdr=FakePanes(team.ports.clock), store=store)
    state = {}
    status = {"core": "working"}

    rt.patrol(status, state, now)
    first = [row for row in store.pending(target="orc") if "LISTS: " in row["body"]]
    rt.patrol(status, state, now + 31 * 60)
    second = [row for row in store.pending(target="orc") if "LISTS: " in row["body"]]
    task("demo-core", "7", "[M3] work", "in_progress")
    rt.patrol(status, state, now + 62 * 60)
    fresh = [row for row in store.pending(target="orc") if "LISTS: " in row["body"]]
    task("demo-core", "7", "[M3] work", "in_progress", age=5 * 3600)
    rt.patrol(status, state, now + 93 * 60)
    stale_again = [row for row in store.pending(target="orc") if "LISTS: " in row["body"]]

    assert len(first) == 1 and first[0]["ride"] and "demo-core#7" in first[0]["body"]
    assert [row["id"] for row in second] == [first[0]["id"]]
    assert [row["id"] for row in fresh] == [first[0]["id"]]
    assert len(stale_again) == 2 and stale_again[-1]["ride"]
    assert stale_again[0]["id"] == first[0]["id"]
    assert "demo-core#7" in stale_again[-1]["body"]


def test_integration_patrol_task_list_designer_summary_changes_only(list_patrol):
    team, task, store, now = list_patrol(True)
    task("demo-milestones", "1", "M3: a", "completed")
    task("demo-core", "2", "[M3] b", "in_progress")
    herdr = FakePanes(team.ports.clock)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
    state = {}
    status = {"core": "working"}

    rt.patrol(status, state, now)
    first = store.pending(target="Designer-Demo")
    rt.patrol(status, state, now + 31 * 60)
    second = store.pending(target="Designer-Demo")
    task("demo-core", "2", "[M3] b", "completed")
    rt.patrol(status, state, now + 62 * 60)
    third = store.pending(target="Designer-Demo")

    assert not [line for line in logs if line.startswith("patrol skipped:")]
    assert herdr.prompts == [] and herdr.runs == [] and herdr.keys == [] and herdr.notifications == []
    assert len(first) == 1 and first[0]["ride"]
    assert "M3: 0 open, 1 in progress, 1 done, 0 stalled" in first[0]["body"]
    assert [row["id"] for row in second] == [row["id"] for row in first]
    assert len(third) == 2 and third[-1]["ride"]
    assert "M3: 0 open, 0 in progress, 2 done, 0 stalled" in third[-1]["body"]
