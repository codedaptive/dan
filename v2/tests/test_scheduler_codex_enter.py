# codechi:test zit
import json
from functools import partial
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from shlex import quote
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.cli.cmd_halt import cmd_halt
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import FileError, HerdrError, Refused
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in, thread_record_stand_in
from loop_support import Clock, FakeHerdr, SCREEN_EMPTY, SCREEN_TYPED


FIXTURES = Path(__file__).parent / "fixtures" / "codex" / "panes"
CODEX = "/opt/codex/bin/codex"


@pytest.mark.parametrize("failure,code", [
    pytest.param("type", "agent_blocked", id="typing-refused"),
    pytest.param("enter", "agent_not_ready", id="enter-refused"),
])
def test_deliver_codex_first_pane_refusal_holds_batch(scenario, failure, code):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.log = Mock()
    if failure == "type":
        herdr.agent_type = Mock(side_effect=HerdrError(code))
    else:
        herdr.agent_send_keys = Mock(side_effect=HerdrError(code))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [(store.get(mid)["state"], store.get(mid)["note"]) for mid in (first, second)] == [
        ("held", code), ("held", code)
    ]
    assert rt.log.call_count == 1
    assert code in rt.log.call_args.args[0]
    assert not rt.ports.proc.processes
    if failure == "type":
        assert herdr.keys == []
        assert herdr.typed == []
        assert not team.state["a"].get("first_mail_typed")
    else:
        assert len(herdr.typed) == 1
        assert herdr.typed[0][0] == "a"
        assert "First record" in herdr.typed[0][1]
        assert "Second record" not in herdr.typed[0][1]
        assert team.state["a"]["first_mail_typed"] == first
        herdr.agent_send_keys.assert_called_once_with("p-a", "enter", by_pane=True)
        herdr.screen = SCREEN_EMPTY
        rt.deliver(team.session("a"), (first, second), team.state)
        assert len(herdr.typed) == 1
        herdr.agent_send_keys.assert_called_once_with("p-a", "enter", by_pane=True)
        assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
        assert rt.log.call_count == 1
        lines = rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-enter-failed", "codeteam2", str(team.session("a").cwd))


@pytest.mark.parametrize("release", [
    pytest.param("held", id="still-held"),
    pytest.param("released", id="released-on-status-change"),
    pytest.param("unreadable", id="released-unreadable-screen"),
])
def test_deliver_codex_failed_enter_recovers_own_composer(scenario, tmp_path, release):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
    assert len(herdr.typed) == 1
    typed = herdr.typed[0][1]
    assert "First record to recover" in typed and "Second record must wait" not in typed
    herdr.screen = (FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(typed.split()),
    )
    swt = tmp_path / "seat" / "worktree"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("T"))
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(1, stderr=b"queue failed")

    rt.ports.proc.programs[CODEX] = program
    if release != "held":
        screen = herdr.screen
        if release == "unreadable":
            herdr.screen = None
        herdr.status["a"] = "working"
        rt.tick()
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        rt.deliver(team.session("a"), (first, second), team.state)
        assert herdr.typed == [("a", typed)]
        assert calls == []
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        herdr.screen = screen
    third = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Later mail must wait")
    herdr.agent_send_keys = send_keys
    rt.clock.sleep(30)
    rt.deliver(team.session("a"), (first, second, third), team.state)
    assert herdr.keys == [("p-a", "enter")]
    assert herdr.key_groups == ["pane"]
    assert herdr.typed == [("a", typed)]
    assert calls == []
    assert [store.get(mid)["state"] for mid in (first, second, third)] == [
        "delivered", "held" if release == "held" else "queued", "queued"
    ]
    assert store.get(first)["delivered_at"] is not None


def test_tick_codex_failed_enter_recovers_without_queued_mail(scenario):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
    typed = herdr.typed[0][1]
    herdr.screen = (FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(typed.split()),
    )
    herdr.agent_send_keys = send_keys
    rt.clock.sleep(30)
    rt.tick()
    assert herdr.keys == [("p-a", "enter")]
    assert herdr.key_groups == ["pane"]
    assert herdr.typed == [("a", typed)]
    assert [store.get(mid)["state"] for mid in (first, second)] == ["delivered", "held"]
    assert store.get(first)["delivered_at"] is not None


@pytest.mark.parametrize("harness,action", [
    pytest.param("codex", "dialog", id="codex-dialog"),
    pytest.param("codex", "interrupt", id="codex-safe-composer"),
    pytest.param("codex", "draft", id="codex-preserves-draft"),
    pytest.param("claude_code", "dialog", id="claude-dialog"),
    pytest.param("claude_code", "interrupt", id="claude-interrupt"),
])
def test_cmd_halt_key_transport(halt_teams, monkeypatch, harness, action):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1000.0
    rt.herdr.screen = ((FIXTURES / "typed-enter-swallowed.txt").read_text() if action == "draft" else "working") if harness == "codex" else SCREEN_TYPED
    if harness == "codex" and action == "interrupt":
        send_keys = rt.herdr.agent_send_keys

        def send(target, *keys, by_pane=False):
            send_keys(target, *keys, by_pane=by_pane)
            if keys == ("esc",):
                rt.herdr.screen = (FIXTURES / "idle-startup.txt").read_text()

        rt.herdr.agent_send_keys = Mock(side_effect=send)
    if harness == "codex" and action == "dialog":
        def read_dialog(target, lines=60):
            rt.herdr.screen = "Background work is running\n❯ 1. Exit and stop tasks\nEsc to cancel"
            return rt.herdr.screen

        rt.herdr.agent_read = Mock(side_effect=read_dialog)
    else:
        rt.herdr.agent_read = Mock(return_value="Exit and stop tasks" if action == "dialog" else "working")
    rt.seat_harness = seat_harness_stand_in({session.key: harness})
    team.save_state({session.key: {"starting_at": 1000.0, "identity": rt.herdr.agent_identity(session.agent)}})
    clock = Clock()
    rt.clock = clock
    monkeypatch.setattr(loop.clock, "now", clock.now)
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=clock), team, rt,
                 SimpleNamespace(reason="test", wait=0 if action == "dialog" else 6, grace=0))
    target = session.agent if harness == "claude_code" else f"p-{session.agent}"
    group = "agent" if harness == "claude_code" else "pane"
    keys = [] if action == "draft" else ["enter"] if action == "dialog" else ["esc", "enter"] if harness == "codex" else ["esc"]
    assert rt.herdr.keys == [(target, key) for key in keys]
    assert rt.herdr.key_groups == [group] * len(keys)
    assert rt.herdr.prompts == ([(session.agent, "/exit")] if action == "interrupt" and harness == "claude_code" else [])
    assert rt.herdr.typed == ([(session.agent, "/exit")] if action == "interrupt" and harness == "codex" else [])
    if action == "draft":
        assert "Run the shell command `sleep 10; cat calc.py`" in rt.herdr.screen


@pytest.mark.parametrize("error", [
    pytest.param(HerdrError("agent_not_ready"), id="herdr"),
    pytest.param(Refused("agent_not_ready"), id="transport"),
])
def test_cmd_halt_explicit_stop_keeps_existing_deadline(halt_teams, monkeypatch, error):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1000.0
    screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.herdr.screen = screen
    rt.seat_harness = seat_harness_stand_in({session.key: "codex"})
    team.save_state({session.key: {"starting_at": 1000.0, "status": "idle",
                                   "identity": rt.herdr.agent_identity(session.agent)}})
    clock = Clock()
    rt.clock = clock
    monkeypatch.setattr(loop.clock, "now", clock.now)
    rt.herdr.agent_type = Mock(wraps=rt.herdr.agent_type, side_effect=error)
    state = team.load_state()
    assert rt.stop(session, state, "idle") is False
    refused_at = clock.now()
    team.save_state(state)
    clock.sleep(1)
    rt.herdr.agent_type.side_effect = None
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=clock), team, rt, SimpleNamespace(reason="test", wait=0, grace=0))
    assert rt.herdr.agent_type.call_count == 2
    assert rt.herdr.typed == [(session.agent, "/exit")]
    assert rt.herdr.keys == [(f"p-{session.agent}", "enter")]
    state = team.load_state()
    rt.herdr.screen = screen
    clock.sleep(refused_at + 29 - clock.now())
    rt.stop(session, state, "idle")
    assert rt.herdr.agent_type.call_count == 2
    clock.sleep(1)
    rt.stop(session, state, "idle")
    assert rt.herdr.agent_type.call_count == 3


@pytest.mark.parametrize("action,error", [
    pytest.param("dialog", HerdrError("agent_not_ready"), id="dialog-herdr"),
    pytest.param("dialog", Refused("agent_not_ready"), id="dialog-transport"),
    pytest.param("interrupt", HerdrError("agent_not_ready"), id="interrupt-herdr"),
    pytest.param("interrupt", Refused("agent_not_ready"), id="interrupt-transport"),
])
def test_cmd_halt_refusal_does_not_retry(halt_teams, monkeypatch, capsys, action, error):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1000.0
    rt.herdr.screen = "working"
    if action == "dialog":
        def read_dialog(target, lines=60):
            rt.herdr.screen = "Background work is running\n❯ 1. Exit and stop tasks\nEsc to cancel"
            return rt.herdr.screen

        rt.herdr.agent_read = Mock(side_effect=read_dialog)
    else:
        rt.herdr.agent_read = Mock(return_value="working")
    rt.herdr.agent_send_keys = Mock(side_effect=error)
    rt.log = Mock()
    rt.seat_harness = seat_harness_stand_in({session.key: "codex"})
    team.save_state({session.key: {"starting_at": 1000.0, "identity": rt.herdr.agent_identity(session.agent)}})
    clock = Clock()
    rt.clock = clock
    monkeypatch.setattr(loop.clock, "now", clock.now)
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=clock), team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    rt.herdr.agent_send_keys.assert_called_once_with(f"p-{session.agent}", "enter" if action == "dialog" else "esc", by_pane=True)
    assert rt.herdr.typed == []
    assert rt.herdr.prompts == []
    output = capsys.readouterr().out
    assert output.count("agent_not_ready") + sum("agent_not_ready" in str(call) for call in rt.log.call_args_list) == 1


@pytest.mark.parametrize("error", [
    pytest.param(HerdrError("agent_not_ready"), id="herdr"),
    pytest.param(Refused("agent_not_ready"), id="transport"),
])
def test_cmd_halt_interrupted_exit_enter_refusal(halt_teams, tmp_path, monkeypatch, error):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1000.0
    screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.herdr.screen = "working"
    rt.seat_harness = seat_harness_stand_in({session.key: "codex"})
    team.save_state({session.key: {"starting_at": 1000.0, "identity": rt.herdr.agent_identity(session.agent)}})
    clock = Clock()
    rt.clock = clock
    monkeypatch.setattr(loop.clock, "now", clock.now)
    send_keys = rt.herdr.agent_send_keys
    attempts = []
    rt.store = loop.FakeMailStore(clock)
    rt.ports = replace(rt.ports, store=rt.store, child_env=partial(dict, HOME=str(tmp_path / "home")))

    def send(target, *keys, by_pane=False):
        if keys == ("esc",):
            rt.herdr.screen = screen
        if keys == ("enter",):
            attempts.append((clock.now(), target, by_pane))
            if len(attempts) <= 2:
                rt.herdr.screen = screen.replace("› Ask Codex to do anything", "› /exit")
                raise error
        send_keys(target, *keys, by_pane=by_pane)

    rt.herdr.agent_send_keys = Mock(side_effect=send)
    rt.herdr.agent_read = Mock(return_value="working")
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=clock), team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    assert len(attempts) == 1
    first = rt.store.add("general", "Orc", "REQUEST", session.display, session.key, "First waiting mail")
    second = rt.store.add("general", "Orc", "REQUEST", session.display, session.key, "Second waiting mail")
    state = team.load_state()
    clock.sleep(attempts[0][0] + 29 - clock.now())
    rt.deliver(session, (first, second), state)
    assert len(attempts) == 1
    assert [rt.store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
    clock.sleep(1)
    rt.deliver(session, (first, second), state)
    assert len(attempts) == 2
    assert attempts[1][0] - attempts[0][0] == 30
    assert [rt.store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
    clock.sleep(59)
    rt.deliver(session, (first, second), state)
    assert len(attempts) == 2
    assert [rt.store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
    clock.sleep(1)
    rt.deliver(session, (first, second), state)
    assert len(attempts) == 3
    assert attempts[2][0] - attempts[1][0] == 60
    assert all(target == f"p-{session.agent}" and by_pane for _, target, by_pane in attempts)
    assert rt.herdr.typed == [(session.agent, "/exit")]
    assert rt.herdr.keys == [(f"p-{session.agent}", "esc"), (f"p-{session.agent}", "enter")]
    assert [rt.store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
    assert len(rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()) == 1


@pytest.mark.parametrize("harness,target,group,error", [
    pytest.param("codex", "p-a", "pane", None, id="codex"),
    pytest.param("claude_code", "a", "agent", None, id="claude"),
    pytest.param("codex", "p-a", "pane", HerdrError("agent_not_ready"), id="stop-herdr-refusal"),
    pytest.param("codex", "p-a", "pane", Refused("agent_not_ready"), id="stop-transport-refusal"),
])
def test_stop_own_paste_transport(scenario, harness, target, group, error):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "claude_code"})
    herdr.screen = SCREEN_EMPTY
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first\nsecond\nthird\nfourth\nfifth")
    rt.deliver(team.session("a"), mid, team.state)
    sent = herdr.prompts[0][1]
    paste = "[Pasted text #1 +5 lines]" + sent.rsplit("\n", 1)[-1]
    herdr.prompts.clear()
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    team.state["a"]["status"] = "idle"
    herdr.screen = ((FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(sent.split()),
    ) if harness == "codex" else SCREEN_TYPED.replace("please also check the", paste))
    if error:
        herdr.agent_send_keys = Mock(side_effect=error)
    session = team.session("a")
    rt.stop(session, team.state, "asked")
    if error:
        rt.clock.sleep(29)
        rt.screen_hold(session, team.state, esc_ok=True, own_paste="key")
        herdr.agent_send_keys.assert_called_once_with("p-a", "enter", by_pane=True)
        assert sum("agent_not_ready" in str(call) for call in rt.log.call_args_list) == 1
    else:
        assert herdr.keys[0] == (target, "enter")
        assert herdr.key_groups[0] == group


@pytest.mark.parametrize("action,error", [
    pytest.param("deliver", HerdrError("agent_not_ready"), id="deliver-herdr"),
    pytest.param("tick", HerdrError("agent_not_ready"), id="tick-herdr"),
    pytest.param("deliver", Refused("agent_not_ready"), id="deliver-transport"),
    pytest.param("tick", Refused("agent_not_ready"), id="tick-transport"),
])
def test_own_paste_failed_mail_enter_retry(scenario, action, error):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    send = herdr.agent_send_keys
    attempts = []

    def send_key(target, *keys, by_pane=False):
        attempts.append((target, *keys, by_pane))
        if len(attempts) <= 2:
            raise error
        return send(target, *keys, by_pane=by_pane)

    herdr.agent_send_keys = Mock(side_effect=send_key)
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    session = team.session("a")
    rt.deliver(session, (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
    held = [dict(store.get(mid)) for mid in (first, second)]
    typed = herdr.typed[0][1]
    herdr.screen = (FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(typed.split()),
    )
    rt.clock.sleep(29)
    if action == "deliver":
        rt.deliver(session, (first, second), team.state)
    else:
        rt.tick()
    assert attempts == [("p-a", "enter", True)]
    assert [store.get(mid) for mid in (first, second)] == held
    rt.clock.sleep(1)
    if action == "deliver":
        rt.deliver(session, (first, second), team.state)
    else:
        rt.tick()
    assert attempts == [("p-a", "enter", True)] * 2
    assert [store.get(mid) for mid in (first, second)] == held
    rt.clock.sleep(59)
    if action == "deliver":
        rt.deliver(session, (first, second), team.state)
    else:
        rt.tick()
    assert len(attempts) == 2
    assert [store.get(mid) for mid in (first, second)] == held
    rt.clock.sleep(1)
    if action == "deliver":
        rt.deliver(session, (first, second), team.state)
    else:
        rt.tick()
    assert attempts == [("p-a", "enter", True)] * 3
    assert herdr.keys == [("p-a", "enter")]
    assert herdr.key_groups == ["pane"]
    assert herdr.typed == [("a", typed)]
    assert [store.get(mid)["state"] for mid in (first, second)] == ["delivered", "held"]
    assert len(rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()) == 1


@pytest.mark.parametrize("evidence", [
    pytest.param("thread", id="new-thread"),
    pytest.param("rollout", id="rollout-user-message"),
    pytest.param("none", id="no-evidence-retypes"),
    pytest.param("delayed-rollout", id="rollout-before-retry"),
    pytest.param("other-rollout", id="threadless-other-seat-rollout"),
    pytest.param("recorded-other-rollout", id="recorded-thread-other-seat-rollout"),
    pytest.param("restart-unmatched", id="restart-rollout-without-mail"),
    pytest.param("partial-thread", id="half-written-thread-record-other-rollout"),
    pytest.param("unreadable-thread", id="unreadable-thread-record"),
    pytest.param("stale-thread", id="stale-thread-record"),
    pytest.param("stale-rollout", id="stale-user-message-in-fresh-rollout"),
    pytest.param("delivered-other", id="intentionally-redeliver-other-mail"),
])
def test_deliver_codex_failed_enter_empty_composer(scenario, tmp_path, evidence):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    thread = "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"
    team.state["a"]["sid"] = thread
    swt = tmp_path / "seat" / "worktree"
    home = tmp_path / "codex-home"
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home"), CODEX_HOME=str(home)))
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n"
                   f"export CODEX_HOME={quote(str(home))}\n")
    if evidence in ("rollout", "delayed-rollout", "stale-thread", "stale-rollout",
                    "recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread"):
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(thread))
        rt.clock.sleep(1)
        rt.ports.proc.programs[CODEX] = lambda request: (0, Result(1, stderr=b"queue failed"))
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    single_offer = evidence in ("recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread")
    before_deliver = rt.clock.now()
    rt.deliver(team.session("a"), (first,) if single_offer else (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == [
        "held", "queued" if single_offer else "held"
    ]
    typed = herdr.typed[0][1]
    held_cases = ("none", "recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread")
    if evidence not in held_cases:
        herdr.screen = None
        herdr.status["a"] = "working"
        rt.tick()
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        assert herdr.typed == [("a", typed)]
    herdr.agent_send_keys = send_keys
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.clock.sleep(30)
    if evidence in ("thread", "delivered-other"):
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(thread))
    other_thread = "01a2a4b0-a168-7641-93fe-78e8b4a3e999"
    if evidence == "restart-unmatched":
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(other_thread))
    if evidence == "partial-thread":
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", '{"thread_id":')
    read_errors = []
    if evidence == "unreadable-thread":
        files = rt.files
        thread_path = swt.parent / "ledger" / "ctx-state.thread.json"

        def read_text(path, **kwargs):
            if Path(path) == thread_path:
                read_errors.append(path)
                raise FileError(13, "Permission denied", str(path))
            return files.read_text(path, **kwargs)

        rt.files = Mock(wraps=files)
        rt.files.read_text.side_effect = read_text
        rt.ports = replace(rt.ports, files=rt.files)
    if evidence == "delayed-rollout":
        rt.screen_hold(team.session("a"), team.state)
        assert store.get(first)["state"] == "queued"
        assert herdr.typed == [("a", typed)]
    if evidence in ("thread", "delivered-other", "rollout", "delayed-rollout", "other-rollout",
                    "recorded-other-rollout", "restart-unmatched", "stale-rollout", "partial-thread"):
        folder = home / "sessions" / "2027" / "01" / "15"
        rt.files.ensure_folder(folder)
        timestamp = before_deliver - 10 if evidence == "stale-rollout" else rt.clock.now()
        record = {"timestamp": datetime.fromtimestamp(timestamp, timezone.utc).isoformat(), "type": "response_item",
                  "payload": {"type": "message", "role": "user",
                              "content": [{"type": "input_text", "text":
                                           "Unrelated message" if evidence == "restart-unmatched" else typed}]}}
        rollout_thread = other_thread if evidence in ("other-rollout", "recorded-other-rollout",
                                                      "restart-unmatched", "partial-thread") else thread
        rt.files.write(folder / f"rollout-2027-01-15T08-00-01-{rollout_thread}.jsonl", json.dumps(record) + "\n")
    retypes = evidence in (*held_cases, "other-rollout", "stale-thread", "stale-rollout")
    if retypes:
        rt.screen_hold(team.session("a"), team.state)
        assert [store.get(mid)["state"] for mid in (first, second)] == [
            "queued", "held" if evidence == "none" else "queued"
        ]
        assert not team.state["a"].get("enter_pending")
        if evidence == "unreadable-thread":
            assert read_errors
    rt.deliver(team.session("a"), (first,), team.state)
    if retypes:
        assert len(herdr.typed) == 2
        assert "First record to recover" in herdr.typed[1][1]
        assert herdr.keys == [("p-a", "enter")]
    else:
        assert herdr.typed == [("a", typed)]
        assert herdr.keys == []
        if evidence == "delivered-other":
            other = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Intentionally offered again")
            store.mark(other, "delivered")
            rt.ports.proc.programs[CODEX] = lambda request: (0, Result(1, stderr=b"queue failed"))
            rt.deliver(team.session("a"), (other,), team.state)
            assert len(herdr.typed) == 2
            assert "Intentionally offered again" in herdr.typed[1][1]
            assert herdr.keys == [("p-a", "enter")]
    assert [store.get(mid)["state"] for mid in (first, second)] == [
        "delivered", "held" if evidence == "none" else "delivered" if evidence in ("rollout", "delayed-rollout")
        else "queued"
    ]
    assert store.get(first)["delivered_at"] is not None
