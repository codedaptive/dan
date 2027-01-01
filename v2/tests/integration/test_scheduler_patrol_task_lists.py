# codechi:test zit
"""Exercise patrol delivery with in-memory task files, panes, mail and time."""
import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from dan.fakes.mailstore import FakeMailStore
from dan.fakes.panes import FakePanes
from dan.model.process import Result
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.patrol_records import work_tree
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.team import patrol_manifest, write_tasks, SAVE_PUSH_OFF

from loop_support import SCREEN_EMPTY, make_runtime




@pytest.fixture
def list_patrol(tmp_path, team_inputs, bind_patrol):
    def build(enabled):
        team = Team(*team_inputs(tmp_path, product="demo", lanes=["core"],
                                 assistants={"Designer-Demo": {"role": "designer"}},
                                 cfg={"status_lists": enabled, "patrol_min": 30}), SAVE_PUSH_OFF)
        team.t = patrol_manifest(team)
        bind_patrol(team)
        clock = team.ports.clock

        def task(name, ident, subject, status, age=0):
            write_tasks(team.ports, [(name, ident, subject, status, age / 3600)])

        return team, task, FakeMailStore(clock), clock.now()

    return build


@pytest.fixture
def tick_team(tmp_path, team_inputs):
    def build(idle):
        manifest, settings, ports = team_inputs(tmp_path, product="fake", lanes=["alpha", "beta", "gamma"],
                                                cfg={"patrol_min": 1, "gather_s": 0})
        team = Team(manifest, settings, replace(ports, files=loop.files, clock=loop.clock), SAVE_PUSH_OFF)
        team.t = patrol_manifest(team)
        sessions = {session.key: session for session in team.sessions()}
        herdr = FakeHerdr({s.agent: "idle" if key in idle else "absent" for key, s in sessions.items()})
        herdr.screen = SCREEN_EMPTY
        state = team.load_state()
        for key, session in sessions.items():
            herdr.births[session.agent] = 1000.0
            state.setdefault(key, {})["identity"] = herdr.agent_identity(session.agent)
        state["_patrol"] = {"at": loop.clock.now() - 1000}
        team.save_state(state)
        return team, sessions, herdr

    return build


def test_integration_tick_delivers_mail_while_patrol_carries_lanes(tmp_path, tick_team):
    team, sessions, herdr = tick_team({"gamma"})
    gamma = sessions["gamma"]
    state = team.load_state()
    for lane, size in (("alpha", 600), ("beta", 1400), ("gamma", 600)):
        transcript = tmp_path / f"{lane}.jsonl"
        loop.write(transcript, "{}\n")
        loop.write(transcript.with_suffix("") / "subagents" / "agent-helper.jsonl", "x" * size)
        state[lane].update(sid=lane, transcript=str(transcript))
    team.save_state(state)
    store = FakeMailStore(loop.clock)
    mail = store.add("general", "sender", "REQUEST", gamma.display, "gamma", "work")
    rt = make_runtime(team, log=lambda line: None, herdr=herdr, store=store)
    rt.read_budget.limit = 1000
    stamp = team.dir / "patrol.json"
    previous = state["_patrol"]["at"]

    rt.tick()
    assert 1000 - rt.read_budget.left <= 2000
    assert store.get(mail)["state"] == "delivered"
    assert not rt.files.exists(stamp)
    assert team.load_state()["_patrol"]["at"] == previous
    for _ in range(5):
        rt.tick()
        assert 1000 - rt.read_budget.left <= 2000
        if rt.files.exists(stamp):
            break
    assert rt.files.exists(stamp)
    assert team.load_state()["_patrol"]["at"] == loop.clock.now()


def test_integration_tick_after_patrol_of_ineligible_tree_delivers_and_keeps_held_mail(tick_team):
    team, sessions, herdr = tick_team({"beta", "gamma"})
    files = team.ports.files
    files.ensure_folder(team.home / "held")
    for key in ("orc", "beta"):
        files.write_text(team.home / "held" / key, "")
    store = FakeMailStore(loop.clock)
    rt = make_runtime(team, log=lambda line: None, herdr=herdr, store=store)
    git = rt.ports.git
    tree = team.t.root / "wo" / "alpha" / "repair"
    base = work_tree(rt.ports, tree, loop.clock.now() - 7200)
    git.create_branch(str(tree), "zone/alpha", base)
    loop.write(team.t.root / "land" / "wo" / "repair.json",
               json.dumps({"wo": "repair", "zone": "alpha", "tree": str(tree), "v55": True}))

    def next_tick():
        loop.clock.sleep(5)
        rt.tick()

    with patch.object(git, "unmatched_commits", wraps=git.unmatched_commits) as history, \
            patch.object(git, "status", wraps=git.status) as status:
        rt.tick()
        history.assert_any_call(str(tree), "zone/alpha", "HEAD")
        lines = json.loads(files.read_text(team.dir / "patrol.json"))["lines"]
        assert any(line.startswith("alpha: STALLED WORK ORDER repair,") for line in lines)
        mail = {key: store.add("general", "sender", "REQUEST", sessions[key].display, key, "work")
                for key in ("beta", "gamma")}
        next_tick()
        assert store.get(mail["gamma"])["state"] == "delivered"
        assert store.get(mail["beta"])["state"] == "queued"
        next_tick()
        assert store.get(mail["beta"])["state"] == "queued"
        files.remove(team.home / "held" / "beta")
        next_tick()
        assert store.get(mail["beta"])["state"] == "delivered"
    assert str(tree) not in [read.args[0] for read in status.call_args_list]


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

    restarted_team = Team(team.manifest, team.settings, team.ports, SAVE_PUSH_OFF)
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
