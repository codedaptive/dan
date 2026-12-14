"""The Backporter provenance exception and its exact session boundary."""
import json
import os
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")
HOOK = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / "provenance.py"


@pytest.mark.parametrize("session, agent, command, expected", [
    pytest.param("Backporter", None, "git commit -m x", None, id="backporter-session"),
    pytest.param("Backporter", "port-coder-1", "git commit -m x", None, id="backporter-subagent"),
    pytest.param("Backporter", None, "cd /w/tree && git add -A && git commit -m 'release 1.2'", None, id="backporter-compound"),
    pytest.param("Coord-cli", None, "git commit -m x", "git commit --trailer 'Agent: Coord-cli' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="coordinator"),
    pytest.param(None, None, "git commit -m x", "git commit --trailer 'Agent: session' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="unset"),
    pytest.param("Coord-cli", "port-coder-1", "git commit -m x", "git commit --trailer 'Agent: port-coder-1' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="subagent"),
    pytest.param("backporter", None, "git commit -m x", "git commit --trailer 'Agent: backporter' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="lowercase"),
    pytest.param("Backporter-2", None, "git commit -m x", "git commit --trailer 'Agent: Backporter-2' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="suffix"),
    pytest.param("Orc-Backporter", None, "git commit -m x", "git commit --trailer 'Agent: Orc-Backporter' --trailer 'Model: unknown' --trailer 'Effort: unknown' --trailer 'Worktree: wo-branch' -m x", id="prefix"),
])
def test_integration_provenance_backporter(tmp_path, session, agent, command, expected):
    from dan.hooks.session import Session
    from dan.hooks.provenance.main import main
    from dan.testing.hooks import hook_inputs

    env = {"CODETEAM_SESSION": session} if session else {}
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(tmp_path)}
    if agent is not None:
        payload["agent_type"] = agent
    ctx = Session(**hook_inputs(env, json.dumps(payload)))
    ctx.ports.files.ensure_folder(tmp_path / ".git")
    git = ctx.ports.git
    git.init(str(tmp_path))
    git.working(str(tmp_path)).branch = "refs/heads/wo-branch"
    git.commit(str(tmp_path), "initial", allow_empty=True)
    assert main(ctx) == 0
    if expected is None:
        assert ctx.stdout.getvalue() == ""
    else:
        assert json.loads(ctx.stdout.getvalue())["hookSpecificOutput"]["updatedInput"]["command"] == expected
