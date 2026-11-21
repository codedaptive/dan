"""The Backporter provenance exception and its exact session boundary."""
import json
import os
from pathlib import Path
import subprocess
import sys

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
    env = os.environ.copy()
    for key in ("CODETEAM_SESSION", "CODETEAM_MODEL", "CLAUDE_PROJECT_DIR", "CODETEAM_PROVENANCE_DEBUG", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(key, None)
    env.update(HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1")
    if session is not None:
        env["CODETEAM_SESSION"] = session
    subprocess.run(["git", "init", "-b", "wo-branch", str(tmp_path)], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True, env=env)
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(tmp_path)}
    if agent is not None:
        payload["agent_type"] = agent
    result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=30)
    assert result.returncode == 0
    if expected is None:
        assert result.stdout == ""
    else:
        assert json.loads(result.stdout)["hookSpecificOutput"]["updatedInput"]["command"] == expected
