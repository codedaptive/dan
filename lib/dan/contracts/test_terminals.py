# codechi:test zit
import pytest

from dan.model.errors import TerminalError
from dan.model.terminal_core import TerminalCore
from dan.ports.terminals import Terminals


def _event(stream, terminal, predicate):
    for event in stream:
        if event.terminal == terminal and predicate(event):
            return event
    pytest.fail("event stream ended before the expected event")


@pytest.mark.parametrize("version,generation,accepted", [
    ("0.1.22", 1, False), ("0.1.23", 2, False),
    ("0.1.100", 1, True), ("0.2.0", 1, True),
])
def test_version_floor(hc_core: Terminals, hc_floor, version, generation, accepted):
    current = hc_core.version()
    assert isinstance(current, TerminalCore)
    assert current.generation == 1
    assert tuple(int(part) for part in current.version.split(".")[:3]) >= (0, 1, 23)
    floor = hc_floor(version, generation)
    if accepted:
        assert floor.version() == TerminalCore(version, generation)
    else:
        with pytest.raises(TerminalError) as error:
            floor.version()
        assert error.value.kind == "unsupported_core"
        assert "hc update" in error.value.hint


def test_run_labels(hc_core: Terminals, hc_spawn):
    labels = {"dan.team": "contract-team", "dan.zone": "shared", "dan.seat": "lead",
              "herdr.space": "floor", "herdr.tab": "one"}
    created = hc_spawn(labels=labels, env={"DAN_CONTRACT": "contract-value"}, task="contract task")
    assert created.labels == labels
    assert created.state == "live"
    assert created.argv[-1] == "contract task"
    assert hc_core.get(created.name).labels == labels
    assert any(item.address == created.address and item.labels == labels for item in hc_core.list())
    assert [item.address for item in hc_core.list(labels={"dan.team": "contract-team"})] == [created.address]
    assert hc_core.label(created.address, {"dan.seat": "writer"}).labels == {
        "dan.team": "contract-team", "dan.zone": "shared", "dan.seat": "writer",
        "herdr.space": "floor", "herdr.tab": "one"}


@pytest.mark.parametrize("state,kind", [
    ("idle", None), ("working", None), ("done", None), ("error", None),
    ("blocked", "permission"), ("blocked", "question"), ("blocked", "auth"),
])
def test_status_events(hc_core: Terminals, hc_spawn, state, kind):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "working")
    working = _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
                     and event.status.state == "working")
    assert working.status.app == "dan-test"
    before = hc_core.get(term.address).turn
    target = "blocked " + kind if kind else state
    if state == "working":
        target = "idle"
    hc_core.send(term.address, target)
    left = _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
                  and event.status.state == ("idle" if state == "working" else state))
    assert left.status.kind == kind
    turn = _event(stream, term.address, lambda event: event.type == "turn")
    assert (turn.turn, turn.state) == (before + 1, "idle" if state == "working" else state)
    if state == "working":
        hc_core.send(term.address, "working")
        assert _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
                      and event.status.state == "working").status.state == "working"


def test_send_and_keys(hc_core: Terminals, hc_spawn):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "blocked permission")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "blocked")
    with pytest.raises(TerminalError) as error:
        hc_core.send(term.address, "idle")
    assert error.value.kind == "blocked"
    hc_core.keys(term.address, ["i", "d", "l", "e", "enter"])
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "idle")
    screen = hc_core.read(term.address)
    assert "ready" in screen and "contract-value" in screen and "idle" in screen


def test_wait(hc_core: Terminals, hc_spawn):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "working")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "working")
    result = hc_core.wait(term.address, timeout=1)
    assert (result.ended, result.reason) == (False, "timeout")
    hc_core.send(term.address, "done")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "done")
    result = hc_core.wait(term.address, timeout=1)
    assert (result.ended, result.status) == (True, "done")


def test_interrupt(hc_core: Terminals, hc_spawn):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "working")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "working")
    assert hc_core.interrupt(term.address) == "stopped"
    assert _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
                  and event.status.state == "idle").status.state == "idle"


@pytest.mark.parametrize("action,code,reason", [("exit 3", 3, "exited"), ("kill", None, "killed")])
def test_exit_kill_rm(hc_core: Terminals, hc_spawn, action, code, reason):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    if action == "kill":
        hc_core.kill(term.address)
    else:
        hc_core.send(term.address, action)
    finished = _event(stream, term.address, lambda event: event.type == "finished")
    assert finished.reason == reason
    if code is not None:
        assert finished.exit_code == code
    assert hc_core.get(term.address).state == "finished"
    hc_core.rm(term.address)
    with pytest.raises(TerminalError) as error:
        hc_core.get(term.address)
    assert error.value.kind == "not_found"
    with pytest.raises(TerminalError) as error:
        hc_core.get("missing", machine="nowhere")
    assert error.value.kind == "machine_unknown"


def test_lost(hc_core: Terminals, hc_lost):
    term, lose = hc_lost
    stream = hc_core.events(idle=5)
    lose(term.address)
    event = _event(stream, term.address, lambda event: event.type == "lost")
    assert event.reason == "signaled"


@pytest.mark.parametrize("args,task,send,expected_prompt,exit_code", [
    (("--session-id", "abc", "--name", "seat"), "first prompt", None, "first prompt", None),
    ((), None, None, None, None),
    ((), None, "first line\nsecond line — é", "first line\nsecond line — é", None),
    ((), None, "exit the editor", "exit the editor", None),
    ((), None, "   ", "   ", None),
    ((), None, "/exit", None, 0),
], ids=["first-prompt", "bare", "one-turn", "exit-prompt", "blank-prompt", "stop"])
def test_stand_in(hc_core: Terminals, hc_spawn, tmp_path, args, task, send, expected_prompt, exit_code):
    stream = hc_core.events(idle=5)
    term = hc_spawn(args=args, task=task)
    if send is not None:
        hc_core.send(term.address, send)
    if exit_code is not None:
        finished = _event(stream, term.address, lambda event: event.type == "finished")
        assert finished.exit_code == exit_code
        return
    if expected_prompt is None:
        assert not any(event.terminal == term.address and event.type == "turn" for event in stream)
        assert hc_core.get(term.address).turn == 0
        assert not (tmp_path / "stand-in").exists()
        return
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "working")
    turn = _event(stream, term.address, lambda event: event.type == "turn")
    assert (turn.turn, turn.state) == (1, "done")
    assert hc_core.get(term.address).state == "live"
    assert (tmp_path / "stand-in" / "prompt-1").read_text(encoding="utf-8") == expected_prompt
