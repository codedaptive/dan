# codechi:test rit
"""Tick-level retry, stalled-turn and helper recovery; the scenarios share one external-herdr setup.

Over 150 lines because the complete recovery contract is exercised through the same loop interface.
"""
import datetime as dt
import json
import time
from types import SimpleNamespace

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.seat.seat_labels import seat_labels
from dan.testing import scheduler as loop

from loop_support import DiskTeam, FakeHerdr, make_runtime, seat_run

START = 1_000_000.0
LINE = "API error · retrying in 2h · attempt 1/300"
LATER = "API error · retrying in 1h 59m · attempt 1/300"
ERROR = "⎿  API Error: 529 Overloaded"
MODEL = "claude-opus-5-5"
SCREEN = "Claude Code\n  working\n  " + LINE + "\n────────\n❯ \n────────\nstatus"


def stamp(epoch):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat()


def request(epoch, model=MODEL):
    return {"type": "api-request", "timestamp": stamp(epoch), "params": {"model": model}}


def answer(epoch, model=MODEL, error=False):
    return {"type": "assistant", "timestamp": stamp(epoch), "isApiErrorMessage": error,
            "message": {"model": model, "content": [{"type": "text", "text": "answer"}]}}


def write_records(path, *records):
    loop.write(path, "".join(json.dumps(r) + "\n" for r in records))


def proof(**families):
    loop.write(loop.model_turns, json.dumps(families))


def bodies(store, target):
    return [row["body"] for row in store.pending(target)]


def logged(logs, token, key="a"):
    return any(f"Coord-{key}" in line and token in line.lower() for line in logs)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    now = [START]
    monkeypatch.setattr(loop.clock, "now", lambda: now[0])
    store = loop.FakeStore()
    team = DiskTeam(tmp_path, ["orc", "a"])
    team.t.home = team.dir
    team.render_roles = lambda: None
    team.gather_s = 10**12
    herdr = FakeHerdr({"orc": "idle", "a": "working"})
    logs = []
    paths = {key: tmp_path / f"sid-{key}.jsonl" for key in ("orc", "a")}
    for path in paths.values():
        write_records(path, request(START - 60))
    inputs = []
    terminals = FakeTerminals(on_input=lambda address, text: inputs.append((address, text)))
    addresses = {}
    state = {}
    for key in paths:
        session = team.session(key)
        addresses[key] = terminals.run(key, str(tmp_path), ["claude"],
                                       labels=seat_labels(team.product, session.display)).address
        terminals.report(addresses[key], herdr.status[key])
        terminals.write(addresses[key], SCREEN)
        herdr.births[key] = START - 100
        state[key] = {"sid": f"sid-{key}", "transcript": str(paths[key]), "starting_at": START - 100,
                      "status": herdr.status[key], "identity": herdr.agent_identity(key),
                      **seat_run(addresses[key]), "turn": 0}
    team.save_state(state)
    herdr.screen = "Claude Code\nworking"
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store, terminals=terminals)
    yield SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, logs=logs, paths=paths, now=now,
                          terminals=terminals, addresses=addresses, inputs=inputs)


@pytest.mark.parametrize("change", [False, True], ids=["initial-line", "countdown-changes"])
def test_retry_episode(setup, change):
    s = setup
    s.rt.tick()
    assert s.team.load_state()["a"].get("api_error") == LINE
    assert logged(s.logs, "retry")
    if change:
        s.now[0] += 200
        s.terminals.write(s.addresses["a"], "\n" + SCREEN.replace(LINE, LATER))
        s.rt.tick()
        assert s.team.load_state()["a"]["api_error"] == LATER
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    assert s.inputs == [(s.addresses["a"], "\x1b")]
    assert s.herdr.keys == []
    assert logged(s.logs, "esc")


@pytest.mark.parametrize("case", ["before-five-minutes", "no-turn", "turn-before", "other-family",
                                  "error-ended", "other-team-turn", "same-team-turn", "quoted-retry", "no-pending",
                                  "run-ended"])
def test_retry_gate(setup, case):
    s = setup
    if case == "no-pending":
        write_records(s.paths["a"], request(START - 1), answer(START))
        s.rt.tick()
        assert s.team.load_state()["a"].get("api_retry") is None
        assert s.inputs == []
        return
    if case == "quoted-retry":
        s.terminals.write(s.addresses["a"], "\n" + SCREEN.replace(LINE, LINE + "\n  quoted answer\n  working normally"))
        s.rt.tick()
        assert s.team.load_state()["a"].get("api_retry") is None
        proof(opus=START + 1)
        s.now[0] += 300
        s.rt.tick()
        assert s.team.load_state()["a"].get("api_retry") is None
        assert s.herdr.keys == []
        return
    if case == "same-team-turn":
        write_records(s.paths["orc"], answer(START - 10))
        s.herdr.status["orc"] = "working"
        s.terminals.report(s.addresses["orc"], "working")
        state = s.team.load_state()
        state["orc"]["status"] = "working"
        s.team.save_state(state)
    s.rt.tick()
    if case == "run-ended":
        state = s.team.load_state()
        assert state["a"].get("api_retry") is not None
        state["a"]["ended_at"] = START + 1
        s.team.save_state(state)
        proof(opus=START + 1)
        s.now[0] = START + 300
        s.rt.tick()
        rec = s.team.load_state()["a"]
        assert rec.get("api_retry") is None
        assert rec.get("api_error") is None
        assert s.inputs == []
        assert s.herdr.keys == []
        return
    if case == "before-five-minutes":
        proof(opus=START + 1)
        s.now[0] = START + 299
    else:
        s.now[0] = START + 300
        if case == "turn-before":
            proof(opus=START - 1)
        elif case == "other-family":
            proof(sonnet=START + 1)
        elif case == "other-team-turn":
            proof(opus=START + 1)
        elif case == "same-team-turn":
            write_records(s.paths["orc"], answer(START + 1))
            s.herdr.status["orc"] = "idle"
            s.terminals.report(s.addresses["orc"], "done")
        elif case == "error-ended":
            write_records(s.paths["orc"], request(START), answer(START + 1),
                          answer(START + 2, "<synthetic>", True))
            state = s.team.load_state()
            state["orc"]["status"] = "working"
            s.team.save_state(state)
    s.rt.tick()
    assert s.inputs == ([(s.addresses["a"], "\x1b")] if case in ("other-team-turn", "same-team-turn") else [])
    assert s.herdr.keys == []
    assert bodies(s.store, "a") == []
    if case == "before-five-minutes":
        assert bodies(s.store, "orc") == []
    if case not in ("other-team-turn", "same-team-turn"):
        proof(opus=START + 1)
        s.now[0] = START + 300
        s.rt.tick()
        assert s.inputs == [(s.addresses["a"], "\x1b")]
        assert s.herdr.keys == []


def test_retry_keys(setup):
    s = setup
    s.terminals.write(s.addresses["a"], "\n" + SCREEN + "\n  -- INSERT -- ⏵⏵ bypass permissions on")
    s.rt.tick()
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    assert s.inputs == [(s.addresses["a"], "\x1b")]
    assert s.herdr.keys == []


@pytest.mark.parametrize("case", ["confirmed", "confirmed-error", "line-gone-working", "unconfirmed-retry", "no-identity"])
def test_retry_confirmation(setup, case):
    s = setup
    if case == "no-identity":
        state = s.team.load_state()
        state["a"].pop("identity")
        state["a"]["identity_owed"] = False
        s.team.save_state(state)
    s.rt.tick()
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    assert s.inputs == [(s.addresses["a"], "\x1b")]
    assert s.herdr.keys == []
    assert bodies(s.store, "a") == []
    if case == "no-identity":
        assert not any("identity" in line.lower() for line in s.logs)
        return
    if case == "unconfirmed-retry":
        s.now[0] += 299
        s.rt.tick()
        assert s.inputs == [(s.addresses["a"], "\x1b")]
        assert bodies(s.store, "a") == []
        s.now[0] += 1
        s.rt.tick()
        assert s.inputs == [(s.addresses["a"], "\x1b"), (s.addresses["a"], "\x1b")]
        assert s.herdr.keys == []
        assert bodies(s.store, "a") == []
        return
    s.terminals.write(s.addresses["a"], "\n" + "empty\n" * 30 + "Claude Code\n❯\n")
    if case == "line-gone-working":
        s.now[0] += 1
        s.rt.tick()
        state = s.team.load_state()["a"]
        assert state.get("api_retry") is not None
        assert state.get("api_error") == LINE
        assert bodies(s.store, "a") == []
    status = "error" if case == "confirmed-error" else "idle"
    s.herdr.status["a"] = status
    s.terminals.report(s.addresses["a"], status)
    s.now[0] += 1
    s.rt.tick()
    when = time.strftime("%H:%M", time.localtime(START))
    assert bodies(s.store, "a") == [
        f"codeteam: Claude Code was waiting out an API retry since {when} ({LINE}); "
        "the API answers again, so codeteam interrupted the wait. Continue the work in progress where it stopped."]
    assert s.team.load_state()["a"].get("api_error") is None
    assert s.team.load_state()["a"].get("api_retry") is None
    assert len(bodies(s.store, "orc")) == 1
    assert s.herdr.notified == []
    assert logged(s.logs, "resume")
    if case == "line-gone-working":
        s.rt.tick()
        assert len(bodies(s.store, "a")) == 1


@pytest.mark.parametrize("key", ["a", "orc"])
def test_retry_orchestrator_note(setup, key):
    s = setup
    if key == "orc":
        s.herdr.status.update(orc="working", a="idle")
        s.terminals.report(s.addresses["orc"], "working")
        s.terminals.report(s.addresses["a"], "idle")
        state = s.team.load_state()
        state["orc"]["status"], state["a"]["status"] = "working", "idle"
        s.team.save_state(state)
    s.rt.tick()
    assert s.team.load_state()[key].get("api_error") == LINE
    s.now[0] += 300
    s.rt.tick()
    s.now[0] += 300
    s.rt.tick()
    notes = bodies(s.store, "orc")
    assert len(notes) == (1 if key == "a" else 0)
    if notes:
        assert "Coord-a" in notes[0] and LINE in notes[0]
        assert time.strftime("%H:%M", time.localtime(START)) in notes[0]
        assert "opus" in notes[0].lower()
        assert logged(s.logs, "note")


@pytest.mark.parametrize("case", ["error", "resume-once", "resume-failed", "done", "healthy-answer",
                                  "interrupted-retry", "first-sight", "new-run"])
def test_ended_turn_stall(setup, case):
    s = setup
    if case == "interrupted-retry":
        state = s.team.load_state()
        state["a"]["api_retry"] = {"since": START, "line": LINE, "family": "opus", "esc_at": START,
                                   "next_try": START + 300, "noted": False}
        s.team.save_state(state)
    if case == "first-sight":
        state = s.team.load_state()
        state["a"].pop("turn")
        s.team.save_state(state)
    if case == "new-run":
        old = s.addresses["a"]
        for _ in range(3):
            s.terminals.report(old, "working")
            s.terminals.report(old, "idle")
        state = s.team.load_state()
        state["a"]["turn"] = 3
        s.team.save_state(state)
        s.herdr.status["a"] = "idle"
        s.rt.tick()
        s.terminals.exit(old, 0)
        session = s.team.session("a")
        address = s.terminals.run("a", str(s.team.dir), ["claude"],
                                  labels=seat_labels(s.team.product, session.display)).address
        state = s.team.load_state()
        state["a"].update(seat_run(address), started_at=START, previous_address=old)
        s.team.save_state(state)
        s.addresses["a"] = address
        s.terminals.report(address, "working")
    write_records(s.paths["a"], request(START - 1),
                  answer(START, MODEL if case == "healthy-answer" else "<synthetic>", case != "healthy-answer"))
    s.terminals.report(s.addresses["a"], "done" if case == "done" else "error", msg=ERROR)
    s.herdr.status["a"] = "idle"
    s.rt.tick()
    rec = s.team.load_state()["a"]
    if case in ("error", "resume-once", "resume-failed", "new-run"):
        assert rec.get("api_error") == ERROR
        assert rec["api_stall"]["line"] == ERROR
        if case == "new-run":
            assert rec["turn"] == 1
        assert len(s.herdr.notified) == 1
        assert ERROR in " ".join(s.herdr.notified[0])
        assert len(bodies(s.store, "orc")) == 1
        assert ERROR in bodies(s.store, "orc")[0]
    else:
        assert rec.get("api_stall") is None
        assert s.herdr.notified == []
        assert bodies(s.store, "orc") == []
        if case == "first-sight":
            assert rec["turn"] == 1
    s.rt.tick()
    assert len(s.herdr.notified) == (1 if case in ("error", "resume-once", "resume-failed", "new-run") else 0)
    assert len(bodies(s.store, "orc")) == (1 if case in ("error", "resume-once", "resume-failed", "new-run") else 0)
    if case not in ("resume-once", "resume-failed"):
        return
    proof(opus=START - 1)
    s.rt.tick()
    assert bodies(s.store, "a") == []
    proof(opus=START + 1)
    s.now[0] += 2
    s.rt.tick()
    when = time.strftime("%H:%M", time.localtime(START))
    resume = (f"codeteam: your last turn ended on an API error at {when} ({ERROR}); "
              "the API answers again. Continue the work in progress where it stopped.")
    assert bodies(s.store, "a") == [resume]
    if case == "resume-failed":
        s.herdr.status["a"] = "working"
        s.terminals.report(s.addresses["a"], "working")
        s.rt.tick()
        s.herdr.status["a"] = "idle"
        s.terminals.report(s.addresses["a"], "error", msg=ERROR)
        s.rt.tick()
        s.rt.tick()
        assert bodies(s.store, "a") == [resume]
        notes = bodies(s.store, "orc")
        assert len(notes) == 2
        assert "Coord-a" in notes[1] and "resume" in notes[1].lower()


@pytest.mark.parametrize("case", ["nested-once", "old-transcript"])
def test_hung_helpers(setup, case):
    s = setup
    folder = s.paths["a"].parent / "sid-a" / "subagents"
    loop.files.ensure_folder(folder)
    loop.write(folder / "agent-top.meta.json", json.dumps({"description": "top task"}))
    loop.write(folder / "agent-child.meta.json", json.dumps({"description": "child task", "parentAgentId": "top"}))
    path = folder / "agent-child.jsonl"
    write_records(path, request(START - 1000))
    loop.write(path, loop.files.read_bytes(path), mtime=START - 50)
    if case == "old-transcript":
        old = folder / "agent-obsolete.jsonl"
        write_records(old, request(START - 1000))
        loop.write(old, loop.files.read_bytes(old), mtime=START - 101)
    s.rt.tick()
    assert bodies(s.store, "a") == []
    proof(opus=START + 1)
    s.now[0] += 2
    s.rt.tick()
    s.now[0] += 1
    s.rt.tick()
    notes = bodies(s.store, "a")
    assert len(notes) == 1
    for token in ("child", "child task", "top", "top task", time.strftime("%H:%M", time.localtime(START - 1000))):
        assert token in notes[0]
    assert "obsolete" not in notes[0]
    assert "stop" in notes[0].lower() and "start" in notes[0].lower()
    assert logged(s.logs, "helper")
