# codechi:test zit
from dan.paths.env_name import env_name
import json
import sys

import pytest

from dan.hooks.session import Session
from dan.testing.hooks import tree_inputs
from dan.hooks.zone_guard.mode_context import mode_context


@pytest.mark.parametrize("case", [
    "shown-once",
    "second-notice",
    "no-notice",
    "outside",
    "git-worktree",
    "file-path",
    "bash-command",
    "not-lead",
    "session-call",
    "no-team-root",
])
def test_mode_context_hotfix_notice(tmp_path, capsys, monkeypatch, case):
    team = tmp_path.resolve() / "team"
    folder = team / "wo" / "hooks" / "req"
    sub = folder / "sub"
    sub.mkdir(parents=True)
    if case == "git-worktree":
        (folder / ".git").write_text("gitdir: /elsewhere\n", encoding="utf-8")
    elsewhere = tmp_path.resolve() / "elsewhere"
    elsewhere.mkdir()
    notice = team / "land" / "wo" / "req.hotfix-notice"
    shown = team / "land" / "wo" / "req.hotfix-notice.shown"
    notice.parent.mkdir(parents=True)
    text = "First hotfix notice\nwith another line.\n"
    if case != "no-notice":
        notice.write_text(text, encoding="utf-8")

    d = {
        "session_id": "session",
        "cwd": str(sub),
        "tool_name": "Read",
        "tool_input": {},
        "agent_id": "lead-id",
        "agent_type": "request-lead",
    }
    if case == "file-path":
        d.update(cwd=str(elsewhere), tool_input={"file_path": str(sub / "file")})
    elif case == "bash-command":
        d.update(cwd=str(elsewhere), tool_name="Bash", tool_input={"command": f"ls {sub}"})
    elif case == "outside":
        d.update(cwd=str(elsewhere), tool_input={"file_path": str(team / "wo" / "loop" / "req" / "file")})
    elif case == "not-lead":
        d["agent_type"] = "test-runner"
    elif case == "session-call":
        del d["agent_id"]
        del d["agent_type"]

    env = {env_name('CODETEAM_SESSION'): "hooks"}
    if case != "no-team-root":
        env[env_name('CODETEAM_SWT')] = str(team / "workcrews/hooks/repo")
    ctx = Session(**tree_inputs(tmp_path, env))
    ctx.stdout = sys.stdout
    files = ctx.ports.files
    mode_context(ctx, d)
    output = capsys.readouterr().out
    if case in {"outside", "no-notice", "not-lead", "session-call", "no-team-root"}:
        assert output == ""
        if case != "no-notice":
            assert files.read_text(notice) == text
        assert not files.exists(shown)
        return

    assert output != ""
    hook = json.loads(output)["hookSpecificOutput"]
    assert hook["hookEventName"] == "PostToolUse"
    assert hook["additionalContext"] == text
    assert not files.exists(notice)
    assert files.read_text(shown) == text

    if case == "shown-once":
        mode_context(ctx, d)
        assert capsys.readouterr().out == ""
    elif case == "second-notice":
        new_text = "Second hotfix notice\n"
        files.write(notice, new_text)
        mode_context(ctx, d)
        output = capsys.readouterr().out
        assert output != ""
        hook = json.loads(output)["hookSpecificOutput"]
        assert hook["hookEventName"] == "PostToolUse"
        assert hook["additionalContext"] == new_text
        assert not files.exists(notice)
        assert files.read_text(shown) == new_text
