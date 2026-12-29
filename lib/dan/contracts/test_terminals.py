# codechi:test zit
from uuid import uuid4

import pytest

from dan.model.errors import TerminalError
from dan.model.terminal_core import TerminalCore
from dan.model.terminal_event import TerminalEvent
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


@pytest.mark.parametrize("mode,operation,kind", [
    pytest.param("dead", "version", "core_unreachable", id="version-dead"),
    pytest.param("garbage", "version", "bad_reply", id="version-garbage"),
    pytest.param("events-dead", "events", "core_unreachable", id="events-dead"),
    pytest.param("events-garbage", "events", "bad_reply", id="events-garbage"),
])
def test_socket_failures(hc_broken, mode, operation, kind):
    core, stop = hc_broken(mode)
    if operation == "events":
        assert core.version() == TerminalCore("0.1.23", 1)
        if mode == "events-dead":
            stop()
    with pytest.raises(TerminalError) as error:
        if operation == "version":
            core.version()
        else:
            core.events().close()
    assert error.value.kind == kind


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


def test_list_finished(hc_core: Terminals, hc_spawn):
    labels = {"dan.test": uuid4().hex}
    term = hc_spawn(labels=labels)
    stream = hc_core.events(idle=5)
    hc_core.kill(term.address)
    _event(stream, term.address, lambda event: event.type == "finished")
    assert hc_core.list(labels=labels) == []
    assert [(item.address, item.state) for item in hc_core.list(labels=labels, finished=True)] == [
        (term.address, "finished")]
    assert any(item.address == term.address and item.state == "finished" for item in hc_core.list(finished=True))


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


@pytest.mark.parametrize("text", ["draft with spaces"])
def test_type_text(hc_core: Terminals, hc_spawn, tmp_path, text):
    term = hc_spawn(seat="type-text")
    stream = hc_core.events(idle=5)
    prompt = tmp_path / "tmp" / "type-text-prompt-1"

    assert hc_core.type_text(term.address, text) is None
    assert not prompt.exists()
    assert hc_core.get(term.address).turn == 0

    assert hc_core.keys(term.address, ["enter"]) is None
    turn = _event(stream, term.address, lambda event: event.type == "turn")
    assert (turn.turn, turn.state) == (1, "done")
    assert prompt.read_text(encoding="utf-8") == "draft with spaces"
    assert not (tmp_path / "tmp" / "type-text-prompt-2").exists()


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


def test_address_not_reused(hc_core: Terminals, hc_spawn, hc_stop):
    term = hc_spawn()
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "exit 0")
    _event(stream, term.address, lambda event: event.type == "finished")
    hc_core.rm(term.address)
    survivor = hc_spawn()
    earlier = [term.address, survivor.address]
    stop, start = hc_stop
    stop()
    for _ in range(30):
        stream.take(1)
        if stream.ended:
            break
    assert stream.ended is True
    start()
    assert survivor.address not in {t.address for t in hc_core.list() if t.state == "live"}
    fresh = hc_spawn()
    assert fresh.address not in earlier
    assert stream.take(0) == []


def test_lost(hc_core: Terminals, hc_lost):
    term, lose = hc_lost
    stream = hc_core.events(idle=5)
    lose(term.address)
    event = _event(stream, term.address, lambda event: event.type == "lost")
    assert event.reason == "signaled"


@pytest.mark.parametrize("args,task,seats,sends,expected_prompts,exit_code", [
    (("--session-id", "abc", "--name", "seat"), "first prompt", ("seat",), (), ("first prompt",), None),
    ((), None, ("bare",), (), (), None),
    ((), None, ("frey",), ("first line\nsecond line — é",), ("first line\nsecond line — é",), None),
    ((), None, ("frey",), ("exit the editor",), ("exit the editor",), None),
    ((), None, ("frey",), ("   ",), ("   ",), None),
    ((), None, ("stop",), ("/exit",), (), 0),
    ((), None, ("frey", "simms"), ("frey prompt", "simms prompt"),
     ("frey prompt", "simms prompt"), None),
], ids=["first-prompt", "bare", "one-turn", "exit-prompt", "blank-prompt", "stop", "two-seats"])
def test_stand_in(hc_core: Terminals, hc_spawn, tmp_path, args, task, seats, sends, expected_prompts, exit_code):
    stream = hc_core.events(idle=5)
    terms = [hc_spawn(args=args, task=task, seat=seat) for seat in seats]
    for term, send in zip(terms, sends):
        hc_core.send(term.address, send)
    if exit_code is not None:
        finished = _event(stream, terms[0].address, lambda event: event.type == "finished")
        assert finished.exit_code == exit_code
        return
    if not expected_prompts:
        assert not {event.terminal for event in stream if event.type == "turn"} & {term.address for term in terms}
        assert all(hc_core.get(term.address).turn == 0 for term in terms)
        assert not any((tmp_path / "tmp").glob("*-prompt-*"))
        assert not (tmp_path / "stand-in").exists()
        return
    pending, working = {term.address for term in terms}, set()
    for event in stream:
        if event.terminal in pending and event.type == "status" and event.status is not None \
                and event.status.state == "working":
            working.add(event.terminal)
        elif event.terminal in working and event.type == "turn":
            assert (event.turn, event.state) == (1, "done")
            pending.discard(event.terminal)
            if not pending:
                break
    assert not pending
    assert not (tmp_path / "stand-in").exists()
    for term, seat, expected_prompt in zip(terms, seats, expected_prompts):
        assert hc_core.get(term.address).state == "live"
        assert (tmp_path / "tmp" / f"{seat}-prompt-1").read_text(encoding="utf-8") == expected_prompt


def test_take(hc_core: Terminals, hc_spawn):
    labels = {"dan.take": uuid4().hex[:12]}
    stream = hc_core.events(labels=labels)
    try:
        assert stream.take(0) == []
        term = hc_spawn(labels=labels)
        hc_core.send(term.address, "working")
        collected = []
        for _ in range(50):
            events = stream.take(1)
            collected.extend(events)
            if any(event.terminal == term.address and event.type == "status"
                   and event.status is not None and event.status.state == "working" for event in events):
                break
        else:
            pytest.fail("working status event was not received")
        assert all(isinstance(event, TerminalEvent) for event in collected)
    finally:
        stream.close()
