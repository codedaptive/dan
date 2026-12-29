# codechi:test zit
import pytest

from dan.fakes.clock import FakeClock
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_codex import APPROVAL, IDLE, LOGIN, TRUST, CodexTerminal, FakeCodexScreen
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from dan.team.team import Team
from loop_support import make_runtime


@pytest.mark.parametrize("seat_key, seat_harness, team_harness, codex", [
    pytest.param("a", "codex", "claude", True, id="lane-codex-overrides"),
    pytest.param("a", "claude", "codex", False, id="lane-claude-overrides"),
    pytest.param("helper", "codex", "claude", True, id="assistant-codex-overrides"),
    pytest.param("helper", "claude", "codex", False, id="assistant-claude-overrides"),
    pytest.param("a", None, "codex", True, id="team-codex"),
    pytest.param("a", None, "claude", False, id="team-claude"),
    pytest.param("a", None, None, False, id="default-claude"),
])
def test_screen_for_seat(tmp_path, team_inputs, seat_key, seat_harness, team_harness, codex):
    from dan.scheduler.screen_for_seat import screen_for_seat

    team = Team(*team_inputs(tmp_path, lanes=["a"], assistants={"helper": {}}, env={"HOME": str(tmp_path)}))
    seat = team.session(seat_key)
    if team_harness is not None:
        team.data.manifest["harness"] = team_harness
    if seat_harness is not None:
        rows = team.data.manifest["lanes" if seat_key == "a" else "assistants"]
        next(row for row in rows if row["name"] == seat.key)["harness"] = seat_harness
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({}))

    screen, reader = screen_for_seat(rt, seat)

    assert screen is (FakeCodexScreen if codex else rt.ports.screen)
    assert reader is (FakeCodexScreen if codex else None)


@pytest.mark.parametrize("harness, expected", [
    pytest.param("codex", "unknown screen", id="codex-holds"),
    pytest.param("claude", None, id="claude-unchanged"),
])
def test_screen_hold_unknown(tmp_path, team_inputs, harness, expected):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    team.data.manifest["harness"] = harness
    seat = team.session("a")
    terminals = CodexTerminal("a screen the reader does not recognise")
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({seat.agent: "idle"}), terminals=terminals)
    address = put_seat(rt, seat, "a")
    terminals.report(address, "idle", app=harness)

    assert rt.screen_hold(seat, team.load_state()) == expected
    assert terminals.sent == []


@pytest.mark.parametrize("text", [
    pytest.param("a screen the reader does not recognise", id="unknown"),
    pytest.param(LOGIN, id="login"),
])
def test_deliver_holds_unknown_codex_screen(tmp_path, team_inputs, text):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    team.data.manifest["harness"] = "codex"
    seat = team.session("a")
    terminals = CodexTerminal(text)
    store = FakeStore()
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({seat.agent: "idle"}),
                      store=store, terminals=terminals)
    address = put_seat(rt, seat, "a")
    terminals.report(address, "idle", app="codex")
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "first message")
    st = team.load_state()

    rt.deliver(seat, [mid], st)

    assert store.get(mid)["state"] == "queued"
    assert terminals.sent == []


def test_deliver_trust_prompt_fault_once_per_episode(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    team.data.manifest["harness"] = "codex"
    seat = team.session("a")
    terminals = CodexTerminal(TRUST)
    store = FakeStore()
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=FakeHerdr({seat.agent: "idle"}),
                      store=store, terminals=terminals)
    address = put_seat(rt, seat, "a")
    terminals.report(address, "idle", app="codex")
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "first message")
    st = team.load_state()

    rt.deliver(seat, [mid], st)
    rt.deliver(seat, [mid], st)
    assert len([line for line in logs if "codex-trust-prompt" in line]) == 1
    assert store.get(mid)["state"] == "queued"
    assert terminals.sent == []

    terminals.text = IDLE
    rt.screen_hold(seat, st)
    terminals.text = TRUST
    rt.deliver(seat, [mid], st)
    rt.deliver(seat, [mid], st)
    assert len([line for line in logs if "codex-trust-prompt" in line]) == 2
    assert store.get(mid)["state"] == "queued"
    assert terminals.sent == []


@pytest.mark.parametrize("select_no, confirmed", [
    pytest.param(False, False, id="still-selected-yes"),
    pytest.param(True, True, id="selected-no"),
])
def test_deliver_timed_approval_no(tmp_path, team_inputs, select_no, confirmed):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    team.data.manifest["harness"] = "codex"
    seat = team.session("a")
    terminals = CodexTerminal(APPROVAL, select_no=select_no)
    store = FakeStore()
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({seat.agent: "idle"}),
                      store=store, terminals=terminals, clock=FakeClock(1_800_000_000))
    address = put_seat(rt, seat, "a")
    terminals.report(address, "idle", app="codex")
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "first message")
    st = team.load_state()

    rt.deliver(seat, [mid], st)
    rt.clock.sleep(121)
    rt.deliver(seat, [mid], st)

    assert store.get(mid)["state"] == "queued"
    assert terminals.sent == (["3", "enter"] if confirmed else ["3"])
    assert bool(store.pending("orc")) is confirmed
