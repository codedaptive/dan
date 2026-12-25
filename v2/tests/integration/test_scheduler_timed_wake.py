# codechi:test zit
import pytest
from types import SimpleNamespace

from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import FakeHerdr, FakeStore, FakeTeam, Team, make_inputs, make_runtime

T0 = 2_000_000_000.0
EXPECTED = {
    "sender": "codeteam",
    "kind": "REQUEST",
    "target": "Director",
    "channel": "Director",
    "body": "Timed check (every 30 min): do your full check.",
}


def timed_rows(store):
    return [row for row in store.rows.values() if row["body"].startswith("Timed check")]


@pytest.fixture
def timed_wake_case(tmp_path, monkeypatch):
    now = [T0]
    monkeypatch.setattr(loop.clock, "now", lambda: now[0])
    monkeypatch.setattr(loop.clock, "monotonic", lambda: now[0])

    def build(assistants, external=False, absent=False):
        if external:
            team = Team(*make_inputs(tmp_path, assistants=assistants))
        else:
            team = FakeTeam(tmp_path, ["Director"])
            team.data = SimpleNamespace(root=team.dir, manifest={}, assistants=assistants)
        team.gather_s, team.warm_s = 10**10, 0
        herdr = FakeHerdr({})
        store = FakeStore()
        rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store)
        if not external and not absent:
            rt.terminals.report(put_seat(rt, team.session("Director"), "Director"), "idle")
        return SimpleNamespace(clock=now, team=team, store=store, herdr=herdr, rt=rt)

    return build


@pytest.mark.parametrize("case", [
    pytest.param("period", id="one-per-period"),
    pytest.param("restart", id="restart-keeps-period"),
    pytest.param("waiting", id="never-two-waiting"),
    pytest.param("halted", id="halted-method"),
    pytest.param("down", id="down-file"),
    pytest.param("held", id="held-seat"),
    pytest.param("unset", id="no-period"),
    pytest.param("external", id="external-not-woken"),
    pytest.param("start", id="start-carries-wake"),
    pytest.param("deliver", id="deliver-sends-due-wake"),
])
def test_runtime_tick_timed_wake(timed_wake_case, case):
    assistants = {"Director": {"name": "Director", "timed_wake_min": 30}}
    if case == "unset":
        assistants = {"Director": {"name": "Director"}}
    if case == "external":
        assistants = {"Backporter": {"external": True, "timed_wake_min": 30}}
    scenario = timed_wake_case(assistants, external=case == "external", absent=case == "start")
    clock, team, store, rt = scenario.clock, scenario.team, scenario.store, scenario.rt

    if case == "deliver":
        team.gather_s = 0
        team.load_state()["Director"]["first_turn_seen"] = True
    if case == "halted":
        team.halted = lambda: True
    if case == "down":
        loop.write(team.dir / "down", "")
    if case == "held":
        team.holds = {"Director"}

    rt.tick()
    assert len(timed_rows(store)) == 0
    clock[0] = T0 + 30 * 60
    rt.tick()
    if case == "period":
        assert len(timed_rows(store)) == 1
        assert {key: timed_rows(store)[0][key] for key in EXPECTED} == EXPECTED
        store.mark(timed_rows(store)[0]["id"], "delivered")
        clock[0] = T0 + 45 * 60
        rt.tick()
        assert len(timed_rows(store)) == 1
        clock[0] = T0 + 60 * 60
        rt.tick()
        assert len(timed_rows(store)) == 2
        return
    if case == "restart":
        assert len(timed_rows(store)) == 1
        store.mark(timed_rows(store)[0]["id"], "delivered")
        fresh = make_runtime(team, log=lambda *_: None, herdr=scenario.herdr, store=store,
                             terminals=rt.terminals)
        clock[0] = T0 + 40 * 60
        fresh.tick()
        assert len(timed_rows(store)) == 1
        clock[0] = T0 + 60 * 60
        fresh.tick()
        assert len(timed_rows(store)) == 2
        return
    if case == "deliver":
        assert len(timed_rows(store)) == 1
        first_id = timed_rows(store)[0]["id"]
        assert store.get(first_id)["state"] == "queued"
        clock[0] = T0 + 3600
        rt.tick()
        assert store.get(first_id)["state"] == "delivered"
        assert any(f"#{first_id} REQUEST" in text for _, text in scenario.herdr.prompts)
        assert len(timed_rows(store)) == 1
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 3600
        return
    if case == "start":
        assert len(timed_rows(store)) == 1
        first_id = timed_rows(store)[0]["id"]
        clock[0] = T0 + 3600
        rt.tick()
        assert team.launched[0] == "Director"
        assert f"#{first_id} REQUEST" in team.launched[1]
        assert "Timed check (every 30 min): do your full check." in team.launched[1]
        assert len(timed_rows(store)) == 1
        assert team.load_state()["Director"]["timed_wake_at"] == T0 + 3600
        assert team.load_state()["Director"]["timed_wake_mid"] == first_id
        return
    if case == "waiting":
        assert len(timed_rows(store)) == 1
        for minutes in (60, 90):
            clock[0] = T0 + minutes * 60
            rt.tick()
            assert len(timed_rows(store)) == 1
        return
    assert len(timed_rows(store)) == 0
    clock[0] = T0 + 60 * 60
    rt.tick()
    assert len(timed_rows(store)) == 0
    if case == "external":
        assert "fixture-backporter" not in [term.name for term in rt.terminals.list()]
        assert not any("fixture-backporter" in str(event) for event in scenario.herdr.prompts)
