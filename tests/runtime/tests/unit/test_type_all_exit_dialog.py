"""Pin codeteam-type-all on Claude's exit dialog: Esc on the live dialog, the command (no Esc) when it is only quoted."""

import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest


@pytest.mark.parametrize(
    ("status", "screen", "expected_calls"),
    [
        (
            "blocked",
            "Background work is running\n"
            "❯ 1. Exit and stop tasks\n"
            "  2. Move to background and exit\n"
            "  3. Stay\n"
            "Enter to select · Esc to cancel\n",
            [call.agent_send_keys("agent-1", "esc")],
        ),
        (
            "idle",
            "The previous screen said Background work is running.\n"
            "It offered 1. Exit and stop tasks.\n"
            "────────────────────────────────────────\n"
            "❯ \n"
            "────────────────────────────────────────\n",
            [call.agent_prompt("agent-1", "/mcp reconnect codegraph")],
        ),
    ],
    ids=["live dialog", "quoted in conversation"],
)
def test_type_all_exit_dialog(monkeypatch, tmp_path, status, screen, expected_calls):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "path", list(sys.path))
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_type_all", str(Path(__file__).resolve().parents[4] / "bin" / "codeteam-type-all")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)

    (tmp_path / "teams").mkdir()
    (tmp_path / "teams" / "t1.toml").write_text("")
    team_dir = tmp_path / "team"
    team_dir.mkdir()
    (team_dir / "up").touch()
    session = SimpleNamespace(key="session-1", display="session-1", agent="agent-1")
    team = SimpleNamespace(dir=team_dir, halted=lambda: False, product="t1",
                           sessions=lambda: [session], load_state=lambda: {})
    herdr = Mock()
    runtime = SimpleNamespace(
        workspace=lambda create=False: True,
        observe=lambda ws: {session.key: (status,)},
        between_turns=lambda *args: False,
        screen=lambda s: screen,
        herdr=herdr,
    )
    monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(module, "Team", lambda path: team)
    monkeypatch.setattr(module, "Runtime", lambda t, log: runtime)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(sys, "argv", ["codeteam-type-all", "--teams", "t1", "--wait", "0",
                                    "/mcp reconnect codegraph"])

    with pytest.raises(SystemExit):
        module.main()

    assert herdr.mock_calls == expected_calls
