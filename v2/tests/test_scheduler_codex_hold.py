# codechi:test zit
import json
from unittest.mock import Mock

import pytest

from dan.fakes.clock import FakeClock
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_codex import APPROVAL, IDLE, LOGIN, TRUST, CodexTerminal, FakeCodexScreen
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from dan.team.team import Team
from loop_support import make_runtime, starts_turns


@pytest.mark.parametrize("seat_key, seat_harness, team_harness, codex", [
    pytest.param("a", "codex", "claude", True, id="lane-codex-overrides"),
    pytest.param("a", "claude", "codex", False, id="lane-claude-overrides"),
    pytest.param("helper", "codex", "claude", True, id="assistant-codex-overrides"),
    pytest.param("helper", "claude", "codex", False, id="assistant-claude-overrides"),
    pytest.param("a", None, "codex", True, id="team-codex"),
    pytest.param("a", None, "claude", False, id="team-claude"),
    pytest.param("a", None, None, False, id="default-claude"),
    pytest.param("a", "codex", "claude", "collision", id="lane-before-assistant"),
])
def test_screen_for_seat(tmp_path, team_inputs, seat_key, seat_harness, team_harness, codex):
    from dan.scheduler.screen_for_seat import screen_for_seat

    team = Team(*team_inputs(tmp_path, lanes=["a"], assistants={"helper": {}}, env={"HOME": str(tmp_path)}))
    if team_harness is not None:
        team.data.manifest["harness"] = team_harness
    if seat_harness is not None:
        rows = team.data.manifest["lanes" if seat_key == "a" else "assistants"]
        next(row for row in rows if row["name"] == seat_key)["harness"] = seat_harness
    if codex == "collision":
        team.data.manifest["assistants"].append({"name": "a", "harness": "claude"})
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({}))
    seat = team.session(seat_key)

    screen, reader = screen_for_seat(rt, seat)

    assert screen is (FakeCodexScreen if codex else rt.ports.screen)
    assert reader is (FakeCodexScreen if codex else None)


def test_tick_holds_invalid_harness_and_delivers_to_peer(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, lanes=["a", "b"], env={"HOME": str(tmp_path)}))
    team.data.manifest["harness"] = "claude"
    next(row for row in team.data.manifest["lanes"] if row["name"] == "a")["harness"] = "unknown"
    bad, peer = team.session("a"), team.session("b")
    terminals = CodexTerminal(IDLE)
    store = FakeStore()
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=FakeHerdr({bad.agent: "blocked", peer.agent: "idle"}),
                      store=store, terminals=terminals, clock=FakeClock(1_800_000_000))
    terminals.report(put_seat(rt, bad, "a"), "blocked")
    terminals.report(put_seat(rt, peer, "b"), "idle")
    bad_mid = store.add("general", "Orc", "REQUEST", bad.display, bad.key, "bad seat mail")
    peer_mid = store.add("general", "Orc", "REQUEST", peer.display, peer.key, "peer mail")
    starts_turns(terminals)

    rt.tick()

    assert team.load_state()[bad.key]["status"] == "blocked"
    assert store.get(bad_mid)["state"] == "queued"
    assert store.get(peer_mid)["state"] == "delivered"
    assert any(bad.display in line and "unknown" in line for line in logs)
    assert any("peer mail" in text for text in terminals.sent)
    assert all("bad seat mail" not in text for text in terminals.sent)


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


@pytest.mark.parametrize("seat_key", ["writer", "a"], ids=["staff", "lane"])
@pytest.mark.parametrize("team_harness, seat_config, harness", [
    pytest.param("codex", {}, "codex", id="codex"),
    pytest.param("claude", {}, "claude", id="claude"),
    pytest.param("claude", {"harness": "codex"}, "codex", id="seat-codex-overrides-team-claude"),
])
def test_start_gates_first_prompt_mail(tmp_path, team_inputs, team_harness, seat_config, harness, seat_key):
    team = Team(*team_inputs(
        tmp_path, lanes=["a"], env={"HOME": str(tmp_path)},
        manifest={"harness": team_harness, "codex_model": "gpt-5.4", "effort": "high"},
        assistants={"writer": seat_config},
        record={"exists": True, "harness": {"codex": True, "claude_code": True}},
    ))
    if seat_key == "a":
        next(row for row in team.data.manifest["lanes"] if row["name"] == "a").update(seat_config)
    seats = team.ports.seats
    seats.codex_bin = str(tmp_path / "installed" / "codex")
    seats.snapshot = Mock(return_value=str(tmp_path / "checked-profile.toml"))
    seats.policy = str(tmp_path / "host-policy.toml")
    seats.team_config = str(tmp_path / "team-config.toml")
    seats.check_codex_launch = Mock()
    store = FakeStore()
    transport = Mock()
    transport.queue.return_value = True
    terminals = CodexTerminal(IDLE)
    rt = make_runtime(team, log=[].append, store=store, transport=transport, terminals=terminals)
    seat = team.session(seat_key)
    assert seat.harness == harness
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "first prompt work")
    state = team.load_state()

    assert rt.start(seat, state)
    script = team.ports.files.read_text(team.dir / "launch" / f"{seat_key}.sh")
    assert store.get(mid)["state"] == "queued"
    assert team.load_state()[seat_key]["startup_mids"] == []
    assert "first prompt work" not in script
    address = state[seat.key]["address"]
    terminals.report(address, "idle", app=harness)
    if harness == "codex":
        session_dir = seats.launch_target(team.team_json(), seat.key).session_dir
        rt.files.ensure_folder(session_dir)
        rt.files.write_text(session_dir / ".thread.json", json.dumps({
            "team": team.manifest.stem, "seat": seat.key, "start_id": state[seat.key]["start_id"],
            "thread_id": "thread-123",
        }))
    rt.deliver(seat, [mid], state)
    assert store.get(mid)["state"] == "queued"
    assert terminals.sent == []
    transport.queue.assert_not_called()
    transport.deliver.assert_not_called()
    if harness == "codex":
        team.ports.files.write_text(team.dir / "down", "down")
        terminals.report(address, "working", app="codex")
        terminals.report(address, "idle", app="codex")
        rt.tick()
        state = team.load_state()
        rt.deliver(seat, [mid], state)
        assert store.get(mid)["state"] == "delivered"
        assert state[seat.key]["deliveries"][-1]["path"] == "codex queue"
        transport.queue.assert_called_once()
        thread_id, text = transport.queue.call_args.args
        assert thread_id == "thread-123"
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\nfirst prompt work")
        transport.deliver.assert_not_called()
