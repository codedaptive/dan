import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codeteam2 import scheduler
from conftest import integration_module
from test_v2 import FakeHerdr, FakeStore, FakeTeam
pytestmark = integration_module


@pytest.fixture
def tick_lane(tmp_path, monkeypatch):
    team, herdr = FakeTeam(tmp_path, ["a"]), FakeHerdr({})
    runtime = scheduler.Runtime(team, log=lambda *_: None, herdr=herdr, store=FakeStore())
    c = SimpleNamespace(team=team, herdr=herdr, runtime=runtime, cleans=[], actions=[],
                        observation={"a": ("idle", None, 1)}, stopped=True)
    monkeypatch.setattr(scheduler, "plan", lambda *a, **k: c.actions)
    monkeypatch.setattr(scheduler, "clean_idle_lane", lambda t, s, log: c.cleans.append((t, s)), raising=False)
    monkeypatch.setattr(scheduler, "check_agents", lambda *a, **k: None)
    monkeypatch.setattr(runtime, "workspace", lambda: "w1")
    monkeypatch.setattr(runtime, "observe", lambda _: c.observation)
    monkeypatch.setattr(runtime, "_waits", lambda: False)
    def stop(s, st, reason):
        if c.stopped:
            st.setdefault(s.key, {})["stop_reason"] = reason
        return c.stopped
    monkeypatch.setattr(runtime, "stop", stop)
    for name in ("ingest_v1_inboxes", "refresh_idle", "patrol", "disk_watch", "backup", "show_in_herdr"):
        monkeypatch.setattr(runtime, name, lambda *a, **k: None)
    return c


def test_idle_clean_tick_once_after_exit(tick_lane):
    c = tick_lane
    c.actions = [("stop", "a", "idle")]
    c.runtime.tick()
    assert c.cleans == [] and c.team.state["a"].get("clean_on_exit") is True
    c.actions, c.observation = [], {"a": ("absent", None, 2)}
    c.runtime.tick()
    assert c.cleans == [(c.team, c.team.sessions()[0])]
    assert c.team.state["a"]["clean_on_exit"] is None
    c.runtime.tick()
    assert c.cleans == [(c.team, c.team.sessions()[0])]


def test_idle_clean_tick_cancelled_exit_clears_mark(tick_lane, monkeypatch):
    c = tick_lane
    c.team.state["a"] = {"stop_reason": "idle", "clean_on_exit": True}
    keys = []
    monkeypatch.setattr(c.herdr, "agent_read", lambda *a, **k: "Background work is running\nExit and stop tasks", raising=False)
    monkeypatch.setattr(c.herdr, "agent_send_keys", lambda agent, key: keys.append(key), raising=False)
    c.runtime.confirm_exit(c.team.sessions()[0], c.team.state)
    assert keys == ["esc"]
    assert c.team.state["a"]["clean_on_exit"] is None
    c.observation = {"a": ("absent", None, 2)}
    c.runtime.tick()
    assert c.cleans == []


@pytest.mark.parametrize("reason,kind,stopped", [("swap", "lane", True), ("asked", "lane", True),
                                                 ("sleep", "lane", True), ("idle", "lane", False),
                                                 ("idle", "staff", True)])
def test_idle_clean_tick_other_stops_do_not_mark(tick_lane, reason, kind, stopped):
    c = tick_lane
    c.team.sessions()[0].kind, c.stopped, c.actions = kind, stopped, [("stop", "a", reason)]
    c.runtime.tick()
    assert not c.team.state["a"].get("clean_on_exit")


def test_idle_clean_tick_missing_lane_cleaned_before_plan(tick_lane, monkeypatch):
    c = tick_lane
    c.team.state["a"], c.observation = {"clean_on_exit": True}, {}
    seen = []
    monkeypatch.setattr(scheduler, "plan", lambda *a, **k: seen.append((list(c.cleans), c.team.state["a"]["clean_on_exit"])) or [])
    c.runtime.tick()
    assert seen == [([(c.team, c.team.sessions()[0])], None)]
