# codechi:test zit
import json
import tomllib
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.runtime import continue_tool
from dan.runtime.held_screen import screen_for_harness
from dan.scheduler.team_seat_record import TeamSeatRecord
from dan.screen import reader
from dan.screen.plain import plain
from dan.screen.reader import PROMPT


@pytest.mark.parametrize("case,terminal_input,herdr_input,nudged,times", [
    ("live-started", True, False, 1, 1),
    ("productless-alias", True, False, 1, 1),
    ("recorded-identity-ignored", True, False, 1, 1),
    ("live-no-turn", True, False, None, 1),
    ("decoy", True, False, 1, 1),
    ("ended", False, False, None, 0),
    ("working", False, False, None, 0),
    ("already-nudged", False, False, 1, 0),
    ("unrecorded-herdr", False, True, 1, 1),
    ("herdr-error", False, True, 1, 1),
    ("herdr-identity-refused", False, False, None, 0),
    ("recorded-herdr-pane", True, False, 1, 1),
    ("refused", True, False, None, 0),
    ("no-terminal-socket", False, True, None, 0),
    ("herdr-draft", False, False, None, 0),
    ("recorded-draft", True, False, 1, 1),
    ("error-status", True, False, 1, 1),
    ("codex-approval", False, False, None, 0),
    ("codex-idle", False, False, None, 0),
    ("herdr-codex-idle", False, False, None, 0),
    ("claude-approval", True, False, 1, 1),
    ("claude-idle", True, False, 1, 1),
], ids=["live-started", "productless-alias", "recorded-identity-ignored", "live-no-turn", "decoy", "ended", "working",
        "already-nudged", "unrecorded-herdr", "herdr-error", "herdr-identity-refused", "recorded-herdr-pane",
        "refused", "no-terminal-socket", "herdr-draft", "recorded-draft", "error-status",
        "codex-approval", "codex-idle", "herdr-codex-idle", "claude-approval", "claude-idle"])
def test_continue_recorded_address(runtime_session, shared_files, tmp_path, run_record, case,
                                   terminal_input, herdr_input, nudged, times):
    ports = runtime_session.ports
    ports.home, ports.log = tmp_path, tmp_path / "continue.log"
    ports.state, ports.session = tmp_path / "run/continue-state.json", "test"
    ports.plain, ports.prompt = plain, PROMPT
    shared_files.ensure_folder(tmp_path / "teams")
    manifest_path = tmp_path / "a.toml" if case == "productless-alias" else tmp_path / "teams/y.toml"
    shared_files.write_text(manifest_path, ('' if case == "productless-alias" else 'product="a"\n') +
                            '[[assistants]]\nname="other"\nharness="codex"\n'
                            f'[[assistants]]\nname="cli"\nharness="{"codex" if "codex-" in case else "claude"}"\n'
                            '[[assistants]]\nname="herdr"\nharness="claude"\n')
    if case == "productless-alias":
        shared_files.symlink(tmp_path / "teams/y.toml", manifest_path)
    shared_files.write_text(tmp_path / "teams/z.toml", 'product="b"')
    sent = []

    def on_input(address, text):
        sent.append((address, text))
        if case == "refused":
            raise TerminalError("finished", address)
        if case != "live-no-turn":
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input, machines={"other"})
    address = terminals.run("a-cli", "/tmp", ["agent"], labels={"dan.team": "a", "seat": "a-cli"}).address
    terminals.report(address, "working")
    terminals.report(address, "error" if case == "error-status" else "idle")
    draft_screen = f"{continue_tool.ERROR}\n────────────────\n❯ unsent message\n────────────────\n"
    terminals.write(address, draft_screen if case == "recorded-draft" else f"{continue_tool.ERROR}\n────────────────\n❯ \n────────────────\n")
    if case.endswith("-approval"):
        terminals.write(address, f"{continue_tool.ERROR}\nWould you like to run this command?\n› 1. Yes\n  2. No\n")
    if case in ("codex-idle", "claude-idle"):
        terminals.write(address, f"{continue_tool.ERROR}\n╭────────────────╮\n│ ›              │\n╰────────────────╯\n")
    if case == "decoy":
        decoy = terminals.run("a-cli", "/tmp", ["agent"], labels={"dan.team": "a", "seat": "a-cli"},
                              machine="other").address
        terminals.report(decoy, "idle")
        terminals.write(decoy, f"{continue_tool.ERROR}\n────────────────\n❯ \n────────────────\n")
    if case == "working":
        terminals.report(address, "working")
    ended_at = 20 if case == "ended" else None
    seat = SimpleNamespace(key="cli", agent="a-cli", display="cli")
    herdr_seat = SimpleNamespace(key="herdr", agent="a-herdr", display="herdr")
    seats = [seat, herdr_seat] if case == "no-terminal-socket" else [seat]
    record = {} if case in ("unrecorded-herdr", "herdr-error", "herdr-identity-refused", "herdr-draft",
                            "herdr-codex-idle") else run_record(address, ended_at)
    manifest = tomllib.loads(shared_files.read_text(tmp_path / "teams/y.toml"))
    team = SimpleNamespace(product="a", data=SimpleNamespace(manifest=manifest),
                           sessions=lambda: seats, load_state=lambda: {"cli": record, "herdr": {}},
                           managed=lambda name: next((s for s in seats if s.agent == name), None), ports=ports)
    other = SimpleNamespace(product="b", data=SimpleNamespace(manifest={}), sessions=lambda: [], load_state=lambda: {},
                            managed=lambda name: None, ports=ports)
    ports.open_team = Mock(side_effect=lambda manifest: team if manifest.endswith("y.toml") else other)
    ports.identity_refused = Mock(return_value="unknown owner: 42" if case in
                                  ("recorded-identity-ignored", "herdr-identity-refused") else None)
    herdr_name = "a-herdr" if case == "no-terminal-socket" else "a-cli"
    agents = [{"name": herdr_name, "agent_status": "error" if case == "herdr-error" else "idle", "completion_seq": 1}]
    panes = SimpleNamespace(agents=Mock(return_value=agents if case in
                            ("ended", "unrecorded-herdr", "herdr-error", "herdr-identity-refused", "recorded-herdr-pane",
                             "no-terminal-socket", "herdr-draft", "herdr-codex-idle") else []),
                            agent_screen=Mock(return_value=draft_screen if case == "herdr-draft" else
                                              f"{continue_tool.ERROR}\n╭────────────────╮\n│ ›              │\n╰────────────────╯\n"
                                              if case == "herdr-codex-idle" else
                                              f"{continue_tool.ERROR}\n────────────────\n❯ \n────────────────\n"),
                            agent_prompt=Mock(), notify=Mock())
    ports.open_panes = Mock(return_value=panes)
    opened = []

    def open_terminals(session):
        opened.append(session)
        return None if case == "no-terminal-socket" else terminals

    ports.open_terminals = open_terminals
    ports.open_seat_record = TeamSeatRecord
    if case == "already-nudged":
        shared_files.ensure_folder(ports.state.parent)
        shared_files.write_text(ports.state, json.dumps({"a-cli": {"nudged_at_completion": 1, "times": []}}))

    def harness_of(manifest, key):
        return next(seat["harness"] for seat in manifest["assistants"] if seat["name"] == key)

    continue_tool.main(ports, partial(screen_for_harness, reader, harness_of))

    assert opened == ["dan-a", "dan-b"]
    assert sent == ([(address, "continue\r")] if terminal_input else [])
    if herdr_input:
        panes.agent_prompt.assert_called_once_with(herdr_name, "continue")
    else:
        panes.agent_prompt.assert_not_called()
    if case == "herdr-codex-idle":
        panes.agent_screen.assert_called_once_with("a-cli", lines=40)
    state = json.loads(shared_files.read_text(ports.state)) if shared_files.exists(ports.state) else {}
    entry = state.get("a-cli", {})
    assert entry.get("nudged_at_completion") == nudged
    assert len(entry.get("times", [])) == times
    if case in ("unrecorded-herdr", "herdr-error", "herdr-identity-refused", "no-terminal-socket"):
        ports.identity_refused.assert_called_once()
    else:
        ports.identity_refused.assert_not_called()
    if case == "herdr-identity-refused":
        assert entry.get("unknown_owner") == "unknown owner: 42"
    if case == "no-terminal-socket":
        assert state["a-herdr"]["nudged_at_completion"] == 1
        assert len(state["a-herdr"]["times"]) == 1
    if case == "refused":
        assert "finished" in shared_files.read_text(ports.log)
