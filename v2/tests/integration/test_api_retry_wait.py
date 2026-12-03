"""Tick-level retry, stalled-turn and helper recovery; the scenarios share one external-herdr setup.

Over 150 lines because the complete recovery contract is exercised through the same loop interface.
"""
import datetime as dt
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import DiskTeam, FakeHerdr, SCREEN_MAIN_VIEW, integration_module, real_store
from codeteam2 import scheduler
from codeteam2.scheduler import Runtime

pytestmark = integration_module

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
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def proof(**families):
    Path(os.environ["CODETEAM_MODEL_TURNS"]).write_text(json.dumps(families))


def bodies(store, target):
    return [row["body"] for row in store.pending(target)]


def logged(logs, token, key="a"):
    return any(f"Coord-{key}" in line and token in line.lower() for line in logs)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    if "CODETEAM_MODEL_TURNS" not in os.environ:
        monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "model-turns.json"))
    now = [START]
    monkeypatch.setattr(scheduler, "ts", lambda: now[0])
    with real_store() as store:
        team = DiskTeam(tmp_path, ["orc", "a"])
        team.t.home = team.dir
        team.render_roles = lambda: None
        team.gather_s = 10**12
        herdr = FakeHerdr({"orc": "idle", "a": "working"})
        logs = []
        paths = {key: tmp_path / f"sid-{key}.jsonl" for key in ("orc", "a")}
        for path in paths.values():
            write_records(path, request(START - 60))
        state = {}
        for key in paths:
            herdr.births[key] = START - 100
            state[key] = {"sid": f"sid-{key}", "transcript": str(paths[key]), "starting_at": START - 100,
                          "status": herdr.status[key], "identity": herdr.agent_identity(key)}
        team.save_state(state)
        herdr.screen = SCREEN
        rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
        yield SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, logs=logs, paths=paths, now=now)


@pytest.mark.parametrize("change", [False, True], ids=["initial-line", "countdown-changes"])
def test_retry_episode(setup, change):
    s = setup
    s.rt.tick()
    assert s.team.load_state()["a"].get("api_error") == LINE
    assert logged(s.logs, "retry")
    if change:
        s.now[0] += 200
        s.herdr.screen = SCREEN.replace(LINE, LATER)
        s.rt.tick()
        assert s.team.load_state()["a"]["api_error"] == LATER
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    assert s.herdr.keys == [("a", "esc")]
    assert logged(s.logs, "esc")


@pytest.mark.parametrize("case", ["before-five-minutes", "no-turn", "turn-before", "other-family",
                                  "error-ended", "other-team-turn", "same-team-turn", "quoted-retry"])
def test_retry_gate(setup, case):
    s = setup
    if case == "quoted-retry":
        s.herdr.screen = SCREEN.replace(LINE, LINE + "\n  quoted answer\n  working normally")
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
        state = s.team.load_state()
        state["orc"]["status"] = "working"
        s.team.save_state(state)
    s.rt.tick()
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
        elif case == "error-ended":
            write_records(s.paths["orc"], request(START), answer(START + 1),
                          answer(START + 2, "<synthetic>", True))
            state = s.team.load_state()
            state["orc"]["status"] = "working"
            s.team.save_state(state)
    s.rt.tick()
    assert s.herdr.keys == ([("a", "esc")] if case in ("other-team-turn", "same-team-turn") else [])
    assert bodies(s.store, "a") == []
    if case == "before-five-minutes":
        assert bodies(s.store, "orc") == []
    if case not in ("other-team-turn", "same-team-turn"):
        proof(opus=START + 1)
        s.now[0] = START + 300
        s.rt.tick()
        assert s.herdr.keys == [("a", "esc")]


class PaneAfterEsc:
    def __init__(self, screen):
        self.screen = screen

    def press(self, key):
        return self.screen


@pytest.mark.parametrize("insert, still, expected", [
    (True, True, 2), (True, False, 1), (False, True, 1), (False, False, 1),
], ids=["insert-still-waiting", "insert-cleared", "normal-still-waiting", "normal-cleared"])
def test_retry_keys(setup, insert, still, expected):
    s = setup
    # One input box, as a real screen has: vim's mode shows in the status row under it.
    s.herdr.screen = SCREEN + ("\n  -- INSERT -- ⏵⏵ bypass permissions on" if insert else "")
    s.rt.tick()
    s.herdr.pane = PaneAfterEsc(SCREEN if still else "Claude Code\n❯")
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    assert s.herdr.keys == [("a", "esc")] * expected
    assert logged(s.logs, "esc")


@pytest.mark.parametrize("case", ["confirmed", "line-gone-working", "unconfirmed-retry", "identity-refused"])
def test_retry_confirmation(setup, case):
    s = setup
    if case == "identity-refused":
        state = s.team.load_state()
        state["a"].pop("identity")
        state["a"]["identity_owed"] = False     # a start after identities were recorded: the tick adopts nothing
        s.team.save_state(state)
    s.rt.tick()
    proof(opus=START + 1)
    s.now[0] = START + 300
    s.rt.tick()
    if case == "identity-refused":
        assert s.herdr.keys == []
        assert s.team.load_state()["a"].get("api_error") == LINE
        assert len(bodies(s.store, "orc")) == 1
        assert logged(s.logs, "identity")
        return
    assert s.herdr.keys == [("a", "esc")]
    assert bodies(s.store, "a") == []
    if case == "unconfirmed-retry":
        s.now[0] += 299
        s.rt.tick()
        assert s.herdr.keys == [("a", "esc")]
        assert bodies(s.store, "a") == []
        s.now[0] += 1
        s.rt.tick()
        assert s.herdr.keys == [("a", "esc"), ("a", "esc")]
        assert bodies(s.store, "a") == []
        return
    s.herdr.screen = "Claude Code\n  " + ERROR
    if case == "line-gone-working":
        s.now[0] += 1
        s.rt.tick()
        state = s.team.load_state()["a"]
        assert state.get("api_retry") is not None
        assert state.get("api_error") == LINE
        assert bodies(s.store, "a") == []
    s.herdr.status["a"] = "idle"
    s.now[0] += 1
    s.rt.tick()
    when = time.strftime("%H:%M", time.localtime(START))
    assert bodies(s.store, "a") == [
        f"codeteam: Claude Code was waiting out an API retry since {when} ({LINE}); "
        "the API answers again, so codeteam interrupted the wait. Continue the work in progress where it stopped."]
    assert s.team.load_state()["a"].get("api_error") is None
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


@pytest.mark.parametrize("case", ["report-once", "resume-once", "resume-failed", "retry-ended-on-error", "quoted-error"])
def test_ended_turn_stall(setup, case):
    s = setup
    if case == "retry-ended-on-error":
        s.rt.tick()
        assert s.team.load_state()["a"]["api_retry"].get("esc_at") is None
    write_records(s.paths["a"], request(START - 1), answer(START, MODEL if case == "quoted-error" else "<synthetic>",
                                                            case != "quoted-error"))
    s.herdr.screen = "Claude Code\n  " + ERROR
    s.herdr.status["a"] = "idle"
    s.rt.tick()
    if case == "quoted-error":
        assert s.team.load_state()["a"].get("api_stall") is None
        assert s.herdr.notified == []
        assert bodies(s.store, "orc") == []
        proof(opus=START + 1)
        s.now[0] += 2
        s.rt.tick()
        assert bodies(s.store, "a") == []
        assert bodies(s.store, "orc") == []
        assert s.herdr.notified == []
        return
    assert s.team.load_state()["a"].get("api_error") == ERROR
    assert len(s.herdr.notified) == 1
    assert len(bodies(s.store, "orc")) == 1
    assert logged(s.logs, "api error")
    s.rt.tick()
    assert len(s.herdr.notified) == 1
    assert len(bodies(s.store, "orc")) == 1
    assert bodies(s.store, "a") == []
    if case == "report-once":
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
    assert s.herdr.keys == []
    assert logged(s.logs, "resume")
    if case == "resume-failed":
        s.herdr.status["a"] = "working"
        s.rt.tick()
        s.herdr.status["a"] = "idle"
        s.rt.tick()
        s.rt.tick()
        assert bodies(s.store, "a") == [resume]
        notes = bodies(s.store, "orc")
        assert len(notes) == 2
        assert "Coord-a" in notes[1] and "resume" in notes[1].lower()
        assert logged(s.logs, "note")


@pytest.mark.parametrize("case", ["nested-once", "old-transcript"])
def test_hung_helpers(setup, case):
    s = setup
    folder = s.paths["a"].parent / "sid-a" / "subagents"
    folder.mkdir(parents=True)
    (folder / "agent-top.meta.json").write_text(json.dumps({"description": "top task"}))
    (folder / "agent-child.meta.json").write_text(json.dumps({"description": "child task", "parentAgentId": "top"}))
    path = folder / "agent-child.jsonl"
    write_records(path, request(START - 1000))
    os.utime(path, (START - 50, START - 50))
    if case == "old-transcript":
        old = folder / "agent-obsolete.jsonl"
        write_records(old, request(START - 1000))
        os.utime(old, (START - 101, START - 101))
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
