"""Pin codeteam-type-all on Claude's exit dialog: Esc when it is live and the loop has no stop in hand, no Esc when it
is only quoted or the loop's stop record (pending, or forced) owns it."""

import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest


LIVE_DIALOG = (
    "Background work is running\n"
    "❯ 1. Exit and stop tasks\n"
    "  2. Move to background and exit\n"
    "  3. Stay\n"
    "Enter to select · Esc to cancel\n"
)
EMPTY_PROMPT = "────────────────────────────────────────\n❯ \n────────────────────────────────────────\n"
COMMAND = "/mcp reconnect codegraph"


@pytest.mark.parametrize(
    ("statuses", "screens", "state", "extra_argv", "expected_calls", "printed"),
    [
        (
            ["idle"],
            ["The previous screen said Background work is running.\n"
             "It offered 1. Exit and stop tasks.\n" + EMPTY_PROMPT],
            {}, ["--wait", "0"], [call.agent_prompt("agent-1", COMMAND)], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG], {}, ["--wait", "0", "--dry-run"],
            [], "would press Esc",
        ),
        (
            ["blocked", "idle"], [LIVE_DIALOG, EMPTY_PROMPT], {}, ["--wait", "1"],
            [call.agent_send_keys("agent-1", "esc"), call.agent_prompt("agent-1", COMMAND)], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": False, "stop_reason": "sleep"}},
            ["--wait", "0"], [], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": True, "stop_reason": "asked"}},
            ["--wait", "0"], [], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": True, "stop_reason": "sleep"}},
            ["--wait", "0"], [call.agent_send_keys("agent-1", "esc")], None,
        ),
    ],
    ids=["quoted in conversation", "dry run", "typed on a later pass", "loop's pending stop",
         "loop's forced stop", "stop record left behind"],
)
def test_type_all_exit_dialog(monkeypatch, tmp_path, capsys, statuses, screens, state, extra_argv, expected_calls, printed):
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
                           sessions=lambda: [session], load_state=lambda: state)
    herdr = Mock()
    status_iter, screen_iter = iter(statuses), iter(screens)
    runtime = SimpleNamespace(
        workspace=lambda create=False: True,
        observe=lambda ws: {session.key: (next(status_iter),)},
        between_turns=lambda *args: False,
        screen=lambda s: next(screen_iter),
        herdr=herdr,
    )
    monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(module, "Team", lambda path: team)
    monkeypatch.setattr(module, "Runtime", lambda t, log: runtime)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(sys, "argv", ["codeteam-type-all", "--teams", "t1", *extra_argv, COMMAND])

    with pytest.raises(SystemExit):
        module.main()

    assert herdr.mock_calls == expected_calls
    if printed is not None:
        assert printed in capsys.readouterr().out
