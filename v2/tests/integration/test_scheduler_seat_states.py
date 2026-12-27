# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.terminal_event import TerminalEvent
from dan.scheduler.record_end import record_end
from dan.seat.seat_labels import seat_labels
from dan.testing.scheduler_team import FakeTeam
from dan.testing.scheduler_missed_event_stream import MissedEventStream
from dan.testing.scheduler_put_seat import put_seat
from loop_support import DiskTeam, FakeHerdr, make_runtime, seat_run, seed_owned


@pytest.mark.parametrize("case", [
    pytest.param("working-turn", id="row-1-working-and-turn"),
    pytest.param("finished", id="row-2-finished"),
    pytest.param("lost", id="row-3-lost"),
    pytest.param("finished-start", id="finished-start-same-tick"),
    pytest.param("missed", id="row-4-missed"),
    pytest.param("first-finished", id="row-5-first-finished"),
    pytest.param("first-finished-null-turn", id="row-5-first-finished-null-turn"),
    pytest.param("first-gone", id="row-5-first-gone"),
    pytest.param("first-live", id="row-5-first-live-turn"),
    pytest.param("other-address", id="row-6-other-address"),
    pytest.param("later-other-address", id="row-6-other-address-later"),
    pytest.param("restarted", id="row-7-restarted"),
    pytest.param("error", id="status-reports-error"),
])
def test_tick_seat_state(tmp_path, monkeypatch, case):
    streams, subscriptions, logs = [], [], []
    events = FakeTerminals.events

    def event_stream(terminals, labels=None, machine=None, idle=None):
        subscriptions.append(labels)
        stream = MissedEventStream(events(terminals, labels=labels, machine=machine, idle=idle))
        streams.append(stream)
        return stream

    monkeypatch.setattr(FakeTerminals, "events", event_stream)
    team = (DiskTeam if case == "finished-start" else FakeTeam)(tmp_path, ["a", "b"] if case == "missed" else ["a"])
    team.data = SimpleNamespace(root=tmp_path, manifest=team.t.m, assistants={})
    herdr = FakeHerdr({"a": "working"} if case == "other-address" else {})
    rt = make_runtime(team, log=logs.append, herdr=herdr)
    terminals = rt.ports.open_terminals(rt.ports.child_env())
    seat = team.sessions()[0]
    address = put_seat(rt, seat, "a")
    state = team.load_state()
    state["a"].update(starting_at=1_799_999_000.0 if case == "finished-start" else 1_799_999_900.0,
                      awaiting_turn=True, first_turn_seen=False)
    team.save_state(state)

    if case == "missed":
        live = put_seat(rt, team.sessions()[1], "b")
        terminals.report(live, "working")
    if case == "first-finished-null-turn":
        rt.seat_events()
        seat_events = rt.seat_events

        def events_with_null_turn():
            received = seat_events()
            finished = next(i for i, event in enumerate(received) if event.type == "finished" and event.terminal == address)
            received.insert(finished, TerminalEvent(received[finished].seq, "turn", address, turn=1, state=None))
            return received

        monkeypatch.setattr(rt, "seat_events", events_with_null_turn)
    if case in ("first-finished", "first-finished-null-turn", "first-gone", "other-address", "restarted"):
        terminals.exit(address, 0)
    if case == "first-gone":
        terminals.rm(address)
    if case == "first-live":
        terminals.report(address, "working")
        terminals.report(address, "idle")
    if case == "error":
        terminals.report(address, "error")
    stray_labels = {"dan.team": "fake", "dan.seat": "a", "dan.zone": "lane", "herdr.space": "fake", "herdr.tab": "a"}
    if case == "other-address":
        stray = terminals.run("a", str(seat.cwd), ["bash", str(seat.cwd / "launch.sh")], labels=stray_labels)
    if case == "restarted":
        record_end(team.state["a"], 1_799_999_999.0, 0)
        address = put_seat(rt, seat, "a", reason="restart", previous_address=address)
        terminals.report(address, "working")

    rt.tick()
    if case == "later-other-address":
        assert rt.store.pending("orc") == []
        terminals.exit(address, 0)
        stray = terminals.run("a", str(seat.cwd), ["bash", str(seat.cwd / "launch.sh")], labels=stray_labels)
        rt.tick()
    if case == "working-turn":
        terminals.report(address, "working")
        rt.tick()
        assert team.load_state()["a"]["status"] == "working"
        terminals.report(address, "idle")
        rt.tick()
        rec = team.load_state()["a"]
        assert rec["status"] == "idle"
        assert rec["first_turn_seen"] is True
        assert rec["awaiting_turn"] is False
        assert subscriptions == [{"dan.team": "fake"}]
    elif case in ("finished", "lost", "finished-start"):
        state = team.load_state()
        state["a"]["deliveries"] = [{"mid": 1, "address": address, "attempt": 1},
                                    {"mid": 2, "address": address, "attempt": 2}]
        team.save_state(state)
        if case == "lost":
            terminals.lose(address)
        else:
            terminals.exit(address, 0)
        if case == "finished-start":
            rt.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "work")
        rt.tick()
        rec = team.load_state()["a"]
        if case == "finished-start":
            assert rec["address"] != address
            assert rec["previous_address"] == address
        else:
            assert rec["ended_at"] == 1_800_000_000.0
            assert rec["exit_code"] == (None if case == "lost" else 0)
            assert rec["status"] == "absent"
        lines = [line for line in logs if line.startswith("run end ")]
        assert len(lines) == 1
        assert "Coord-a" in lines[0] and f"at {address}:" in lines[0]
        assert "ended_at 1800000000.0" in lines[0]
        assert ("exit code" not in lines[0]) if case == "lost" else ("exit code 0" in lines[0])
        assert ", delivered 2" in lines[0] and ", redelivered 1" in lines[0]
    elif case == "missed":
        assert streams
        terminals.exit(address, 0)
        streams[0].take()
        streams[0].miss()
        rt.tick()
        state = team.load_state()
        assert state["a"]["ended_at"] == 1_800_000_000.0
        assert state["a"]["status"] == "absent"
        assert state["b"]["ended_at"] is None
        assert state["b"]["status"] == "working"
    elif case in ("first-finished", "first-finished-null-turn", "first-gone"):
        rec = team.load_state()["a"]
        assert rec["ended_at"] == 1_800_000_000.0
        assert rec["status"] == "absent"
        if case == "first-finished-null-turn":
            assert rt.seat_runs[address].turn == 0
            assert rec["first_turn_seen"] is False
            assert rec["awaiting_turn"] is True
    elif case == "first-live":
        rec = team.load_state()["a"]
        assert rec["status"] == "idle"
        assert rec["first_turn_seen"] is True
        assert rec["awaiting_turn"] is False
    elif case == "error":
        assert team.load_state()["a"]["status"] == "error"
    elif case in ("other-address", "later-other-address"):
        assert team.load_state()["a"]["status"] == "absent"
        rt.tick()
        assert team.load_state()["a"]["status"] == "absent"
        assert team.load_state()["a"]["address"] == address
        note, = rt.store.pending("orc")
        assert (note["kind"], note["recipient"]) == ("NOTE", "Orc-Fake")
        assert stray.address in note["body"] and "Coord-a" in note["body"]
        assert len([line for line in logs if line.startswith("stray terminal: ") and stray.address in line]) == 1
    else:
        rec = team.load_state()["a"]
        assert rec["status"] == "working"
        assert rec["ended_at"] is None


def test_tick_finished_after_turn_without_state(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "absent"})
    seed_owned(herdr, team)
    terminals = FakeTerminals()
    address = terminals.run("a", str(tmp_path), ["claude"],
                            labels=seat_labels(team.product, team.session("a").display)).address
    team.state["a"].update(seat_run(address), status="idle", turn=0)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, terminals=terminals)
    rt.seat_events = lambda: [TerminalEvent(1, "turn", address, turn=1, state=None)]
    rt.tick()
    assert len([line for line in logs if "without a state" in line]) == 1
    terminals.exit(address, 7)
    rt.seat_events = lambda: [TerminalEvent(2, "finished", address, exit_code=7)]
    rt.tick()
    assert team.load_state()["a"]["ended_at"] == 1_800_000_000.0
    assert team.load_state()["a"]["exit_code"] == 7


def test_restart_action_records_next_start_reason(tmp_path):
    team = DiskTeam(tmp_path, ["a"])
    rt = make_runtime(team, log=lambda _: None, herdr=FakeHerdr({}))
    terminals = rt.ports.open_terminals(rt.ports.child_env())
    address = put_seat(rt, team.sessions()[0], "a")
    terminals.report(address, "idle")
    state = team.load_state()
    state["a"].update(restart_pending=True, starting_at=1_799_999_000.0)
    team.save_state(state)

    rt.tick()
    assert not team.load_state()["a"].get("restart_pending")
    terminals.exit(address, 0)
    rt.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "work")
    rt.tick()
    assert team.load_state()["a"]["reason"] == "restart"
