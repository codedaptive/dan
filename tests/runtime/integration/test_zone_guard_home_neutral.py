"""Hooks resolve configured paths against the session's home."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


def _run_hook(case, home):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_", "CLAUDE_"))}
    env["HOME"] = str(home)
    hook, args, data = "", [], {}
    if case == "zone-context":
        repo = home / "devlop/team-x/workcrews/Widget/repo-Widget"
        repo.mkdir(parents=True)
        (home / "team.toml").write_text('[v2]\nidle_mode = "clear"\n')
        transcript = home / "transcript.jsonl"
        transcript.write_text(json.dumps({"type": "assistant", "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": 149990, "output_tokens": 0,
        }}}) + "\n")
        env.update(CODETEAM_MANIFEST="~/team.toml", CODETEAM_SWT="~/devlop/team-x/workcrews/Widget/repo-Widget",
                   CODETEAM_HOME="~/devlop/codeteam", CODETEAM_SESSION="Widget",
                   CODETEAM_ZONE="packages/Widget", CODETEAM_CTX_WINDOW="200000")
        hook, args = "zone-guard.py", ["context"]
        data = {"session_id": "test", "transcript_path": str(transcript)}
    elif case == "harness-write":
        (home / "team.toml").write_text('product = "team-x"\nworktree_root = "~/devlop/team-x"\n')
        env["CODETEAM_MANIFEST"] = "~/team.toml"
        hook = "harness-guard.py"
        data = {"tool_name": "Write", "tool_input": {"file_path": str(home / "devlop/team-x/team/roles/x.md")}}
    elif case.startswith("metrics-"):
        hook = "capture-metrics.sh"
        if case == "metrics-configured":
            env["CLAUDE_METRICS_DIR"] = "~/metrics"
        data = {"session_id": "test", "workspace": {"current_dir": str(home / "proj")}}
    elif case == "agent-log":
        env["CODETEAM_HOME"] = "~/ct"
        hook = "agent-effort-guard.py"
        data = {"session_id": "test", "tool_name": "Agent", "tool_input": {
            "subagent_type": "bakeoff-worker", "model": "fable", "description": "A task", "prompt": "Do it"}}
    elif case == "effort-state":
        ladders = home / ".claude/hooks/effort-ladders.json"
        ladders.parent.mkdir(parents=True)
        ladders.write_text(json.dumps({"test-role": {"fable": {"high": {"mode": "test", "text": "test"}}}}))
        env.update(CODETEAM_EFFORT_STATE="~/state", CODETEAM_EFFORT="high", CODETEAM_MODEL="fable")
        hook = "effort-mode.py"
        data = {"hook_event_name": "SessionStart", "session_id": "test", "agent_type": "test-role"}

    # Deny writes under the real home and /Users/bob, so a hook that ignores the session's HOME fails.
    protected = {os.environ.get("HOME", ""), "/Users/bob"} - {""}
    profile = "(version 1)(allow default)" + "".join(
        f"(deny file-write* (subpath {json.dumps(path)}))" for path in protected)
    interpreter = "/bin/bash" if hook.endswith(".sh") else "/opt/homebrew/bin/python3"
    return subprocess.run(["/usr/bin/sandbox-exec", "-p", profile, interpreter, str(HOOKS / hook), *args],
                          input=json.dumps(data), cwd=home, env=env, text=True, capture_output=True)


@pytest.mark.parametrize("case", [
    pytest.param("zone-context", id="zone-context"),
    pytest.param("harness-write", id="harness-write"),
    pytest.param("metrics-default", id="metrics-default"),
    pytest.param("metrics-configured", id="metrics-configured"),
    pytest.param("agent-log", id="agent-log"),
    pytest.param("effort-state", id="effort-state"),
])
def test_hooks_resolve_paths_under_home(case):
    with tempfile.TemporaryDirectory(prefix="hooks-home-", dir="/private/tmp") as temp:
        home = Path(temp).resolve()
        result = _run_hook(case, home)
        assert result.returncode == 0, result.stderr
        for forbidden in {os.environ.get("HOME", ""), "/Users/bob"} - {""}:
            assert forbidden not in result.stdout
            assert forbidden not in result.stderr
            for path in home.rglob("*"):
                if path.is_file():
                    assert forbidden not in path.read_text(errors="replace"), str(path)
        assert not (home / "~").exists()   # an unexpanded ~ path would land in a literal ~ folder under the cwd
        if case == "zone-context":
            assert "/start-clean" in result.stdout
            assert (home / "devlop/team-x/workcrews/Widget/ledger/ctx-state.json").is_file()
        elif case == "harness-write":
            assert '"permissionDecision": "deny"' in result.stdout
        elif case.startswith("metrics-"):
            directory = (home / "metrics" if case == "metrics-configured" else
                         home / "devlop/ddfactory/control/gauntlet/statusline")
            record = directory / "proj.jsonl"
            assert record.is_file()
            assert json.loads(record.read_text())["session_id"] == "test"
        elif case == "agent-log":
            log = home / "ct/scratchpad/usage/agent-effort-guard.log"
            assert log.is_file()
            assert json.loads(log.read_text())["session"] == "test"
        elif case == "effort-state":
            state = home / "state/test.json"
            assert state.is_file()
            assert json.loads(state.read_text())["level"] == "high"
