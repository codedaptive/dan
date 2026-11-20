"""Test the Backporter provenance exception and its exact session boundary.

Temperare's public release commit 6fbe64c carried provenance trailers (Orc-Codeteam-jj #6183).
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("provenance", ROOT / "share" / "claude-hooks" / "provenance.py")
provenance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(provenance)


@pytest.fixture
def run_hook(monkeypatch, capsys):
    def run(session, agent=None, command="git commit -m x"):
        for name in ("CODETEAM_SESSION", "CODETEAM_MODEL", "CLAUDE_PROJECT_DIR", "CODETEAM_PROVENANCE_DEBUG"):
            monkeypatch.delenv(name, raising=False)
        if session is not None:
            monkeypatch.setenv("CODETEAM_SESSION", session)
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": "/w/tree",
        }
        if agent is not None:
            payload["agent_type"] = agent
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        monkeypatch.setattr(provenance, "gitdir_of", lambda path: ("/g", "/top"))
        monkeypatch.setattr(provenance, "load", lambda gd: ("/g/codeteam-provenance.jsonl", []))
        calls = []

        def fake_git(cwd, *args):
            calls.append((cwd, *args))
            return "wo-branch" if args == ("rev-parse", "--abbrev-ref", "HEAD") else ""

        monkeypatch.setattr(provenance, "git", fake_git)
        monkeypatch.setattr(provenance, "agent_model", lambda agent, project: "")
        monkeypatch.setattr(provenance, "transcript_model", lambda data: "")
        result = provenance.main()
        return result, capsys.readouterr().out, calls

    return run


@pytest.mark.parametrize(
    ("agent", "command"),
    [
        pytest.param(None, "git commit -m x", id="session"),
        pytest.param("port-coder-1", "git commit -m x", id="subagent"),
        pytest.param(None, "cd /w/tree && git add -A && git commit -m 'release 1.2'", id="compound"),
    ],
)
def test_backporter_leaves_commit_untouched(run_hook, agent, command):
    result, stdout, calls = run_hook("Backporter", agent, command)
    assert result == 0
    assert stdout == ""
    assert calls == []


@pytest.mark.parametrize(
    ("session", "agent", "expected"),
    [
        pytest.param("Coord-cli", None, "git commit --trailer 'Agent: Coord-cli' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="coordinator"),
        pytest.param(None, None, "git commit --trailer 'Agent: session' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="unset"),
        pytest.param("Coord-cli", "port-coder-1", "git commit --trailer 'Agent: port-coder-1' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="subagent"),
        pytest.param("backporter", None, "git commit --trailer 'Agent: backporter' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="lowercase"),
        pytest.param("Backporter-2", None, "git commit --trailer 'Agent: Backporter-2' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="suffix"),
        pytest.param("Orc-Backporter", None, "git commit --trailer 'Agent: Orc-Backporter' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="prefix"),
    ],
)
def test_other_sessions_still_get_trailers(run_hook, session, agent, expected):
    result, stdout, _ = run_hook(session, agent)
    assert result == 0
    assert json.loads(stdout)["hookSpecificOutput"]["updatedInput"]["command"] == expected
