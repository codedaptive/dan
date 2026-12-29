import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.model.errors import Refused, TerminalError
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import APPROVAL, CodexTerminal, IDLE, WORKING
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from dan.testing.scheduler_team import FakeTeam
from loop_support import SCREEN_EMPTY, make_runtime, starts_turns


@pytest.mark.parametrize("harness,thread,refused,path", [
    pytest.param("codex", "current", False, "codex queue", id="codex-queue"),
    pytest.param("codex", "current", True, "hc", id="codex-fallback"),
    pytest.param("codex", "missing", False, None, id="codex-thread-missing"),
    pytest.param("codex", "stale", False, None, id="codex-thread-before-start"),
    pytest.param(None, "missing", False, None, id="default-claude"),
])
def test_deliver_codex_path(tmp_path, harness, thread, refused, path):
    team = FakeTeam(tmp_path, ["a"])
    seat = team.session("a")
    if harness:
        seat.harness = harness
    session_dir = tmp_path / "session-a"
    team.ports.seats.launch_target = Mock(return_value=SimpleNamespace(session_dir=session_dir))
    team.ports.files = loop.files
    panes = FakeHerdr({seat.agent: "idle"})
    panes.screen = SCREEN_EMPTY
    panes.births[seat.agent] = 1000.0
    transport = Mock()
    transport.deliver.return_value = True
    transport.queue.return_value = True
    if refused:
        transport.queue.side_effect = Refused("queue-refused")
    store, logs = loop.FakeStore(), []
    terminals = CodexTerminal(IDLE)
    starts_turns(terminals)
    terminals.type_text = Mock(wraps=terminals.type_text)
    rt = make_runtime(team, log=logs.append, herdr=panes, store=store, transport=transport, terminals=terminals)
    address = put_seat(rt, seat, "a")
    rt.terminals.report(address, "idle")
    if thread != "missing":
        rt.files.ensure_folder(session_dir)
        rt.files.write(session_dir / ".thread.json", json.dumps({
            "thread_id": "thread-123", "rollout": "/rollouts/123.jsonl",
        }))
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "check this work")
    st = team.load_state()
    st[seat.key]["status"] = "idle"
    st[seat.key]["deliveries"] = [{"mid": mid, "address": address, "attempt": 1}]
    if thread != "missing":
        mtime = rt.files.info(session_dir / ".thread.json").mtime
        st[seat.key]["starting_at"] = mtime - 1 if thread == "current" else mtime + 1
    rt.deliver(seat, [mid], st)

    waiting = harness == "codex" and thread != "current"
    assert store.get(mid)["state"] == ("queued" if waiting else "delivered")
    expected = {"mid": mid, "address": address, "attempt": 1 if waiting else 2}
    if path is not None:
        expected["path"] = path
    assert st[seat.key]["deliveries"] == [expected]
    if harness == "codex" and thread == "current":
        transport.queue.assert_called_once()
        thread_id, text = transport.queue.call_args.args
        assert thread_id == "thread-123"
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\ncheck this work")
    else:
        transport.queue.assert_not_called()
    if path == "hc":
        transport.deliver.assert_not_called()
        terminals.type_text.assert_called_once()
        target, text = terminals.type_text.call_args.args[:2]
        assert target == address
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\ncheck this work")
    elif waiting or path == "codex queue":
        transport.deliver.assert_not_called()
        terminals.type_text.assert_not_called()
    else:
        transport.deliver.assert_called_once()
        agent, text = transport.deliver.call_args.args
        assert agent == seat.agent
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\ncheck this work")
    faults = [line for line in logs if line.startswith("fault:")]
    assert len(faults) == int(refused)
    if refused:
        assert "queue-refused" in faults[0]
        assert "hc" in faults[0]


@pytest.mark.parametrize("kind,body", [
    pytest.param("REQUEST", "check this work", id="fallback"),
    pytest.param("RUNTIME", "/compact", id="compact"),
])
@pytest.mark.parametrize("status,screen,starts,expected", [
    pytest.param("idle", IDLE, True, "delivered", id="ready-starts"),
    pytest.param("working", IDLE, True, "queued", id="working-status-idle-screen"),
    pytest.param("idle", WORKING, True, "queued", id="idle-status-working-screen"),
    pytest.param("idle", "unrecognised screen", True, "queued", id="input-unknown-screen"),
    pytest.param("idle", IDLE, False, "no-turn", id="no-turn"),
    pytest.param("idle", IDLE, "type-error", "type-error", id="type-error"),
    pytest.param("idle", IDLE, "enter-error", "no-turn", id="enter-error"),
    pytest.param("idle", IDLE, "delayed", "delivered", id="delayed-working"),
])
def test_deliver_codex_pane(tmp_path, kind, body, status, screen, starts, expected):
    team = FakeTeam(tmp_path, ["a"])
    team.t.m["harness"] = "codex"
    seat = team.session("a")
    seat.harness = "codex"
    session_dir = tmp_path / "session-a"
    team.ports.seats.launch_target = Mock(return_value=SimpleNamespace(session_dir=session_dir))
    team.ports.files = loop.files
    terminals = CodexTerminal(screen)
    if starts is True:
        starts_turns(terminals)
    store, logs = loop.FakeStore(), []
    clock = Mock(wraps=loop.clock)
    trace = Mock()
    terminals.type_text = Mock(wraps=terminals.type_text)
    key_input = terminals.keys
    submitted = [False]

    def delayed_keys(*args, **kwargs):
        key_input(*args, **kwargs)
        submitted[0] = True

    terminals.keys = Mock(wraps=key_input, side_effect=delayed_keys if starts == "delayed" else None)
    terminals.send = Mock(wraps=terminals.send)
    trace.attach_mock(terminals.type_text, "type_text")
    trace.attach_mock(clock.sleep, "sleep")
    trace.attach_mock(terminals.keys, "keys")
    rt = make_runtime(team, log=logs.append, herdr=FakeHerdr({seat.agent: status}),
                      store=store, terminals=terminals, clock=clock)
    address = put_seat(rt, seat, "a")
    terminals.report(address, status, app="codex")
    rt.files.ensure_folder(session_dir)
    rt.files.write(session_dir / ".thread.json", json.dumps({"thread_id": "thread-123"}))
    mid = store.add("general", "Orc", kind, seat.display, seat.key, body)
    st = team.load_state()
    st[seat.key]["status"] = status
    observed = []
    if starts == "type-error":
        terminals.type_text.side_effect = TerminalError("unavailable")
    elif starts == "enter-error":
        terminals.keys.side_effect = TerminalError("unavailable")
    elif starts == "delayed":
        get_terminal = terminals.get

        def delayed_get(*args, **kwargs):
            if submitted[0] and len(observed) == 1:
                submitted[0] = False
                terminals.report(address, "working", app="codex")
                submitted[0] = True
            result = get_terminal(*args, **kwargs)
            if submitted[0]:
                observed.append(result.status.state)
            return result

        terminals.get = Mock(side_effect=delayed_get)

    if expected == "type-error":
        rt.deliver(seat, [mid], st)
        assert store.get(mid)["state"] == "held"
        assert store.get(mid)["note"] == "unavailable"
        assert not st[seat.key].get("deliveries")
        terminals.type_text.assert_called_once()
        terminals.keys.assert_not_called()
        terminals.send.assert_not_called()
        clock.sleep.assert_not_called()
        return

    rt.deliver(seat, [mid], st)

    assert store.get(mid)["state"] == ("queued" if expected == "queued" else "delivered")
    terminals.send.assert_not_called()
    if expected == "queued":
        terminals.type_text.assert_not_called()
        clock.sleep.assert_not_called()
        terminals.keys.assert_not_called()
    else:
        terminals.type_text.assert_called_once()
        target, text = terminals.type_text.call_args.args[:2]
        assert target == address
        if kind == "RUNTIME":
            assert text == "/compact"
        else:
            assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\n{body}")
        assert st[seat.key]["deliveries"] == [{"mid": mid, "address": address, "attempt": 1, "path": "hc"}]
        if expected == "delivered":
            if starts == "delayed":
                assert observed[:2] == ["idle", "working"]
            assert terminals.get(address).status.state == "working"
            assert st[seat.key]["awaiting_turn"] is True
            assert not st[seat.key].get("no_turn")
            if kind == "RUNTIME":
                assert st[seat.key]["slash_sent"] is True
        else:
            assert st[seat.key].get("no_turn")
            for _ in range(2):
                rt.redeliver(seat, [mid], st)
                assert store.get(mid)["state"] == "delivered"
                assert st[seat.key].get("no_turn")
            assert sum(line.startswith("fault:") and "no turn" in line.lower() for line in logs) == 1
        operations = [item for item in trace.mock_calls
                      if item[0] != "keys" or item.args[1] == ["enter"]]
        assert [item[0] for item in operations[:3]] == ["type_text", "sleep", "keys"]
        assert all(item[0] == "sleep" for item in operations[3:])
        assert operations[1] == call.sleep(1.0)
        assert operations[2].args[:2] == (address, ["enter"])
        typed_machine = operations[0].args[2] if len(operations[0].args) > 2 else operations[0].kwargs.get("machine")
        key_machine = operations[2].args[2] if len(operations[2].args) > 2 else operations[2].kwargs.get("machine")
        assert typed_machine == key_machine
        terminals.type_text.assert_called_once()
        terminals.send.assert_not_called()


def test_codex_terminal_typed_digit_is_not_approval():
    terminals = CodexTerminal(APPROVAL, select_no=True)
    address = terminals.run("codex", "/", ["codex"]).address
    terminals.type_text(address, "3")
    assert terminals.read(address) == APPROVAL
