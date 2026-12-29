# codechi:test zit
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.seat_record import FakeSeatRecord
from dan.fakes.terminals import FakeTerminals
from dan.manifest.harness_of import harness_of
from dan.model.errors import HerdrError, TerminalError
from dan.model.seat_run import SeatRun
from dan.runtime.held_screen import screen_for_harness
from dan.runtime.type_all import TypeAll
from dan.screen import reader


@pytest.mark.parametrize("case", [
    "recorded_idle", "recorded_identity_ignored", "ended", "working", "between_turns",
    "between_turns_idle_only", "error_status", "agent_view", "dry_run", "herdr_idle", "herdr_error",
    "identity_refused", "herdr_absent", "recorded_status_over_herdr", "exit_stopped",
    "exit_still_working", "exit_unknown", "herdr_exit_dialog", "herdr_draft", "recorded_draft",
    "recorded_unreadable", "herdr_unreadable", "lookup_failed", "herdr_agents_failed", "no_terminals",
    "codex_approval", "codex_idle", "claude_approval", "claude_idle", "agy_idle", "grok_idle",
])
def test_type_pass(runtime_session, capsys, case):
    sent = []

    def on_input(address, text):
        sent.append((address, text))
        if text != "\x1b":
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input, machines={"elsewhere"})
    recorded = terminals.run("demo-cli", "/", [], labels={"dan.team": "demo"})
    decoy = terminals.run("demo-cli", "/", [], labels={"dan.team": "demo"}, machine="elsewhere")
    working = ("working", "between_turns", "between_turns_idle_only", "recorded_status_over_herdr",
               "exit_still_working")
    if case != "exit_unknown":
        terminals.report(recorded.address, "working" if case in working else "error" if case == "error_status" else "idle")
    dialog = "Background work is running\n1. Exit and stop tasks\nEsc to cancel\n"
    draft = "────────────────\n❯ unsent message\n────────────────\n"
    if case.startswith("exit_"):
        terminals.write(recorded.address, dialog)
    if case == "agent_view":
        terminals.write(recorded.address, "❯ \n────────────────\n  ◯ main\n  ⏺ request-lead\n")
    if case == "recorded_draft":
        terminals.write(recorded.address, draft)
    if case.endswith("_approval"):
        terminals.write(recorded.address, "Would you like to run this command?\n› 1. Yes\n  2. No\n")
    if case in ("codex_idle", "claude_idle", "agy_idle", "grok_idle"):
        terminals.write(recorded.address, "╭────────────────╮\n│ ›              │\n╰────────────────╯\n")

    ended_at = 2.0 if case == "ended" else None
    run = SeatRun(recorded.address, "demo-cli", 1.0, None, "start", ended_at=ended_at)
    herdr = case in ("herdr_idle", "herdr_error", "identity_refused", "herdr_absent", "herdr_exit_dialog", "herdr_draft",
                     "herdr_unreadable", "herdr_agents_failed")
    rec = {} if herdr else {"address": recorded.address, "started_at": 1.0, "previous_address": None,
                            "reason": "start", "parent": "", "ended_at": ended_at, "exit_code": None}
    seat = SimpleNamespace(key="cli", agent="demo-cli", display="cli")
    manifest = {"assistants": [{"name": "other", "harness": "codex"},
                               {"name": "cli", "harness": case.split("_")[0] if case.startswith(
                                   ("codex_", "agy_", "grok_")) else "claude"}]}
    team = SimpleNamespace(product="demo", data=SimpleNamespace(manifest=manifest),
                           sessions=lambda: [seat], load_state=lambda: {"cli": rec})
    rt = SimpleNamespace(terminals=None if case == "no_terminals" else terminals,
                         herdr=Mock(), clock=runtime_session.ports.clock,
                         between_turns=lambda key, rec, now: case in ("between_turns", "between_turns_idle_only"))
    rt.herdr.agent_screen.return_value = dialog if case == "herdr_exit_dialog" else draft if case == "herdr_draft" else "plain screen"
    rt.herdr.agents.return_value = [] if case == "herdr_absent" else [
        {"name": "demo-cli", "agent_status": "error" if case == "herdr_error" else "idle"}]
    if case == "recorded_unreadable":
        terminals.read = Mock(side_effect=TerminalError("unreadable", recorded.address))
    if case == "lookup_failed":
        terminals.get = Mock(side_effect=TerminalError("lookup_failed", recorded.address))
    if case == "herdr_unreadable":
        rt.herdr.agent_screen.side_effect = HerdrError("unreadable", "screen")
    if case == "herdr_agents_failed":
        rt.herdr.agents.side_effect = HerdrError("unavailable", "agent list")
    tool = TypeAll(runtime_session.ports)
    tool.Runtime = lambda team, log: rt
    tool.seat_record = lambda team: FakeSeatRecord([run])
    tool.seat_screen = partial(screen_for_harness, reader, harness_of)
    tool.identity_refused = Mock(return_value="unknown owner: 42" if case in
                                 ("identity_refused", "recorded_identity_ignored", "dry_run") else None)
    calls = Mock()
    calls.attach_mock(tool.identity_refused, "identity")
    calls.attach_mock(rt.herdr.agent_prompt, "prompt")
    calls.attach_mock(rt.herdr.agent_send_keys, "keys")
    done, refused = set(), {}

    left = tool.type_pass([team], "/hello", dry_run=case == "dry_run",
                          idle_only=case == "between_turns_idle_only", done=done, refused=refused)

    typed = case in ("recorded_idle", "recorded_identity_ignored", "between_turns", "error_status", "recorded_draft",
                     "claude_approval", "claude_idle")
    if typed:
        assert sent == [(recorded.address, "/hello\r")]
        assert done == {("demo", "cli")}
        assert left == []
    elif case in ("exit_stopped", "exit_still_working"):
        assert sent == [(recorded.address, "\x1b")]
    else:
        assert sent == []
    assert all(address != decoy.address for address, _ in sent)
    if case in ("herdr_idle", "herdr_error", "identity_refused", "herdr_exit_dialog"):
        tool.identity_refused.assert_called_once()
    else:
        tool.identity_refused.assert_not_called()
    if case in ("working", "between_turns_idle_only", "recorded_status_over_herdr"):
        assert left == ["demo/cli (working)"]
        assert done == set()
    if case in ("agent_view", "herdr_draft", "codex_approval", "codex_idle", "agy_idle", "grok_idle"):
        assert left == ["demo/cli (idle)"]
        assert done == set()
    if case in ("ended", "herdr_absent"):
        assert left == []
        assert done == set()
    if case in ("recorded_unreadable", "herdr_unreadable"):
        assert left == ["demo/cli (screen unreadable)"]
        assert done == set()
    if case == "lookup_failed":
        assert left == ["demo/cli (lookup failed: lookup_failed: t1)"]
        assert done == set()
    if case == "herdr_agents_failed":
        assert left == ["demo/cli (lookup failed: unavailable: agent list)"]
        assert done == set()
    if case == "no_terminals":
        assert left == ["demo/cli (lookup failed: no terminals port)"]
        assert done == set()
    if case in ("herdr_idle", "herdr_error", "identity_refused", "herdr_exit_dialog", "herdr_draft",
                "herdr_unreadable"):
        rt.herdr.agent_screen.assert_called_once_with("demo-cli", lines=40)
    if case in ("exit_stopped", "exit_still_working", "exit_unknown", "herdr_exit_dialog"):
        assert left == ["demo/cli (exit dialog)"]
        assert done == set()
    output = capsys.readouterr().out
    if case == "exit_stopped":
        assert "pressed Esc (Stay) on demo/cli's exit dialog" in output
    if case in ("exit_still_working", "exit_unknown"):
        assert "pressed Esc" not in output
        assert ("still_working" if case == "exit_still_working" else "unknown") in output
    if case == "dry_run":
        assert "would type into demo/cli" in output
    if case == "identity_refused":
        assert refused == {("demo", "cli"): "demo/cli (refused: unknown owner: 42)"}
        assert done == set()
    else:
        assert refused == {}
    if case in ("herdr_idle", "herdr_error", "herdr_exit_dialog"):
        assert [call[0] for call in calls.mock_calls] == ["identity", "keys" if case == "herdr_exit_dialog" else "prompt"]
    if case in ("herdr_idle", "herdr_error"):
        rt.herdr.agent_prompt.assert_called_once_with("demo-cli", "/hello")
        assert done == {("demo", "cli")}
        assert left == []
    else:
        rt.herdr.agent_prompt.assert_not_called()
    if case == "herdr_exit_dialog":
        rt.herdr.agent_send_keys.assert_called_once_with("demo-cli", "esc")
    else:
        rt.herdr.agent_send_keys.assert_not_called()


@pytest.mark.parametrize("case", ["refused_then_wait", "all_typed", "unreadable", "herdr_unreadable",
                                  "lookup_failed", "herdr_agents_failed", "no_terminals"])
def test_run(runtime_session, capsys, case):
    attempts = []

    def on_input(address, text):
        attempts.append((address, text))
        if case == "refused_then_wait" and address == first.address:
            raise TerminalError("blocked", address)
        terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    first = terminals.run("demo-cli", "/", [], labels={"dan.team": "demo"})
    second = terminals.run("demo-busy", "/", [], labels={"dan.team": "demo"})
    terminals.report(first.address, "idle")
    terminals.report(second.address, "working" if case == "refused_then_wait" else "idle")
    seats = [SimpleNamespace(key="cli", agent="demo-cli", display="cli"),
             SimpleNamespace(key="busy", agent="demo-busy", display="busy")]
    state = {seat.key: {"address": term.address, "started_at": 1.0, "previous_address": None,
                        "reason": "start", "parent": "", "ended_at": None, "exit_code": None}
             for seat, term in zip(seats, (first, second))}
    if case in ("herdr_unreadable", "herdr_agents_failed"):
        state["cli"] = {}
    team = SimpleNamespace(product="demo", data=SimpleNamespace(manifest={}),
                           sessions=lambda: seats, load_state=lambda: state)
    runs = [SeatRun(term.address, seat.agent, 1.0, None, "start") for seat, term in zip(seats, (first, second))]
    rt = SimpleNamespace(terminals=None if case == "no_terminals" else terminals,
                         herdr=Mock(), clock=runtime_session.ports.clock,
                         between_turns=lambda key, rec, now: False)
    rt.herdr.agents.return_value = [{"name": "demo-cli", "agent_status": "idle"}]
    rt.herdr.agent_screen.return_value = "plain screen"
    if case == "herdr_unreadable":
        rt.herdr.agent_screen.side_effect = HerdrError("unreadable", "screen")
    if case == "herdr_agents_failed":
        rt.herdr.agents.side_effect = HerdrError("unavailable", "agent list")
    if case == "lookup_failed":
        get = terminals.get

        def get_terminal(address, *args, **kwargs):
            if address == first.address:
                raise TerminalError("lookup_failed", address)
            return get(address, *args, **kwargs)

        terminals.get = Mock(side_effect=get_terminal)
    if case == "unreadable":
        read = terminals.read

        def read_screen(address, *args, **kwargs):
            if address == first.address:
                raise TerminalError("unreadable", address)
            return read(address, *args, **kwargs)

        terminals.read = Mock(side_effect=read_screen)
    tool = TypeAll(runtime_session.ports)
    tool.Runtime = lambda team, log: rt
    tool.seat_record = lambda team: FakeSeatRecord(runs)
    tool.seat_screen = partial(screen_for_harness, reader, lambda manifest, key: "claude")
    tool.identity_refused = Mock(return_value=None)
    start = runtime_session.ports.clock.monotonic()

    result = tool.run([team], "/hello", wait=1, dry_run=False, idle_only=False)

    output = capsys.readouterr().out
    if case == "refused_then_wait":
        assert result == 1
        assert attempts == [(first.address, "/hello\r")]
        assert runtime_session.ports.clock.monotonic() - start >= 20
        assert "waiting on 1 busy session(s): demo/busy (working)" in output
        assert "done: 0 session(s); not reached:" in output
        assert "demo/cli (refused:" in output.splitlines()[-1]
    elif case == "unreadable":
        assert result == 1
        assert attempts == [(second.address, "/hello\r")]
        assert runtime_session.ports.clock.monotonic() - start >= 20
        assert "demo/cli (screen unreadable)" in output.splitlines()[-1]
        assert "not reached:" in output.splitlines()[-1]
    elif case in ("herdr_unreadable", "lookup_failed", "herdr_agents_failed", "no_terminals"):
        reasons = {
            "herdr_unreadable": "screen unreadable",
            "lookup_failed": "lookup failed: lookup_failed: t1",
            "herdr_agents_failed": "lookup failed: unavailable: agent list",
            "no_terminals": "lookup failed: no terminals port",
        }
        assert result == 1
        assert attempts == ([] if case == "no_terminals" else [(second.address, "/hello\r")])
        rt.herdr.agent_prompt.assert_not_called()
        rt.herdr.agent_send_keys.assert_not_called()
        assert "not reached:" in output.splitlines()[-1]
        assert f"demo/cli ({reasons[case]})" in output.splitlines()[-1]
    else:
        assert result == 0
        assert attempts == [(first.address, "/hello\r"), (second.address, "/hello\r")]
        assert "done: 2 session(s)" in output
